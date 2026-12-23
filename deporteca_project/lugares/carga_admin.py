"""Páginas del admin para cargar lugares desde una hoja de cálculo (#64).

Subir el archivo → revisar fila por fila → cargar → buscar las direcciones en el mapa, por tandas.
"""
import datetime
import time

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.crypto import get_random_string
from geopy.exc import GeocoderServiceError

from .carga_lugares import MAX_BYTES, MAX_FILAS, ArchivoNoValido, crear_lugares, leer_archivo, plantilla_xlsx, revisar
from .geocodificacion import buscar_en_provincia
from .models import Lugar
from .situacion_admin import CuotaForm

EN_LA_SESION = 'carga_lugares'
# El Nominatim público permite una búsqueda por segundo, y gunicorn corta a los 30 segundos.
PAUSA_ENTRE_BUSQUEDAS = 1.1
SEGUNDOS_POR_TANDA = 10
MAX_SIN_SITUAR = 50


class CargaForm(CuotaForm):
    ESTADOS = [
        ('pending', "Por aprobar: los revisas y los apruebas después, uno a uno"),
        ('approved', "Aprobados, sin la cuota"),
        ('approved_paid', "Aprobados y con la cuota pagada"),
    ]
    archivo = forms.FileField(
        label="Hoja de cálculo", widget=forms.ClearableFileInput(attrs={'accept': '.xlsx,.csv'}),
        help_text=f"Archivo .xlsx o .csv, con un lugar en cada fila. Como máximo, {MAX_FILAS} lugares.",
    )
    estado = forms.ChoiceField(label="Cómo se cargan", choices=ESTADOS, initial='pending', widget=forms.RadioSelect)
    field_order = ['archivo', 'estado', 'suscripcion_hasta']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['suscripcion_hasta'].help_text = (
            "Solo si los cargas con la cuota pagada. Si lo dejas vacío, la cuota no tiene fecha de fin.")

    def clean_archivo(self):
        archivo = self.cleaned_data['archivo']
        if archivo.size > MAX_BYTES:
            raise forms.ValidationError("El archivo es demasiado grande: como máximo, 2 MB.")
        try:
            self.filas, self.sin_usar = leer_archivo(archivo.name, archivo.read())
        except ArchivoNoValido as error:
            raise forms.ValidationError(str(error)) from error
        return archivo


def cuantos(numero, uno='lugar', varios='lugares'):
    return f"{numero} {uno if numero == 1 else varios}"


class CargaDeLugares:
    """Para LugarAdmin. Las secciones por tipo heredan de él, pero la carga solo está en la lista general."""

    def urls_de_carga(self):
        if self.model is not Lugar:
            return []
        vista = self.admin_site.admin_view
        return [
            path('cargar/', vista(self.cargar_view), name='lugares_lugar_cargar'),
            path('cargar/revisar/', vista(self.revisar_carga_view), name='lugares_lugar_cargar_revisar'),
            path('cargar/plantilla/', vista(self.plantilla_view), name='lugares_lugar_cargar_plantilla'),
            path('situar/', vista(self.situar_view), name='lugares_lugar_situar'),
        ]

    def changelist_view(self, request, extra_context=None):
        return super().changelist_view(request, {
            **(extra_context or {}), 'puede_situar': self.has_change_permission(request)})

    def _pagina(self, request, plantilla, titulo, **contexto):
        return TemplateResponse(request, f'admin/lugares/lugar/{plantilla}', {
            **self.admin_site.each_context(request), 'title': titulo, 'opts': self.opts, **contexto})

    def cargar_view(self, request):
        if not self.has_add_permission(request):
            raise PermissionDenied
        form = CargaForm(request.POST or None, request.FILES or None)
        if request.method == 'POST' and form.is_valid():
            con_cuota = form.cleaned_data['estado'] == 'approved_paid'
            hasta = form.cleaned_data['suscripcion_hasta'] if con_cuota else None
            # Se guarda lo leído, no el archivo, hasta que se confirme o se suba otro.
            request.session[EN_LA_SESION] = {
                'clave': get_random_string(16),
                'filas': form.filas,
                'sin_usar': form.sin_usar,
                'estado': form.cleaned_data['estado'],
                'hasta': hasta.isoformat() if hasta else None,
            }
            return HttpResponseRedirect(reverse('admin:lugares_lugar_cargar_revisar'))
        return self._pagina(request, 'cargar.html', "Cargar lugares desde una hoja de cálculo", form=form)

    def plantilla_view(self, request):
        if not self.has_add_permission(request):
            raise PermissionDenied
        return HttpResponse(
            plantilla_xlsx(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            headers={'Content-Disposition': 'attachment; filename="lugares-deporteca.xlsx"'},
        )

    def revisar_carga_view(self, request):
        """Con GET solo enseña qué va a pasar; con POST carga las filas sin errores."""
        if not self.has_add_permission(request):
            raise PermissionDenied
        carga = request.session.get(EN_LA_SESION)
        if request.method == 'POST' and 'cancelar' in request.POST:
            request.session.pop(EN_LA_SESION, None)
            self.message_user(request, "No se ha cargado nada.", messages.INFO)
            return HttpResponseRedirect(reverse('admin:lugares_lugar_changelist'))
        if carga is None or (request.method == 'POST' and request.POST.get('clave') != carga['clave']):
            # Doble clic, o se ha subido otro archivo en otra pestaña.
            self.message_user(request, "Esa lista ya se ha cargado o se ha cambiado por otra. Comprueba los lugares "
                                       "y, si falta alguno, sube el archivo otra vez.", messages.WARNING)
            return HttpResponseRedirect(reverse('admin:lugares_lugar_cargar'))

        opciones = {
            'estado': carga['estado'],
            'hasta': datetime.date.fromisoformat(carga['hasta']) if carga['hasta'] else None,
        }
        if request.method == 'POST':
            return self._cargar(request, carga, opciones)

        filas = revisar(carga['filas'], **opciones)
        buenas = [fila for fila in filas if fila.se_carga]
        return self._pagina(
            request, 'cargar_revisar.html', "Revisar la lista antes de cargarla",
            clave=carga['clave'], sin_usar=carga['sin_usar'], filas=filas, buenas=len(buenas),
            con_errores=sum(bool(fila.errores) for fila in filas),
            repetidas=sum(fila.repetido for fila in filas),
            saldran=sum(not fila.que_falta for fila in buenas),
            estado=dict(CargaForm.ESTADOS)[carga['estado']], hasta=opciones['hasta'],
            boton=f"Cargar {cuantos(len(buenas))}",
        )

    def _cargar(self, request, carga, opciones):
        filas = crear_lugares(carga['filas'], **opciones)
        request.session.pop(EN_LA_SESION, None)
        creadas = [fila for fila in filas if fila.se_carga]
        for fila in creadas:
            self.log_addition(request, fila.lugar, "Cargado desde una hoja de cálculo.")
        if creadas:
            self.message_user(
                request, f"{cuantos(len(creadas), 'lugar cargado', 'lugares cargados')}.", messages.SUCCESS)
        no_cargadas = [str(fila.numero) for fila in filas if not fila.se_carga]
        if no_cargadas:
            self.message_user(
                request, f"No se han cargado estas filas, por tener errores o estar repetidas: {', '.join(no_cargadas)}.",
                messages.WARNING)
        if self.has_change_permission(request) and any(fila.lugar.latitud is None for fila in creadas):
            return HttpResponseRedirect(reverse('admin:lugares_lugar_situar') + '?empezar=1')
        return HttpResponseRedirect(reverse('admin:lugares_lugar_changelist'))

    # --- Direcciones que todavía no tienen su punto en el mapa ---

    @staticmethod
    def _sin_situar():
        return Lugar.objects.filter(latitud__isnull=True).exclude(direccion__isnull=True).exclude(
            direccion='').select_related('provincia').order_by('pk')

    def situar_view(self, request):
        """Cada POST busca durante unos segundos y sigue donde lo dejó el anterior (`desde`)."""
        if not self.has_change_permission(request):
            raise PermissionDenied
        desde, fallo = 0, False
        if request.method == 'POST':
            try:
                desde = max(int(request.POST.get('desde', 0)), 0)
            except ValueError:
                desde = 0
            desde, fallo = self._buscar_tanda(desde)

        sin_situar = self._sin_situar()
        quedan = sin_situar.filter(pk__gt=desde).count()
        terminado = request.method == 'POST' and not quedan and not fallo
        no_encontrados = sin_situar.filter(pk__lte=desde)
        return self._pagina(
            request, 'situar.html', "Buscar direcciones en el mapa",
            desde=desde, quedan=quedan, fallo=fallo, terminado=terminado,
            no_encontrados=no_encontrados[:MAX_SIN_SITUAR], cuantos_no_encontrados=no_encontrados.count(),
            # Sigue sola, salvo que el servicio de mapas no responda.
            seguir=bool(quedan) and not fallo and (request.method == 'POST' or 'empezar' in request.GET),
        )

    def _buscar_tanda(self, desde):
        """Devuelve (último lugar mirado, si el servicio de mapas ha fallado)."""
        limite = time.monotonic() + SEGUNDOS_POR_TANDA
        # La lista se lee de una vez: al guardar un punto, ese lugar deja de estar en la consulta.
        for lugar in list(self._sin_situar().filter(pk__gt=desde)[:SEGUNDOS_POR_TANDA]):
            try:
                punto = buscar_en_provincia(lugar.direccion, lugar.provincia.nombre if lugar.provincia else '')
            except (GeocoderServiceError, ValueError, TypeError):
                return desde, True
            if punto:
                # Solo si nadie ha cambiado la ficha mientras tanto.
                Lugar.objects.filter(pk=lugar.pk, latitud__isnull=True, direccion=lugar.direccion).update(
                    latitud=round(punto.latitude, 6), longitud=round(punto.longitude, 6))
            desde = lugar.pk
            if time.monotonic() >= limite:
                break
            time.sleep(PAUSA_ENTRE_BUSQUEDAS)
        return desde, False
