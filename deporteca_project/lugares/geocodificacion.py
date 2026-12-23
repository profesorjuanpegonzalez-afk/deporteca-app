"""Búsqueda de direcciones (geocodificación) con un proveedor configurable (#47).

Todo el backend pide aquí el geocodificador. Por defecto es el Nominatim público de
OpenStreetMap; con las variables DEPORTECA_GEOCODER_* se usa una instancia propia o un
servicio compatible con la API de Nominatim, sin cambiar código.
"""

import logging
import re
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from geopy.exc import GeocoderServiceError
from geopy.geocoders import Nominatim
from geopy.geocoders.base import NONE_RESULT
from geopy.point import Point

logger = logging.getLogger(__name__)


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


def punto_de_la_peticion(request, direccion):
    """Coordenadas de `direccion`, o None si no se encuentra o el proveedor falla.

    El filtro y cada lugar de la respuesta necesitan el mismo punto: se guarda en la petición
    (también si no hay resultado) para preguntar al proveedor una sola vez.
    """
    # La petición de Django que hay debajo de la de DRF: es la misma para el filtro y el serializador.
    peticion = getattr(request, '_request', request)
    guardados = getattr(peticion, '_puntos_geocodificados', None)
    if guardados is None:
        guardados = {}
        if peticion is not None:
            peticion._puntos_geocodificados = guardados
    if direccion not in guardados:
        guardados[direccion] = _buscar_punto(direccion)
    return guardados[direccion]


def _buscar_punto(direccion):
    try:
        resultado = crear_geocodificador().geocode(direccion, timeout=5)
    except (GeocoderServiceError, ValueError, TypeError) as error:
        # Solo el tipo de error: el texto de geopy puede incluir la dirección buscada.
        logger.warning("Error geocodificando la dirección (%s).", type(error).__name__)
        return None
    if not resultado:
        # Sin la dirección buscada: puede ser un dato personal (#83).
        logger.warning("Dirección no encontrada.")
        return None
    return Point(resultado.latitude, resultado.longitude)


def buscar_en_provincia(direccion, provincia=''):
    """Coordenadas de una dirección de España, o None si no se encuentra.

    A diferencia de `_buscar_punto`, deja pasar los errores del proveedor: quien busca muchas
    seguidas tiene que parar si no responde.
    """
    # Nominatim no entiende estas abreviaturas.
    texto = re.sub(r'\bs\s*/\s*n\b\.?', '', direccion, flags=re.IGNORECASE)
    texto = re.sub(r'^\s*c(/|\.)\s*', 'Calle ', texto, flags=re.IGNORECASE)
    texto = re.sub(r'^\s*av(da|d)?\.\s*', 'Avenida ', texto, flags=re.IGNORECASE)
    partes = [' '.join(parte.split()) for parte in texto.split(',')]
    provincia = provincia.split('/')[0]  # «Valencia/València»
    if provincia and provincia.lower() not in texto.lower():
        partes.append(provincia)
    resultado = crear_geocodificador().geocode(
        ', '.join(parte for parte in partes if parte), timeout=5, country_codes='es')
    return Point(resultado.latitude, resultado.longitude) if resultado else None
