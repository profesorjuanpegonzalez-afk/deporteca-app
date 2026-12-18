from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.http import Http404
from django.utils.functional import SimpleLazyObject


class AdminHostMiddleware:
    """Responde 404 en /admin/ salvo desde los hosts de DJANGO_ADMIN_ALLOWED_HOSTS.

    Así una web pública puede ocultar el admin y dejarlo solo en un host interno.
    Si la lista está vacía, el admin funciona en cualquier host.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        allowed = settings.ADMIN_ALLOWED_HOSTS
        if allowed and request.path.startswith('/admin/') and request.get_host() not in allowed:
            raise Http404()
        return self.get_response(request)


class PersonalCon2FAMiddleware:
    """Una cuenta del personal sin el doble factor en esta sesión cuenta como anónima (#68).

    Vale para /admin/ y para la API. Se cambia el usuario entero y no solo is_staff: si algo
    guardara ese objeto, la cuenta perdería sus permisos en la base de datos.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        original = request.user  # perezoso: no consulta la base de datos hasta que se usa
        request.user = SimpleLazyObject(lambda: self._usuario(request, original))
        return self.get_response(request)

    @staticmethod
    def _usuario(request, usuario):
        from .acceso_personal import paso_el_2fa  # importa modelos: no se puede al arrancar

        if (usuario.is_staff or usuario.is_superuser) and not paso_el_2fa(request, usuario):
            return AnonymousUser()
        return usuario
