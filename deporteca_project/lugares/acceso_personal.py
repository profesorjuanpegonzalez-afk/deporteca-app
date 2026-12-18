"""Acceso del personal a /admin/ con doble factor obligatorio (#68).

1. /admin/login/: usuario y contraseña, con el límite de intentos de allauth. Todavía no abre sesión.
2. /admin/2fa/: código de la app de autenticación, o un código de respaldo. Abre la sesión.
   La primera vez, /admin/2fa/activar/ muestra antes el QR para dar de alta la app.
3. /admin/2fa/codigos/: códigos de respaldo, al activar el 2FA o cuando se piden nuevos.

Los secretos y las comprobaciones son de allauth.mfa. allauth anota en la sesión que se pasó el
2FA; PersonalCon2FAMiddleware exige esa anotación, así que entrar por otro camino (la API de
cuentas, por ejemplo) no da permisos de personal.
"""
import time

from allauth.account.adapter import get_adapter as get_account_adapter
from allauth.account.authentication import get_authentication_records
from allauth.account.internal.flows.reauthentication import reauthenticate_by_password
from allauth.mfa.adapter import get_adapter as get_mfa_adapter
from allauth.mfa.base.forms import AuthenticateForm, ReauthenticateForm
from allauth.mfa.base.internal.flows import post_authentication
from allauth.mfa.models import Authenticator
from allauth.mfa.recovery_codes.internal.flows import generate_recovery_codes
from allauth.mfa.totp.forms import ActivateTOTPForm
from allauth.mfa.totp.internal.flows import activate_totp
from django.contrib import admin
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth import get_user_model, login
from django.contrib.auth.views import LoginView
from django.http import HttpResponseRedirect
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.utils.safestring import mark_safe
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters

PENDIENTE = 'personal_pendiente_2fa'
MOSTRAR_CODIGOS = 'personal_mostrar_codigos'
SIGUIENTE = 'personal_siguiente'
MINUTOS_PENDIENTE = 10


def paso_el_2fa(request, usuario):
    """¿Esta sesión completó el doble factor?"""
    return any(registro.get('method') == 'mfa' for registro in get_authentication_records(request, usuario))


class FormularioAccesoPersonal(AdminAuthenticationForm):
    """El del admin, pero comprobando la contraseña con allauth, que limita los intentos."""

    def clean(self):
        usuario = self.cleaned_data.get('username')
        clave = self.cleaned_data.get('password')
        if usuario and clave:
            # Lanza un ValidationError si hay demasiados intentos fallidos
            self.user_cache = get_account_adapter().authenticate(self.request, username=usuario, password=clave)
            if self.user_cache is None:
                raise self.get_invalid_login_error()
            self.confirm_login_allowed(self.user_cache)
        return self.cleaned_data


class EntrarPersonal(LoginView):
    """Paso 1. Con la contraseña correcta solo se apunta quién es; la sesión la abre el paso 2."""

    authentication_form = FormularioAccesoPersonal
    template_name = 'admin/login.html'
    next_page = 'admin:index'

    def get(self, request, *args, **kwargs):
        if admin.site.has_permission(request):
            return redirect('admin:index')
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            **{
                **admin.site.each_context(self.request),
                'title': 'Iniciar sesión',
                'subtitle': None,
                'app_path': self.request.get_full_path(),
                'username': self.request.user.get_username(),
                **kwargs,
            }
        )

    def form_valid(self, form):
        sesion = self.request.session
        sesion.cycle_key()
        sesion[PENDIENTE] = {'usuario': form.get_user().pk, 'desde': time.time()}
        sesion[SIGUIENTE] = self.get_success_url()  # ya comprobado: solo direcciones de este host
        return redirect('admin_2fa')


def _usuario_pendiente(request):
    """Quien acaba de acertar la contraseña y aún no ha pasado el 2FA; None si no hay o caducó."""
    pendiente = request.session.get(PENDIENTE)
    if not pendiente or time.time() - pendiente['desde'] > MINUTOS_PENDIENTE * 60:
        return None
    return get_user_model().objects.filter(pk=pendiente['usuario'], is_active=True, is_staff=True).first()


def _tiene_totp(usuario):
    return Authenticator.objects.filter(user=usuario, type=Authenticator.Type.TOTP).exists()


def _abrir_sesion(request, usuario):
    login(request, usuario, backend='django.contrib.auth.backends.ModelBackend')
    request.session.pop(PENDIENTE, None)


def _pagina(request, plantilla, titulo, **contexto):
    return render(request, plantilla, {**admin.site.each_context(request), 'title': titulo, **contexto})


@sensitive_post_parameters()
@never_cache
def segundo_factor(request):
    """Paso 2: código de la app o código de respaldo."""
    usuario = _usuario_pendiente(request)
    if usuario is None:
        return redirect('admin:login')
    if not _tiene_totp(usuario):
        return redirect('admin_2fa_activar')
    form = AuthenticateForm(request.POST or None, user=usuario)
    if request.method == 'POST' and form.is_valid():
        _abrir_sesion(request, usuario)
        form.save()  # anota el 2FA en la sesión
        return HttpResponseRedirect(request.session.pop(SIGUIENTE, None) or reverse('admin:index'))
    return _pagina(request, 'admin/2fa.html', 'Código de verificación', form=form)


@sensitive_post_parameters()
@never_cache
def activar(request):
    """Primera vez: QR para la app de autenticación y un código para comprobar que funciona."""
    usuario = _usuario_pendiente(request)
    if usuario is None:
        return redirect('admin:login')
    if _tiene_totp(usuario):
        return redirect('admin_2fa')
    # Sin datos, el formulario crea un secreto nuevo en la sesión; al enviarlo usa ese mismo.
    form = ActivateTOTPForm(request.POST if request.method == 'POST' else None, user=usuario)
    if request.method == 'POST' and form.is_valid():
        # Restos de un 2FA anterior: con la app nueva van códigos nuevos
        Authenticator.objects.filter(user=usuario, type=Authenticator.Type.RECOVERY_CODES).delete()
        _abrir_sesion(request, usuario)
        reauthenticate_by_password(request)  # acaba de escribirla; allauth lo pide para activar
        totp, _ = activate_totp(request, form)
        post_authentication(request, totp)
        request.session[MOSTRAR_CODIGOS] = True
        return redirect('admin_2fa_codigos')
    adaptador = get_mfa_adapter()
    qr = adaptador.build_totp_svg(adaptador.build_totp_url(usuario, form.secret))
    return _pagina(
        request, 'admin/2fa_activar.html', 'Activa el doble factor',
        form=form, secreto=form.secret, qr=mark_safe(qr),  # SVG generado aquí, sin texto del usuario
    )


@sensitive_post_parameters()
@never_cache
def codigos(request):
    """Códigos de respaldo: se ven una vez, al crearlos. Para crear otros hace falta un código."""
    if not admin.site.has_permission(request):
        return redirect('admin:login')
    form = ReauthenticateForm(request.POST if request.method == 'POST' else None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        generate_recovery_codes(request)
        request.session[MOSTRAR_CODIGOS] = True
        return redirect('admin_2fa_codigos')
    respaldo = Authenticator.objects.filter(user=request.user, type=Authenticator.Type.RECOVERY_CODES).first()
    sin_usar = respaldo.wrap().get_unused_codes() if respaldo else []
    mostrar = request.method == 'GET' and request.session.pop(MOSTRAR_CODIGOS, False)
    return _pagina(
        request, 'admin/2fa_codigos.html', 'Códigos de respaldo',
        form=form, codigos=sin_usar if mostrar else None, quedan=len(sin_usar),
        siguiente=request.session.pop(SIGUIENTE, None) or reverse('admin:index'),
    )


entrar = method_decorator([sensitive_post_parameters(), never_cache], name='dispatch')(EntrarPersonal).as_view()
