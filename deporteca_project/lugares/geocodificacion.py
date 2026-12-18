"""Búsqueda de direcciones (geocodificación) con un proveedor configurable (#47).

Todo el backend pide aquí el geocodificador. Por defecto es el Nominatim público de
OpenStreetMap; con las variables DEPORTECA_GEOCODER_* se usa una instancia propia o un
servicio compatible con la API de Nominatim, sin cambiar código.
"""

from urllib.parse import urlencode, urlsplit

from django.conf import settings
from geopy.geocoders import Nominatim
from geopy.geocoders.base import NONE_RESULT


class Geocodificador(Nominatim):
    """Nominatim de geopy, con clave opcional para los servicios compatibles que la piden."""

    def __init__(self, *, clave='', **opciones):
        super().__init__(**opciones)
        self.clave = clave

    def _construct_url(self, base_api, params):
        if self.clave:
            params = {**params, 'key': self.clave}
        return f'{base_api}?{urlencode(params)}'

    def _geocoder_exception_handler(self, error):
        # Algunos servicios compatibles responden 404 «Unable to geocode» cuando no hay
        # resultados (Nominatim, una lista vacía). Otros 404 (URL mal puesta) siguen siendo error.
        if getattr(error, 'status_code', None) == 404 and 'unable to geocode' in (error.text or '').lower():
            return NONE_RESULT
        return None


def crear_geocodificador():
    url = urlsplit(settings.DEPORTECA_GEOCODER_URL)
    return Geocodificador(
        scheme=url.scheme,
        domain=f'{url.netloc}{url.path}',
        user_agent=settings.DEPORTECA_GEOCODER_USER_AGENT,
        clave=settings.DEPORTECA_GEOCODER_API_KEY,
    )
