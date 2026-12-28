import datetime
import io
import json
import os
import subprocess
import sys
import time
from importlib import import_module
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from rest_framework import status
from geopy.adapters import AdapterHTTPError
from geopy.exc import GeocoderServiceError, GeocoderUnavailable
from geopy.point import Point
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from .filters import LugarFilter
from .geocodificacion import buscar_en_provincia
from .models import (
    Articulo, CategoriaArticulo, ComunidadAutonoma, EtiquetaArticulo, Contacto, Deporte, Evento, InteraccionLugar, Lugar, OfertaDeportiva, Provincia, SearchLog, Servicio, Sexo,
    TipoCompeticion, TipoEvento, TipoServicioOferta,
)


def crear_lugar_publicable(nombre, **campos):
    datos = {'estado_aprobacion': 'approved', 'cif': f'B{abs(hash(nombre)) % 10**8:08d}', 'suscripcion_activa': True}
    datos.update(campos)
    return Lugar.objects.create(nombre=nombre, **datos)


def entrar_como_personal(cliente, usuario):
    """force_login + la anotación de allauth de que la sesión pasó el doble factor (#68)."""
    cliente.force_login(usuario)
    sesion = cliente.session
    sesion['account_authentication_methods'] = [{'method': 'mfa', 'at': time.time(), 'type': 'totp'}]
    sesion['account_authentication_methods_user'] = str(usuario.pk)
    sesion.save()


class LugarApiSoloLecturaTests(APITestCase):
    """La API de lugares es de solo lectura; se gestionan en el admin de Django (#9)."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.staff = User.objects.create_user('personal', password='x', is_staff=True)
        cls.usuario = User.objects.create_user('usuario', password='x')
        cls.lugar = Lugar.objects.create(nombre='Club de prueba')

    def _escrituras(self):
        lista = '/api/lugares/'
        detalle = f'/api/lugares/{self.lugar.id}/'
        return [
            ('post', lista),
            ('put', detalle),
            ('patch', detalle),
            ('delete', detalle),
        ]

    def _comprobar_sin_escritura(self, esperado):
        for metodo, url in self._escrituras():
            with self.subTest(metodo=metodo):
                respuesta = getattr(self.client, metodo)(url, {'nombre': 'Cambiado'}, format='json')
                self.assertEqual(respuesta.status_code, esperado)
        self.assertTrue(Lugar.objects.filter(pk=self.lugar.pk, nombre='Club de prueba').exists())
        self.assertEqual(Lugar.objects.count(), 1)

    def test_anonimo_no_puede_escribir(self):
        self._comprobar_sin_escritura(status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_usuario_normal_no_puede_escribir(self):
        self.client.force_authenticate(self.usuario)
        self._comprobar_sin_escritura(status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_personal_tampoco_escribe_por_la_api(self):
        self.client.force_authenticate(self.staff)
        self._comprobar_sin_escritura(status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_lectura_publica(self):
        publicable = crear_lugar_publicable('Club publicable')
        for url in [
            '/api/lugares/',
            f'/api/lugares/{publicable.id}/',
            '/api/lugares/busqueda-avanzada/',
            '/api/lugares/tipos-lugar/',
            '/api/deportes/',
            '/api/provincias/',
        ]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)


class AccionesAdminTests(APITestCase):
    """Las acciones de administración siguen funcionando solo para el personal."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.staff = User.objects.create_user('personal', password='x', is_staff=True)
        cls.usuario = User.objects.create_user('usuario', password='x')
        cls.lugar = Lugar.objects.create(nombre='Club pendiente', estado_aprobacion='pending')

    def _urls_admin(self):
        detalle = f'/api/lugares/{self.lugar.id}'
        return [
            ('get', '/api/lugares/panel-estado/'),
            ('get', '/api/lugares/pendientes-aprobacion/'),
            ('get', '/api/lugares/estadisticas-busqueda/'),
            ('get', f'{detalle}/estado-publicacion/'),
            ('post', f'{detalle}/aprobar/'),
        ]

    def test_anonimo_recibe_403(self):
        for metodo, url in self._urls_admin():
            with self.subTest(url=url):
                self.assertEqual(getattr(self.client, metodo)(url).status_code, status.HTTP_403_FORBIDDEN)

    def test_usuario_normal_recibe_403(self):
        self.client.force_authenticate(self.usuario)
        for metodo, url in self._urls_admin():
            with self.subTest(url=url):
                self.assertEqual(getattr(self.client, metodo)(url).status_code, status.HTTP_403_FORBIDDEN)

    def test_personal_puede(self):
        self.client.force_authenticate(self.staff)
        for metodo, url in self._urls_admin():
            with self.subTest(url=url):
                self.assertEqual(getattr(self.client, metodo)(url).status_code, status.HTTP_200_OK)
        self.lugar.refresh_from_db()
        self.assertEqual(self.lugar.estado_aprobacion, 'approved')


class FormulariosPublicosTests(APITestCase):
    """Contacto y sugerencias siguen abiertos al público, solo para enviar."""

    def test_enviar_contacto(self):
        datos = {'name': 'Ana', 'email': 'ana@example.com', 'subject': 'Hola', 'message': 'Prueba'}
        self.assertEqual(self.client.post('/api/contactos/', datos, format='json').status_code,
                         status.HTTP_201_CREATED)

    def test_enviar_sugerencia(self):
        datos = {'name': 'Piscina', 'address': 'Calle Mayor 1'}
        self.assertEqual(self.client.post('/api/sugerencias/', datos, format='json').status_code,
                         status.HTTP_201_CREATED)

    def test_no_se_pueden_leer(self):
        for url in ['/api/contactos/', '/api/sugerencias/']:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class CerradoPorDefectoTests(APITestCase):
    """Una ruta sin permiso declarado queda cerrada: la API usa IsAdminUser por defecto."""

    def test_servicios_escritura_cerrada(self):
        self.assertEqual(self.client.post('/api/servicios/', {'nombre': 'X'}, format='json').status_code,
                         status.HTTP_403_FORBIDDEN)


class FiltroRadioLogTests(APITestCase):
    """Los avisos del filtro por radio van al log, sin la dirección buscada (#83)."""

    DIRECCION = 'Calle Inventada 123, Madrid'

    def _filtrar(self, datos):
        with self.assertLogs('lugares', level='WARNING') as logs:
            LugarFilter(datos, queryset=Lugar.objects.all()).qs.count()
        salida = '\n'.join(logs.output)
        self.assertNotIn(self.DIRECCION, salida)
        return salida

    def test_error_de_geocodificacion(self):
        with mock.patch('lugares.geocodificacion.crear_geocodificador') as crear:
            crear.return_value.geocode.side_effect =GeocoderServiceError(f'fallo con {self.DIRECCION}')
            salida = self._filtrar({'address_query': self.DIRECCION, 'radio_km': '5'})
        self.assertIn('GeocoderServiceError', salida)

    def test_direccion_no_encontrada(self):
        with mock.patch('lugares.geocodificacion.crear_geocodificador') as crear:
            crear.return_value.geocode.return_value = None
            self._filtrar({'address_query': self.DIRECCION, 'radio_km': '5'})

    def test_coordenadas_no_validas(self):
        self._filtrar({'latitud': 'x', 'longitud': 'y', 'radio_km': '5'})


class RaizApiCerradaTests(APITestCase):
    """La página índice /api/ queda cerrada a propósito (IsAdminUser por defecto); las rutas públicas siguen abiertas."""

    def test_raiz_api_cerrada(self):
        self.assertEqual(self.client.get('/api/').status_code, status.HTTP_403_FORBIDDEN)


class LugaresPublicablesTests(APITestCase):
    """El público solo recibe lugares publicables; el personal los ve todos (#10)."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.staff = User.objects.create_user('personal', password='x', is_staff=True)
        cls.usuario = User.objects.create_user('usuario', password='x')
        cls.publicable = crear_lugar_publicable('Club activo')
        cls.ocultos = [
            crear_lugar_publicable('Club pendiente', estado_aprobacion='pending'),
            crear_lugar_publicable('Club rechazado', estado_aprobacion='rejected'),
            crear_lugar_publicable('Club inactivo', estado_aprobacion='inactive'),
            crear_lugar_publicable('Club sin CIF', cif=''),
            crear_lugar_publicable('Club sin cuota', suscripcion_activa=False),
        ]
        cls.ocultos.append(crear_lugar_publicable('Club con documentación pendiente'))
        Lugar.objects.filter(pk=cls.ocultos[-1].pk).update(requiere_documentacion=True)

    def _ids_listado(self):
        respuesta = self.client.get('/api/lugares/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        datos = respuesta.json()
        filas = datos['results'] if isinstance(datos, dict) else datos
        return {fila['id'] for fila in filas}

    def test_anonimo_solo_ve_publicables(self):
        self.assertEqual(self._ids_listado(), {self.publicable.id})

    def test_usuario_normal_solo_ve_publicables(self):
        self.client.force_authenticate(self.usuario)
        self.assertEqual(self._ids_listado(), {self.publicable.id})

    def test_personal_ve_todos(self):
        self.client.force_authenticate(self.staff)
        self.assertEqual(self._ids_listado(), {self.publicable.id, *(l.id for l in self.ocultos)})

    def test_detalle_oculto_da_404(self):
        for lugar in self.ocultos:
            with self.subTest(lugar=lugar.nombre):
                respuesta = self.client.get(f'/api/lugares/{lugar.id}/')
                self.assertEqual(respuesta.status_code, status.HTTP_404_NOT_FOUND)

    def test_regla_igual_que_el_modelo(self):
        for lugar in Lugar.objects.all():
            with self.subTest(lugar=lugar.nombre):
                self.assertEqual(lugar.id in self._ids_listado(), lugar.puede_publicar_contenido)


class ErroresSinDetalleInternoTests(APITestCase):
    """Los errores no devuelven el texto interno de la excepción (#11)."""

    def test_sugerencias_direccion_error_generico(self):
        with mock.patch('lugares.views.crear_geocodificador') as crear, self.assertLogs('lugares.views', level='ERROR') as logs:
            crear.return_value.geocode.side_effect = RuntimeError('detalle-interno-secreto')
            respuesta = self.client.get('/api/address-suggestions/search/', {'query': 'Madrid'})
        self.assertEqual(respuesta.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertNotIn('detalle-interno-secreto', respuesta.content.decode())
        self.assertIn('detalle-interno-secreto', '\n'.join(logs.output))


class GeocodificadorConfigurableTests(APITestCase):
    """El proveedor de direcciones se elige con DEPORTECA_GEOCODER_* (#47). Sin salir a internet."""

    RESULTADO = [{'lat': '40.4168', 'lon': '-3.7038', 'display_name': 'Puerta del Sol, Madrid'}]
    PROPIO = {
        'DEPORTECA_GEOCODER_URL': 'https://geo.example.org/v1/',
        'DEPORTECA_GEOCODER_USER_AGENT': 'deporteca (contacto@example.org)',
        'DEPORTECA_GEOCODER_API_KEY': 'clave-secreta',
    }

    def _peticion(self, **respuesta):
        return mock.patch('geopy.adapters.URLLibAdapter.get_json', **respuesta)

    def _buscar(self):
        return self.client.get('/api/address-suggestions/search/', {'query': 'Puerta del Sol'})

    def _url_y_cabeceras(self, get_json):
        url = urlsplit(get_json.call_args.args[0])
        return f'{url.scheme}://{url.netloc}{url.path}', parse_qs(url.query), get_json.call_args.kwargs['headers']

    @override_settings(
        DEPORTECA_GEOCODER_URL='https://nominatim.openstreetmap.org',
        DEPORTECA_GEOCODER_USER_AGENT='deporteca-app', DEPORTECA_GEOCODER_API_KEY='',
    )
    def test_nominatim_publico_sin_clave(self):
        with self._peticion(return_value=self.RESULTADO) as get_json:
            respuesta = self._buscar()
        self.assertEqual(respuesta.json(), [
            {'address': 'Puerta del Sol, Madrid', 'latitude': 40.4168, 'longitude': -3.7038},
        ])
        url, parametros, cabeceras = self._url_y_cabeceras(get_json)
        self.assertEqual(url, 'https://nominatim.openstreetmap.org/search')
        self.assertNotIn('key', parametros)
        self.assertEqual(cabeceras['User-Agent'], 'deporteca-app')

    @override_settings(**PROPIO)
    def test_otro_proveedor_con_clave(self):
        with self._peticion(return_value=self.RESULTADO) as get_json:
            self.assertEqual(self._buscar().status_code, status.HTTP_200_OK)
        url, parametros, cabeceras = self._url_y_cabeceras(get_json)
        self.assertEqual(url, 'https://geo.example.org/v1/search')
        self.assertEqual(parametros['key'], ['clave-secreta'])
        self.assertEqual(parametros['q'], ['Puerta del Sol'])
        self.assertEqual(cabeceras['User-Agent'], 'deporteca (contacto@example.org)')

    @override_settings(**PROPIO)
    def test_el_resto_del_backend_usa_el_mismo_proveedor(self):
        with self._peticion(return_value=self.RESULTADO) as get_json:
            lugar = crear_lugar_publicable('Club con dirección', direccion='Puerta del Sol')
            self.assertTrue(get_json.call_args.args[0].startswith('https://geo.example.org/v1/search?'))
            get_json.reset_mock()
            datos = self.client.get('/api/lugares/', {'address_query': 'Puerta del Sol', 'radio_km': '5'}).json()
        self.assertEqual(float(lugar.latitud), 40.4168)
        filas = datos['results'] if isinstance(datos, dict) else datos
        self.assertEqual([fila['distance_from_query_point'] for fila in filas], [0.0])
        self.assertTrue(get_json.called)
        for llamada in get_json.call_args_list:
            self.assertTrue(llamada.args[0].startswith('https://geo.example.org/v1/search?'))

    def _listar_por_direccion(self, **parametros):
        respuesta = self.client.get('/api/lugares/', {'address_query': 'Puerta del Sol', **parametros})
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        datos = respuesta.json()
        return datos['results'] if isinstance(datos, dict) else datos

    def test_address_query_busca_la_direccion_una_vez_por_peticion(self):
        for n in range(3):
            crear_lugar_publicable(f'Club {n}', latitud=40.4168, longitud=-3.7038)
        crear_lugar_publicable('Club lejano', latitud=41.3874, longitud=2.1686)
        for parametros, total in [({'radio_km': '5'}, 3), ({}, 4)]:
            with self.subTest(parametros=parametros), self._peticion(return_value=self.RESULTADO) as get_json:
                filas = self._listar_por_direccion(**parametros)
                self.assertEqual(len(filas), total)
                self.assertTrue(all(fila['distance_from_query_point'] is not None for fila in filas))
                self.assertEqual(get_json.call_count, 1)
                # Otra petición vuelve a preguntar: el resultado no se guarda entre peticiones.
                self._listar_por_direccion(**parametros)
                self.assertEqual(get_json.call_count, 2)

    def test_address_query_sin_resultado_o_con_error_tampoco_se_repite(self):
        for n in range(3):
            crear_lugar_publicable(f'Club {n}', latitud=40.4168, longitud=-3.7038)
        for caso in [{'return_value': []}, {'side_effect': GeocoderUnavailable('fallo con Puerta del Sol')}]:
            with self.subTest(caso=caso), self._peticion(**caso) as get_json, \
                    self.assertLogs('lugares', level='WARNING') as logs:
                filas = self._listar_por_direccion(radio_km='5')
                self.assertEqual([fila['distance_from_query_point'] for fila in filas], [None] * 3)
                self.assertEqual(get_json.call_count, 1)
                self.assertNotIn('Puerta del Sol', '\n'.join(logs.output))

    @override_settings(**PROPIO)
    def test_404_sin_resultados_es_una_lista_vacia(self):
        error = AdapterHTTPError('404', status_code=404, headers={}, text='{"error": "Unable to geocode"}')
        with self._peticion(side_effect=error):
            respuesta = self._buscar()
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.json(), [])

    @override_settings(**PROPIO)
    def test_errores_sin_clave_ni_direccion_en_el_log(self):
        errores = [
            AdapterHTTPError('404', status_code=404, headers={}, text='Not found'),
            GeocoderUnavailable('fallo en /v1/search?q=Puerta+del+Sol&key=clave-secreta'),
        ]
        for error in errores:
            with self.subTest(error=type(error).__name__), self._peticion(side_effect=error), \
                    self.assertLogs('lugares.views', level='ERROR') as logs:
                respuesta = self._buscar()
                self.assertEqual(respuesta.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
            salida = '\n'.join(logs.output) + respuesta.content.decode()
            self.assertNotIn('clave-secreta', salida)
            self.assertNotIn('Puerta', salida)


class DatosDemoTests(APITestCase):
    """seed_demo_lugares carga en una base vacía, se puede repetir y todo queda publicable."""

    def test_carga_y_repite_sin_duplicar(self):
        from io import StringIO

        from django.core.management import call_command

        from .management.commands.seed_demo_lugares import LUGARES_DEMO
        from .models import ComunidadAutonoma, OfertaDeportiva

        call_command('seed_demo_lugares', stdout=StringIO())
        lugares = Lugar.objects.count()
        ofertas = OfertaDeportiva.objects.count()
        call_command('seed_demo_lugares', stdout=StringIO())

        self.assertEqual(lugares, len(LUGARES_DEMO))
        self.assertEqual(Lugar.objects.count(), lugares)
        self.assertEqual(OfertaDeportiva.objects.count(), ofertas)
        self.assertEqual(ComunidadAutonoma.objects.filter(nombre__startswith='Catalu').count(), 1)
        self.assertEqual(len(self.client.get('/api/lugares/').json()), len(LUGARES_DEMO))


class LimiteFormulariosTests(APITestCase):
    """Los formularios públicos tienen un límite de envíos por IP."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_demasiados_envios_dan_429(self):
        from rest_framework.throttling import ScopedRateThrottle
        datos = {'name': 'Piscina', 'address': 'Calle Mayor 1'}
        with mock.patch.dict(ScopedRateThrottle.THROTTLE_RATES, {'formularios': '2/hour'}):
            codigos = [self.client.post('/api/sugerencias/', datos, format='json').status_code for _ in range(3)]
        self.assertEqual(codigos, [201, 201, status.HTTP_429_TOO_MANY_REQUESTS])


class AdminSoloEnHostsInternosTests(APITestCase):
    """Con DJANGO_ADMIN_ALLOWED_HOSTS, /admin/ da 404 en el resto de hosts."""

    def test_admin_oculto_en_host_publico(self):
        from django.test import override_settings
        with override_settings(ALLOWED_HOSTS=['publico.test', 'interno.test'],
                               ADMIN_ALLOWED_HOSTS=['interno.test']):
            self.assertEqual(self.client.get('/admin/', HTTP_HOST='publico.test').status_code, 404)
            self.assertEqual(self.client.get('/admin/', HTTP_HOST='interno.test').status_code, 302)
            self.assertEqual(self.client.get('/api/lugares/', HTTP_HOST='publico.test').status_code, 200)

    def test_sin_lista_admin_en_todos(self):
        self.assertEqual(self.client.get('/admin/').status_code, 302)


class SaludTests(APITestCase):
    def test_salud(self):
        respuesta = self.client.get('/api/salud/')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json(), {'estado': 'ok'})


class MotivosNoVisibleTests(APITestCase):
    """El admin ve qué le falta a un lugar para salir en el mapa (#35)."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_superuser('jefa', 'jefa@example.org', 'x')

    def _mensajes(self, respuesta):
        return [str(m) for m in respuesta.context['messages']]

    def test_motivos(self):
        lugar = Lugar.objects.create(nombre='Sin nada', estado_aprobacion='pending')
        self.assertEqual(lugar.motivos_no_visible, [
            'falta aprobarlo', 'falta el CIF / NIF', 'falta la cuota',
        ])
        for estado, motivo in (('rejected', 'está rechazado'), ('inactive', 'está inactivo')):
            lugar.estado_aprobacion = estado
            self.assertEqual(lugar.motivos_no_visible[0], motivo)
        self.assertEqual(crear_lugar_publicable('Completo').motivos_no_visible, [])

    def test_misma_regla_que_la_visibilidad(self):
        casos = [
            {}, {'cif': ''}, {'suscripcion_activa': False}, {'estado_aprobacion': 'inactive'},
        ]
        for i, cambios in enumerate(casos):
            lugar = crear_lugar_publicable(f'Lugar {i}', **cambios)
            with self.subTest(cambios=cambios):
                self.assertEqual(not lugar.motivos_no_visible, lugar.puede_publicar_contenido)

    def test_activar_avisa_si_sigue_oculto(self):
        from .models import Contacto
        oculto = Lugar.objects.create(nombre='Club sin cuota', cif='B11111111', estado_aprobacion='pending')
        completo = crear_lugar_publicable('Club al día', estado_aprobacion='pending')
        ids = [
            Contacto.objects.create(name='A', email='a@example.org', subject='Alta', message='-',
                                    lugar_vinculado=lugar, estado_solicitud='converted').id
            for lugar in (oculto, completo)
        ]
        entrar_como_personal(self.client, self.admin)
        respuesta = self.client.post('/admin/lugares/contacto/', {
            'action': 'activar_lugar_vinculado', '_selected_action': ids,
        }, follow=True)
        mensajes = self._mensajes(respuesta)
        self.assertIn('1 lugar(es) aprobado(s): ya salen en la web.', mensajes)
        self.assertIn('«Club sin cuota» aprobado, pero no sale en la web: falta la cuota.', mensajes)

    def test_guardar_aprobado_oculto_avisa(self):
        from django.contrib import admin as django_admin
        from django.contrib.messages.storage.fallback import FallbackStorage
        from django.test import RequestFactory

        lugar = Lugar.objects.create(nombre='Club aprobado', estado_aprobacion='approved')
        peticion = RequestFactory().post('/')
        peticion.user = self.admin
        peticion.session = {}
        peticion._messages = FallbackStorage(peticion)
        django_admin.site._registry[Lugar].save_model(peticion, lugar, form=None, change=True)
        self.assertEqual(
            [str(m) for m in peticion._messages],
            ['«Club aprobado» guardado, pero no sale en la web: falta el CIF / NIF; falta la cuota.'],
        )

    def test_paginas_del_admin(self):
        lugar = Lugar.objects.create(nombre='Club sin cuota', cif='B33333333', estado_aprobacion='approved')
        entrar_como_personal(self.client, self.admin)
        for url in ['/admin/lugares/lugar/', '/admin/lugares/lugar/add/',
                    f'/admin/lugares/lugar/{lugar.id}/change/', '/admin/lugares/lugarclubasociacion/']:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        self.assertContains(self.client.get('/admin/lugares/lugar/'), 'falta la cuota')

    def test_api_aprobar_devuelve_motivos(self):
        lugar = Lugar.objects.create(nombre='Club API', cif='B22222222', estado_aprobacion='pending')
        self.client.force_authenticate(self.admin)
        datos = self.client.post(f'/api/lugares/{lugar.id}/aprobar/').json()
        self.assertFalse(datos['visible'])
        self.assertEqual(datos['motivos_no_visible'], ['falta la cuota'])


class DocumentacionRevisadaTests(APITestCase):
    """Nombre o CIF duplicado: el personal puede darlo por revisado y el aviso nunca se queda anticuado."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_superuser('jefa', 'jefa@example.org', 'x')
        cls.gestora = User.objects.create_user('gestora', 'gestora@example.org', 'x')
        cls.primero = crear_lugar_publicable('Club Repetido', cif='B10000001')
        cls.segundo = crear_lugar_publicable('Club repetido', cif='B10000002', gestor=cls.gestora)

    def _visible(self, lugar):
        return Lugar.objects.publicables().filter(pk=lugar.pk).exists()

    def _guardar_en_admin(self, lugar, **cambios):
        datos = {
            'nombre': lugar.nombre, 'tipo': lugar.tipo, 'cif': lugar.cif,
            'estado_aprobacion': lugar.estado_aprobacion, 'suscripcion_activa': 'on',
        }
        for inline in ('ofertas_deportivas', 'eventos'):
            datos.update({f'{inline}-TOTAL_FORMS': 0, f'{inline}-INITIAL_FORMS': 0})
        datos.update(cambios)
        entrar_como_personal(self.client, self.admin)
        respuesta = self.client.post(f'/admin/lugares/lugar/{lugar.pk}/change/', datos)
        self.assertEqual(respuesta.status_code, 302)
        lugar.refresh_from_db()

    def test_sin_revisar_el_duplicado_bloquea(self):
        self.assertTrue(self.segundo.requiere_documentacion)
        self.assertFalse(self._visible(self.segundo))

    def test_los_dos_visibles_tras_la_revision(self):
        for lugar in (self.primero, self.segundo):
            self._guardar_en_admin(lugar, documentacion_revisada='on')
            self.assertFalse(lugar.requiere_documentacion)
            self.assertEqual(lugar.motivo_documentacion, '')
        # Los guardados posteriores no vuelven a bloquearlos.
        self.primero.save()
        self.segundo.save()
        self.assertTrue(self._visible(self.primero))
        self.assertTrue(self._visible(self.segundo))

    def test_cambiar_cif_o_nombre_anula_la_revision(self):
        for campo, valor in (('cif', 'b10000001'), ('nombre', 'CLUB REPETIDO SUR')):
            with self.subTest(campo=campo):
                Lugar.objects.filter(pk=self.segundo.pk).update(
                    nombre='Club repetido', cif='B10000002', documentacion_revisada=True)
                self.segundo.refresh_from_db()
                # La casilla sigue marcada en el formulario: era la revisión de los datos anteriores.
                self._guardar_en_admin(self.segundo, documentacion_revisada='on', **{campo: valor})
                self.assertFalse(self.segundo.documentacion_revisada)
        self.assertFalse(self.segundo.requiere_documentacion)  # el nombre nuevo ya no está repetido

    def test_cif_duplicado_tras_la_revision_vuelve_a_bloquear(self):
        self._guardar_en_admin(self.segundo, documentacion_revisada='on')
        self.segundo.cif = self.primero.cif
        self.segundo.save(update_fields=['cif'])
        self.segundo.refresh_from_db()
        self.assertFalse(self.segundo.documentacion_revisada)
        self.assertIn('mismo CIF', self.segundo.motivo_documentacion)
        self.assertFalse(self._visible(self.segundo))

    def test_cambiar_datos_y_marcar_la_revision_a_la_vez(self):
        self._guardar_en_admin(self.segundo, cif=self.primero.cif, documentacion_revisada='on')
        self.assertTrue(self.segundo.documentacion_revisada)
        self.assertFalse(self.segundo.requiere_documentacion)

    def test_cambiar_solo_mayusculas_conserva_la_revision(self):
        self._guardar_en_admin(self.segundo, documentacion_revisada='on')
        self._guardar_en_admin(self.segundo, documentacion_revisada='on', nombre='CLUB REPETIDO')
        self.assertTrue(self.segundo.documentacion_revisada)

    def test_update_fields_usa_lo_guardado_y_no_lo_que_hay_en_memoria(self):
        antigua = Lugar.objects.get(pk=self.segundo.pk)
        self._guardar_en_admin(self.segundo, documentacion_revisada='on')
        antigua.nombre = 'Sin guardar'
        antigua.save(update_fields=['estado_aprobacion'])
        self.segundo.refresh_from_db()
        self.assertEqual(self.segundo.nombre, 'Club repetido')
        self.assertTrue(self.segundo.documentacion_revisada)
        self.assertTrue(self._visible(self.segundo))

    def test_update_fields_vacio_no_guarda(self):
        Lugar.objects.filter(pk=self.segundo.pk).update(requiere_documentacion=False)
        self.segundo.save(update_fields=[])
        self.segundo.refresh_from_db()
        self.assertFalse(self.segundo.requiere_documentacion)

    def test_gestora_no_puede_marcarla_ni_la_ve(self):
        self.client.force_authenticate(self.gestora)
        respuesta = self.client.patch(
            f'/api/mi-lugar/{self.segundo.pk}/', {'documentacion_revisada': True}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn('documentacion_revisada', respuesta.json())
        self.segundo.refresh_from_db()
        self.assertFalse(self.segundo.documentacion_revisada)
        self.assertTrue(self.segundo.requiere_documentacion)

    def test_la_api_publica_no_la_muestra(self):
        self.client.force_authenticate(None)
        datos = self.client.get(f'/api/lugares/{self.primero.pk}/').json()
        self.assertNotIn('documentacion_revisada', datos)

    def test_admin_los_campos_calculados_son_de_solo_lectura(self):
        entrar_como_personal(self.client, self.admin)
        pagina = self.client.get(f'/admin/lugares/lugar/{self.segundo.pk}/change/')
        self.assertContains(pagina, 'name="documentacion_revisada"')
        self.assertNotContains(pagina, 'name="requiere_documentacion"')
        self.assertNotContains(pagina, 'name="motivo_documentacion"')

    def _aprobar_por_api(self, lugar):
        self.client.force_authenticate(self.admin)
        visible = self.client.post(f'/api/lugares/{lugar.pk}/aprobar/').json()['visible']
        self.client.force_authenticate(None)
        return visible

    def _activar_en_admin(self, lugar):
        contacto = Contacto.objects.create(name='A', email='a@example.org', subject='Alta', message='-',
                                           lugar_vinculado=lugar, estado_solicitud='converted')
        entrar_como_personal(self.client, self.admin)
        respuesta = self.client.post('/admin/lugares/contacto/', {
            'action': 'activar_lugar_vinculado', '_selected_action': [contacto.pk],
        }, follow=True)
        return '1 lugar(es) aprobado(s): ya salen en la web.' in [str(m) for m in respuesta.context['messages']]

    def test_aprobar_y_activar_dicen_la_visibilidad_real(self):
        """El aviso guardado puede estar anticuado en los dos sentidos: aprobar lo pone al día."""
        for aprobar in (self._aprobar_por_api, self._activar_en_admin):
            for nombre, anticuado in (('Club único', True), ('Club Repetido', False)):
                with self.subTest(accion=aprobar.__name__, nombre=nombre):
                    Lugar.objects.filter(pk=self.segundo.pk).update(
                        nombre=nombre, estado_aprobacion='pending', requiere_documentacion=anticuado)
                    dice_visible = aprobar(self.segundo)
                    self.assertEqual(dice_visible, nombre == 'Club único')
                    self.assertEqual(self._visible(self.segundo), dice_visible)


class ActivoVerificadoTests(APITestCase):
    """Activo (aprobado) frente a verificado (cuota al día), con los dos valores del interruptor (#36)."""

    @classmethod
    def setUpTestData(cls):
        from datetime import timedelta

        from django.utils import timezone

        hoy = timezone.localdate()
        cls.hoy = hoy
        cls.staff = get_user_model().objects.create_user('personal', password='x', is_staff=True)
        # Nombres elegidos para que el orden alfabético NO ponga primero a los verificados.
        cls.sin_cuota = crear_lugar_publicable('A sin cuota', suscripcion_activa=False)
        cls.vencido = crear_lugar_publicable('B cuota vencida', suscripcion_hasta=hoy - timedelta(days=1))
        cls.verificado = crear_lugar_publicable('C verificado', suscripcion_hasta=hoy)
        cls.sin_fecha = crear_lugar_publicable('D verificado sin fecha')
        cls.sin_cif_sin_cuota = crear_lugar_publicable('E sin CIF ni cuota', cif='', suscripcion_activa=False)
        cls.pendiente = crear_lugar_publicable('F pendiente', estado_aprobacion='pending')
        cls.con_documentacion = crear_lugar_publicable('G con documentación')
        Lugar.objects.filter(pk=cls.con_documentacion.pk).update(requiere_documentacion=True)
        cls.evento = Evento.objects.create(lugar=cls.sin_cuota, titulo='Jornada sin cuota')

    def _lista(self, url='/api/lugares/', **params):
        datos = self.client.get(url, params).json()
        filas = datos['results'] if isinstance(datos, dict) else datos
        return [fila['id'] for fila in filas]

    def _busqueda(self, **params):
        return self._lista('/api/lugares/busqueda-avanzada/', **params)

    def test_verificado_segun_cuota_y_fecha(self):
        self.assertFalse(self.sin_cuota.verificado)
        self.assertFalse(self.vencido.verificado)
        self.assertTrue(self.vencido.cuota_vencida)
        self.assertTrue(self.verificado.verificado)  # el último día cubierto aún cuenta
        self.assertTrue(self.sin_fecha.verificado)
        self.assertTrue(self.sin_cuota.activo)
        self.assertFalse(self.pendiente.activo)

    def test_queryset_igual_que_las_propiedades(self):
        for valor in (False, True):
            with self.subTest(mostrar_no_verificados=valor), override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=valor):
                publicables = set(Lugar.objects.publicables().values_list('id', flat=True))
                verificados = set(Lugar.objects.verificados().values_list('id', flat=True))
                for lugar in Lugar.objects.all():
                    self.assertEqual(lugar.id in publicables, lugar.puede_publicar_contenido, lugar.nombre)
                    self.assertEqual(lugar.id in verificados, lugar.verificado, lugar.nombre)

    # --- Por defecto (False): solo salen los verificados ---

    def test_por_defecto_solo_salen_verificados(self):
        esperados = [self.verificado.id, self.sin_fecha.id]
        self.assertEqual(self._lista(), esperados)
        self.assertEqual(self._busqueda(), esperados)
        self.assertEqual(self.client.get(f'/api/lugares/{self.vencido.id}/').status_code, 404)
        self.assertEqual(self.client.get('/api/eventos/').json(), [])

    def test_por_defecto_motivo_de_cuota_vencida(self):
        self.assertEqual(self.vencido.motivos_no_visible,
                         [f"la cuota venció el {self.vencido.suscripcion_hasta:%d/%m/%Y}"])
        self.assertIn('Para renovarla, escríbenos', ' '.join(self.vencido.avisos_publicacion))

    def test_avisos_no_piden_al_gestor_lo_que_no_puede_hacer(self):
        """El CIF y la cuota los pone el equipo: «Mi espacio» dice quién lo hace y a dónde escribir."""
        cif, cuota = self.sin_cif_sin_cuota.avisos_publicacion
        self.assertIn('Lo añade el equipo de Deporteca', cif)
        self.assertIn('Contacto', cif)
        self.assertIn('La marca el equipo de Deporteca', cuota)
        self.con_documentacion.refresh_from_db()
        self.assertIn('Contacto', self.con_documentacion.avisos_publicacion[0])

    def test_personal_ve_verificados_primero(self):
        self.client.force_authenticate(self.staff)
        ids = self._lista()
        self.assertEqual(ids[:2], [self.verificado.id, self.sin_fecha.id])
        self.assertEqual(len(ids), Lugar.objects.count())

    def test_publico_ve_verificado_pero_no_fecha_de_cuota(self):
        fila = self.client.get(f'/api/lugares/{self.verificado.id}/').json()
        self.assertIs(fila['verificado'], True)
        self.assertNotIn('suscripcion_hasta', fila)
        self.assertNotIn('suscripcion_activa', fila)

    # --- Con DEPORTECA_MOSTRAR_NO_VERIFICADOS=True: salen todos los activos, verificados primero ---

    @override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=True)
    def test_interruptor_muestra_activos_sin_cuota(self):
        esperados = [self.verificado.id, self.sin_fecha.id,
                     self.sin_cuota.id, self.vencido.id, self.sin_cif_sin_cuota.id]
        self.assertEqual(self._lista(), esperados)
        self.assertEqual(self._busqueda(), esperados)
        fila = self.client.get(f'/api/lugares/{self.sin_cuota.id}/').json()
        self.assertIs(fila['verificado'], False)
        self.assertEqual([e['titulo'] for e in self.client.get('/api/eventos/').json()], ['Jornada sin cuota'])

    @override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=True)
    def test_interruptor_no_muestra_pendientes_ni_documentacion(self):
        for lugar in (self.pendiente, self.con_documentacion):
            with self.subTest(lugar=lugar.nombre):
                self.assertEqual(self.client.get(f'/api/lugares/{lugar.id}/').status_code, 404)
                self.assertNotIn(lugar.id, self._busqueda())

    @override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=True)
    def test_interruptor_busqueda_por_texto_verificados_primero(self):
        # «sin» está en el nombre de los dos no verificados y del verificado sin fecha.
        self.assertEqual(self._busqueda(q='sin'),
                         [self.sin_fecha.id, self.sin_cuota.id, self.sin_cif_sin_cuota.id])

    @override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=True)
    def test_interruptor_motivos_sin_cuota_ni_cif(self):
        self.assertEqual(self.sin_cif_sin_cuota.motivos_no_visible, [])
        self.assertEqual(self.sin_cif_sin_cuota.avisos_publicacion, [])
        self.assertEqual(self.pendiente.motivos_no_visible, ['falta aprobarlo'])

    @override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=True)
    def test_interruptor_activar_lo_hace_visible(self):
        admin = get_user_model().objects.create_superuser('jefa', 'jefa@example.org', 'x')
        lugar = Lugar.objects.create(nombre='Club recién dado de alta', cif='B44444444', estado_aprobacion='pending')
        contacto = Contacto.objects.create(name='A', email='a@example.org', subject='Alta', message='-',
                                           lugar_vinculado=lugar, estado_solicitud='converted')
        entrar_como_personal(self.client, admin)
        respuesta = self.client.post('/admin/lugares/contacto/', {
            'action': 'activar_lugar_vinculado', '_selected_action': [contacto.id],
        }, follow=True)
        self.assertIn('1 lugar(es) aprobado(s): ya salen en la web.', [str(m) for m in respuesta.context['messages']])
        self.client.logout()
        self.assertEqual(self.client.get(f'/api/lugares/{lugar.id}/').status_code, 200)

    # --- Contacto directo solo en verificados (#38) ---

    CONTACTO = {'telefono': '600111222', 'email': 'hola@example.org', 'web': 'https://example.org',
                'instagram_link': 'club_demo'}

    def _poner_contacto(self, *lugares):
        Lugar.objects.filter(pk__in=[lugar.pk for lugar in lugares]).update(**self.CONTACTO)

    def test_contacto_directo_en_verificados_con_los_dos_valores(self):
        self._poner_contacto(self.verificado)
        for valor in (False, True):
            with self.subTest(mostrar_no_verificados=valor), override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=valor):
                fila = self.client.get(f'/api/lugares/{self.verificado.id}/').json()
                for campo in ('telefono', 'email', 'web'):
                    self.assertEqual(fila[campo], self.CONTACTO[campo])
                busqueda = self.client.get('/api/lugares/busqueda-avanzada/').json()['results']
                self.assertEqual(next(f for f in busqueda if f['id'] == self.verificado.id)['telefono'], '600111222')

    @override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=True)
    def test_interruptor_no_verificado_sin_contacto_directo(self):
        self._poner_contacto(self.sin_cuota, self.vencido)
        for lugar in (self.sin_cuota, self.vencido):
            with self.subTest(lugar=lugar.nombre):
                fila = self.client.get(f'/api/lugares/{lugar.id}/').json()
                self.assertEqual((fila['telefono'], fila['email'], fila['web']), (None, None, None))
                self.assertEqual(fila['instagram_link'], 'club_demo')  # las redes sí se ven
                for lista in (self.client.get('/api/lugares/').json(),
                              self.client.get('/api/lugares/busqueda-avanzada/').json()['results']):
                    fila = next(f for f in lista if f['id'] == lugar.id)
                    self.assertIsNone(fila['telefono'])

    @override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=True)
    def test_personal_y_gestor_ven_su_contacto_aunque_no_este_verificado(self):
        self._poner_contacto(self.sin_cuota)
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.get(f'/api/lugares/{self.sin_cuota.id}/').json()['telefono'], '600111222')
        gestor = get_user_model().objects.create_user('gestora', password='x')
        Lugar.objects.filter(pk=self.sin_cuota.pk).update(gestor=gestor)
        self.client.force_authenticate(gestor)
        fila = self.client.get(f'/api/mi-lugar/{self.sin_cuota.id}/').json()
        self.assertEqual(fila['telefono'], '600111222')
        self.assertIs(fila['verificado'], False)

    def test_gestor_distingue_cuota_vencida(self):
        # «Mi espacio» muestra «Cuota vencida» cuando la cuota sigue marcada pero ya no está verificado.
        gestor = get_user_model().objects.create_user('gestora', password='x')
        Lugar.objects.filter(pk=self.vencido.pk).update(gestor=gestor)
        self.client.force_authenticate(gestor)
        detalle = self.client.get(f'/api/mi-lugar/{self.vencido.id}/').json()
        lista = self.client.get('/api/mi-lugar/').json()
        self.assertEqual(len(lista), 1)
        for fila in (detalle, lista[0]):
            self.assertIs(fila['suscripcion_activa'], True)
            self.assertIs(fila['verificado'], False)

    def test_admin_muestra_columnas_y_campo(self):
        admin = get_user_model().objects.create_superuser('jefa', 'jefa@example.org', 'x')
        entrar_como_personal(self.client, admin)
        self.assertContains(self.client.get('/admin/lugares/lugar/'), 'Verificado (cuota al día)')
        self.assertContains(self.client.get(f'/admin/lugares/lugar/{self.vencido.id}/change/'),
                            'name="suscripcion_hasta"')
        self.assertContains(self.client.get('/admin/lugares/lugar/'), 'la cuota venció el')


class CamposDelAdminTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser('jefa', 'jefa@example.org', 'x')
        entrar_como_personal(self.client, self.admin)

    def test_el_cif_dice_que_hace_falta_para_publicar(self):
        ayuda = 'Necesario para que el lugar salga en la web.'
        for seccion in ('lugar', 'lugargimnasio'):
            with self.subTest(seccion=seccion):
                pagina = self.client.get(f'/admin/lugares/{seccion}/add/')
                self.assertContains(pagina, 'CIF / NIF')
                self.assertContains(pagina, ayuda)
        with override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=True):
            self.assertNotContains(self.client.get('/admin/lugares/lugar/add/'), ayuda)

    def test_la_cuota_dice_si_hace_falta_para_publicar(self):
        ayuda = 'Sin ella, el lugar no sale en la web.'
        self.assertContains(self.client.get('/admin/lugares/lugar/add/'), ayuda, count=1)
        self.assertContains(self.client.get('/admin/lugares/lugar/add/'), ayuda, count=1)  # no se acumula
        with override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=True):
            self.assertNotContains(self.client.get('/admin/lugares/lugar/add/'), ayuda)

    def test_la_ficha_tiene_todos_los_campos_de_antes(self):
        from django.contrib import admin as django_admin
        campos = {c for _, grupo in django_admin.site._registry[Lugar].fieldsets for c in grupo['fields']}
        self.assertEqual(campos, {
            'nombre', 'tipo', 'accesible', 'que_falta', 'estado_aprobacion', 'cif', 'suscripcion_activa',
            'suscripcion_hasta', 'falta_documentacion', 'motivo_documentacion', 'documentacion_revisada',
            'descripcion', 'direccion', 'latitud', 'longitud', 'gestor', 'aviso_publicacion_enviado',
            'comunidad_autonoma', 'provincia', 'email', 'telefono', 'web', 'instagram_link', 'x_link',
            'logo', 'logo_url',
        })


    def _guardar(self, lugar, seccion='lugar', **datos):
        """Envía la ficha del admin con lo guardado y los cambios de `datos`; devuelve los avisos."""
        url = f'/admin/lugares/{seccion}/{lugar.pk}/change/'
        formulario = self.client.get(url).context['adminform'].form
        campos = {c: formulario[c].value() for c in formulario.fields}
        campos = {c: v for c, v in campos.items() if v not in (None, False, '')}
        for inline in ('ofertas_deportivas', 'eventos'):
            campos.update({f'{inline}-TOTAL_FORMS': 0, f'{inline}-INITIAL_FORMS': 0})
        respuesta = self.client.post(url, {**campos, **datos}, follow=True)
        lugar.refresh_from_db()
        return [str(m) for m in respuesta.context['messages']]

    def test_ninguna_casilla_borra_lo_que_tiene_elegido(self):
        lugar = crear_lugar_publicable('Club Norte', gestor=self.admin)
        contacto = Contacto.objects.create(name='A', email='a@example.org', subject='x', message='x')
        for url in (f'lugar/{lugar.pk}/change/', 'lugar/add/', 'evento/add/', 'provincia/add/',
                    f'contacto/{contacto.pk}/change/'):
            with self.subTest(url=url):
                pagina = self.client.get(f'/admin/lugares/{url}')
                self.assertEqual(pagina.status_code, 200)
                self.assertNotContains(pagina, 'delete-related')
                self.assertContains(pagina, 'add-related')  # los demás iconos siguen

    def test_al_completar_lo_que_faltaba_dice_que_ya_sale(self):
        lugar = crear_lugar_publicable('Club Norte', cif='')
        aviso = '«Club Norte» ya sale en la web.'
        self.assertIn(aviso, self._guardar(lugar, cif='B7654321'))
        self.assertTrue(lugar.puede_publicar_contenido)
        self.assertNotIn(aviso, self._guardar(lugar, telefono='600'))  # ya salía: no se repite
        self.assertEqual(lugar.telefono, '600')

    def test_en_las_secciones_por_tipo_el_tipo_no_se_cambia(self):
        lugar = crear_lugar_publicable('Gimnasio', tipo='gimnasio')
        url = f'/admin/lugares/lugargimnasio/{lugar.pk}/change/'
        self.assertNotContains(self.client.get(url), 'name="tipo"')
        self.assertContains(self.client.get(url), 'field-tipo"')  # pero se ve
        self.assertNotContains(self.client.get('/admin/lugares/lugargimnasio/add/'), 'field-tipo"')
        self._guardar(lugar, 'lugargimnasio', tipo='piscina', telefono='600')
        self.assertEqual((lugar.tipo, lugar.telefono), ('gimnasio', '600'))
        self._guardar(lugar, tipo='piscina')  # desde «Lugares deportivos», sí
        self.assertEqual(lugar.tipo, 'piscina')

    def test_un_lugar_creado_en_una_seccion_lleva_su_tipo(self):
        datos = {'nombre': 'Nuevo', 'estado_aprobacion': 'pending'}
        for inline in ('ofertas_deportivas', 'eventos'):
            datos.update({f'{inline}-TOTAL_FORMS': 0, f'{inline}-INITIAL_FORMS': 0})
        self.client.post('/admin/lugares/lugarpiscina/add/', datos)
        self.assertEqual(Lugar.objects.get(nombre='Nuevo').tipo, 'piscina')


class SiguientePasoEnLaFichaTests(TestCase):
    """La ficha del admin dice cómo está el lugar y qué hacer, y deja aprobarlo con un botón."""

    def setUp(self):
        User = get_user_model()
        self.jefa = User.objects.create_superuser('jefa', 'jefa@example.org', 'x')
        self.gestora = User.objects.create_user('gestora', 'gestora@example.org', 'x')
        self.hoy = timezone.localdate()
        entrar_como_personal(self.client, self.jefa)

    def _pendiente(self, nombre='Club Nuevo', **campos):
        return crear_lugar_publicable(nombre, **{
            'estado_aprobacion': 'pending', 'suscripcion_activa': False, 'gestor': self.gestora, **campos})

    def _url(self, lugar, pagina, seccion='lugar'):
        return f'/admin/lugares/{seccion}/{lugar.pk}/{pagina}/'

    def _situacion(self, lugar, seccion='lugar'):
        return self.client.get(self._url(lugar, 'change', seccion)).context['situacion']

    def _aprobar(self, lugar, pagina='aprobar', seccion='lugar', **datos):
        """Pulsa el botón de la confirmación; devuelve los avisos que salen después en la ficha."""
        with self.captureOnCommitCallbacks(execute=True):
            respuesta = self.client.post(self._url(lugar, pagina, seccion), datos)
        self.assertRedirects(respuesta, self._url(lugar, 'change', seccion), fetch_redirect_response=False)
        lugar.refresh_from_db()
        return [str(m) for m in self.client.get(respuesta.url).context['messages']]

    def test_que_dice_en_cada_caso(self):
        ayer = self.hoy - datetime.timedelta(days=1)
        # campos del lugar → (título, lo que falta) sin y con los no verificados a la vista
        visible = ('Este lugar sale en la web', [])
        basica = ('Este lugar sale en la web, con la ficha básica', [])
        oculto = 'Este lugar está aprobado, pero no sale en la web'
        pendiente = 'Este lugar está por aprobar: todavía no sale en la web'
        casos = {
            'visible': ({}, visible, visible),
            'pendiente': ({'estado_aprobacion': 'pending', 'suscripcion_activa': False},
                          (pendiente, ['suscripcion_activa']), (pendiente, [])),
            'sin cuota': ({'suscripcion_activa': False}, (oculto, ['suscripcion_activa']), basica),
            'cuota vencida': ({'suscripcion_hasta': ayer}, (oculto, ['suscripcion_hasta']), basica),
            'sin CIF': ({'cif': ''}, (oculto, ['cif']), visible),
            'rechazado': ({'estado_aprobacion': 'rejected'},
                          *[('Este lugar está rechazado: no sale en la web', [])] * 2),
            'inactivo': ({'estado_aprobacion': 'inactive'},
                         *[('Este lugar está inactivo: no sale en la web', [])] * 2),
        }
        for nombre, (campos, *esperados) in casos.items():
            lugar = crear_lugar_publicable(nombre, **campos)
            for mostrar, esperado in zip((False, True), esperados):
                with self.subTest(nombre, mostrar=mostrar), override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=mostrar):
                    recuadro = self._situacion(lugar)
                    self.assertEqual((recuadro['titulo'], [f['campo'] for f in recuadro['falta']]), esperado)
                    self.assertTrue(recuadro['siguiente'])
                    self.assertEqual(bool(recuadro['enlace']), lugar.puede_publicar_contenido)

    def test_documentacion_dice_con_que_lugar_coincide(self):
        primero = crear_lugar_publicable('Repetido', cif='B1')
        segundo = crear_lugar_publicable('Repetido', cif='B2')
        falta = self._situacion(segundo)['falta'][0]
        self.assertEqual(falta['campo'], 'documentacion_revisada')
        self.assertEqual(falta['repetidos'], [{'nombre': 'Repetido', 'enlace': self._url(primero, 'change')}])
        Lugar.objects.filter(pk=primero.pk).update(nombre='Otro nombre')
        self.assertIn('Guarda la ficha y se desbloqueará', self._situacion(segundo)['falta'][0]['texto'])

    def test_botones_segun_el_estado(self):
        casos = [
            ({}, ['Aprobar y marcar la cuota como pagada', 'Aprobar']),
            ({'suscripcion_activa': True}, ['Aprobar']),  # la cuota ya está al día
            ({'estado_aprobacion': 'rejected'}, ['Aprobar y marcar la cuota como pagada', 'Aprobar']),
            ({'estado_aprobacion': 'approved'}, []),
        ]
        for n, (campos, textos) in enumerate(casos):
            with self.subTest(campos=campos):
                botones = self._situacion(self._pendiente(f'Club {n}', **campos))['botones']
                self.assertEqual([b['texto'] for b in botones], textos)
                for boton in botones:
                    self.assertEqual(self.client.get(boton['enlace']).status_code, 200)

    def test_con_errores_en_el_formulario_ensena_lo_guardado(self):
        lugar = self._pendiente()
        datos = {'nombre': '', 'tipo': 'otro', 'estado_aprobacion': 'approved'}
        for inline in ('ofertas_deportivas', 'eventos'):
            datos.update({f'{inline}-TOTAL_FORMS': 0, f'{inline}-INITIAL_FORMS': 0})
        respuesta = self.client.post(self._url(lugar, 'change'), datos)
        self.assertTrue(respuesta.context['errors'])
        self.assertIn('por aprobar', respuesta.context['situacion']['titulo'])

    def test_abrir_la_confirmacion_no_cambia_nada(self):
        lugar = self._pendiente()
        antes = Lugar.objects.filter(pk=lugar.pk).values().get()
        for pagina in ('aprobar', 'aprobar-con-cuota'):
            with self.captureOnCommitCallbacks(execute=True):
                self.assertEqual(self.client.get(self._url(lugar, pagina)).status_code, 200)
        self.assertEqual(Lugar.objects.filter(pk=lugar.pk).values().get(), antes)
        self.assertEqual(len(mail.outbox), 0)

    def test_la_confirmacion_cuenta_lo_que_va_a_pasar(self):
        lugar = self._pendiente('Club <b>Sur</b>')
        pagina = self.client.get(self._url(lugar, 'aprobar-con-cuota'))
        self.assertContains(pagina, 'Club &lt;b&gt;Sur&lt;/b&gt;')
        self.assertContains(pagina, 'Saldrá en la web al momento.')
        self.assertContains(pagina, 'recibirá un correo en gestora@example.org')
        pagina = self.client.get(self._url(lugar, 'aprobar'))
        self.assertContains(pagina, 'Todavía no saldrá en la web: falta la cuota.')
        Lugar.objects.filter(pk=lugar.pk).update(gestor=None)
        self.assertContains(self.client.get(self._url(lugar, 'aprobar-con-cuota')), 'No se avisará a nadie')
        # Un duplicado que aún no está anotado: se comprueba en el momento, como al guardar.
        crear_lugar_publicable('Otro', cif=lugar.cif)
        self.assertContains(self.client.get(self._url(lugar, 'aprobar-con-cuota')), 'documentación pendiente')

    def test_aprobar_y_marcar_la_cuota(self):
        lugar = self._pendiente()
        solicitud = Contacto.objects.create(name='A', email='a@example.org', subject='Alta', message='-',
                                            lugar_vinculado=lugar)
        hasta = self.hoy + datetime.timedelta(days=365)
        avisos = self._aprobar(lugar, 'aprobar-con-cuota', suscripcion_hasta=hasta.isoformat())
        self.assertIn('«Club Nuevo» aprobado: ya sale en la web.', avisos)
        self.assertTrue(Lugar.objects.publicables().filter(pk=lugar.pk).exists())
        self.assertEqual(lugar.suscripcion_hasta, hasta)
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado_solicitud, 'activated')
        self.assertEqual([correo.to for correo in mail.outbox], [['gestora@example.org']])
        historial = self.client.get(self._url(lugar, 'history'))
        self.assertContains(historial, f'Lugar aprobado. Cuota pagada hasta el {hasta:%d/%m/%Y}.')

    def test_aprobar_sin_cuota_dice_por_que_no_se_ve(self):
        lugar = self._pendiente()
        self.assertIn('«Club Nuevo» aprobado, pero no sale en la web: falta la cuota.', self._aprobar(lugar))
        self.assertEqual((lugar.estado_aprobacion, lugar.suscripcion_activa), ('approved', False))
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(self._situacion(lugar)['botones'], [])

    @override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=True)
    def test_aprobar_sin_cuota_si_el_interruptor_los_muestra(self):
        lugar = self._pendiente()
        self.assertContains(self.client.get(self._url(lugar, 'aprobar')), 'con la ficha básica')
        self.assertIn('«Club Nuevo» aprobado: ya sale en la web.', self._aprobar(lugar))
        self.assertEqual(len(mail.outbox), 1)

    def test_con_la_cuota_pero_oculto_por_otra_cosa(self):
        crear_lugar_publicable('Repetido')
        for campos, motivo in (({'cif': ''}, 'falta el CIF / NIF'), ({'nombre': 'Repetido'}, 'documentación pendiente')):
            with self.subTest(motivo=motivo):
                lugar = self._pendiente(**campos)
                avisos = self._aprobar(lugar, 'aprobar-con-cuota')
                self.assertTrue(any('pero no sale en la web' in a and motivo in a for a in avisos), avisos)
                self.assertTrue(lugar.suscripcion_activa)
        self.assertEqual(len(mail.outbox), 0)

    def test_fecha_de_la_cuota(self):
        ayer = self.hoy - datetime.timedelta(days=1)
        lugar = self._pendiente(suscripcion_activa=True, suscripcion_hasta=ayer)
        url = self._url(lugar, 'aprobar-con-cuota')
        self.assertIsNone(self.client.get(url).context['form'].initial['suscripcion_hasta'])
        self.assertContains(self.client.post(url, {'suscripcion_hasta': ayer.isoformat()}), 'Esa fecha ya ha pasado')
        lugar.refresh_from_db()
        self.assertEqual(lugar.estado_aprobacion, 'pending')
        self._aprobar(lugar, 'aprobar-con-cuota', suscripcion_hasta='')  # vacía = sin fecha de fin
        self.assertIsNone(lugar.suscripcion_hasta)
        self.assertTrue(lugar.puede_publicar_contenido)

    def test_no_pisa_lo_que_el_gestor_cambia_a_la_vez(self):
        lugar = self._pendiente(descripcion='Antes')
        original = Lugar.save

        def guardar(self, *args, **kwargs):
            Lugar.objects.filter(pk=self.pk).update(descripcion='Del gestor')
            return original(self, *args, **kwargs)

        with mock.patch.object(Lugar, 'save', guardar):
            self._aprobar(lugar)
        self.assertEqual((lugar.descripcion, lugar.estado_aprobacion), ('Del gestor', 'approved'))

    def test_ya_aprobado_no_cambia_nada(self):
        lugar = self._pendiente(estado_aprobacion='approved')
        self.assertIn('«Club Nuevo» ya estaba aprobado. No se ha cambiado nada.',
                      self._aprobar(lugar, 'aprobar-con-cuota'))
        self.assertFalse(lugar.suscripcion_activa)

    def test_hace_falta_permiso_de_cambio(self):
        from django.contrib.auth.models import Permission
        lugar = self._pendiente()
        lectora = get_user_model().objects.create_user('lectora', password='x', is_staff=True)
        lectora.user_permissions.add(Permission.objects.get(codename='view_lugar'))
        entrar_como_personal(self.client, lectora)
        recuadro = self._situacion(lugar)
        self.assertEqual((recuadro['puede_cambiar'], recuadro['botones']), (False, []))
        for usuario, esperado in ((lectora, 403), (self.gestora, 302), (None, 302)):  # 302: a la página de entrada
            self.client.logout()
            if usuario:
                entrar_como_personal(self.client, usuario)
            for pagina in ('aprobar', 'aprobar-con-cuota'):
                for metodo in (self.client.get, self.client.post):
                    with self.subTest(usuario=usuario, pagina=pagina, metodo=metodo.__name__):
                        respuesta = metodo(self._url(lugar, pagina))
                        self.assertEqual(respuesta.status_code, esperado)
                        if esperado == 302:
                            self.assertNotIn('/change/', respuesta.url)
        lugar.refresh_from_db()
        self.assertEqual(lugar.estado_aprobacion, 'pending')

    def test_el_boton_pide_csrf(self):
        from django.test import Client
        lugar = self._pendiente()
        cliente = Client(enforce_csrf_checks=True)
        entrar_como_personal(cliente, self.jefa)
        self.assertEqual(cliente.post(self._url(lugar, 'aprobar')).status_code, 403)

    def test_secciones_por_tipo(self):
        lugar = self._pendiente(tipo='gimnasio')
        self.assertEqual(self._situacion(lugar, 'lugargimnasio')['botones'][0]['enlace'],
                         self._url(lugar, 'aprobar-con-cuota', 'lugargimnasio'))
        self._aprobar(lugar, 'aprobar-con-cuota', 'lugargimnasio')
        self.assertTrue(lugar.puede_publicar_contenido)
        self.assertEqual(len(mail.outbox), 1)
        # Un gimnasio no está en la sección de piscinas.
        self.assertRedirects(self.client.get(self._url(lugar, 'aprobar', 'lugarpiscina')), '/admin/')


class MenuDelAdminTests(TestCase):
    """El menú va por tareas, con el nombre de Deporteca, y no esconde ni enseña de más."""

    def _grupos(self, usuario):
        entrar_como_personal(self.client, usuario)
        return {grupo['name']: [m['object_name'] for m in grupo['models']]
                for grupo in self.client.get('/admin/').context['app_list']}

    def test_orden_y_nada_perdido(self):
        from django.contrib import admin as django_admin
        jefa = get_user_model().objects.create_superuser('jefa', 'jefa@example.org', 'x')
        grupos = self._grupos(jefa)
        self.assertEqual(list(grupos), ['Día a día', 'Contenido de la web', 'Cuentas y acceso', 'Catálogos', 'Registros'])
        self.assertEqual(grupos['Día a día'][:2], ['ContactoPendiente', 'Lugar'])
        self.assertEqual(grupos['Día a día'][-1], 'LugarOtro')
        # Si un modelo nuevo no se añade a GRUPOS_DEL_MENU, sale en un grupo de más y falla la línea de arriba.
        self.assertEqual(sorted(m for modelos in grupos.values() for m in modelos),
                         sorted(m._meta.object_name for m in django_admin.site._registry))

    def test_textos_de_deporteca(self):
        jefa = get_user_model().objects.create_superuser('jefa', 'jefa@example.org', 'x')
        entrar_como_personal(self.client, jefa)
        pagina = self.client.get('/admin/')
        self.assertContains(pagina, 'Administración de Deporteca')
        self.assertContains(pagina, 'Doble factor (2FA)')
        self.assertNotContains(pagina, 'Django')
        self.assertNotContains(pagina, '>Authenticator')  # el nombre; la dirección sí lo lleva
        self.assertContains(self.client.get('/admin/mfa/authenticator/'), 'Doble factor de cada cuenta')
        self.assertEqual(self.client.get('/admin/lugares/').status_code, 200)  # las direcciones no cambian

    def test_respeta_los_permisos(self):
        from django.contrib.auth.models import Permission
        redactora = get_user_model().objects.create_user('redactora', password='x', is_staff=True)
        redactora.user_permissions.add(Permission.objects.get(codename='change_articulo'))
        self.assertEqual(self._grupos(redactora), {'Contenido de la web': ['Articulo']})


class PortadaDelAdminTests(TestCase):
    """«Qué hay que hacer hoy»: cada tarjeta cuenta lo mismo que la lista que abre."""

    def setUp(self):
        self.jefa = get_user_model().objects.create_superuser('jefa', 'jefa@example.org', 'x')
        entrar_como_personal(self.client, self.jefa)
        self.hoy = timezone.localdate()

    def _tareas(self):
        return {t['nombre']: t for t in self.client.get('/admin/').context['tareas']}

    def _nombres_de_la_lista(self, tarea):
        respuesta = self.client.get(tarea['enlace'])
        self.assertEqual(respuesta.status_code, 200)  # un filtro no válido redirige con ?e=1
        return sorted(str(getattr(fila, 'nombre', None) or fila.name) for fila in respuesta.context['cl'].result_list)

    def _crear_de_todo(self):
        dia = datetime.timedelta(days=1)
        Lugar.objects.create(nombre='Pendiente')
        crear_lugar_publicable('Visible')
        crear_lugar_publicable('Termina en 30', suscripcion_hasta=self.hoy + 30 * dia)
        crear_lugar_publicable('Termina en 31', suscripcion_hasta=self.hoy + 31 * dia)
        crear_lugar_publicable('Vencido', suscripcion_hasta=self.hoy - dia)
        crear_lugar_publicable('Vencido e inactivo', suscripcion_hasta=self.hoy - dia, estado_aprobacion='inactive')
        crear_lugar_publicable('Sin cuota', suscripcion_activa=False)
        crear_lugar_publicable('Sin CIF', cif='')
        crear_lugar_publicable('Repetido', cif='B1')
        crear_lugar_publicable('Repetido', cif='B2')
        crear_lugar_publicable('Repetido', cif='B3', estado_aprobacion='rejected')
        datos = {'email': 'a@example.org', 'subject': 'x', 'message': 'x'}
        Contacto.objects.create(name='Alta sin lugar', tipo='alta', **datos)
        Contacto.objects.create(name='Alta con lugar', tipo='alta', **datos,
                                lugar_vinculado=Lugar.objects.get(nombre='Pendiente'))
        Contacto.objects.create(name='Consulta', tipo='consulta', **datos)
        vieja = Contacto.objects.create(name='Consulta vieja', tipo='consulta', **datos)
        Contacto.objects.filter(pk=vieja.pk).update(created_at=timezone.now() - 9 * dia)

    def test_enlaza_al_manual(self):
        self.assertContains(self.client.get('/admin/'), '/blob/main/docs/es/manual-administracion.md"')

    def test_cada_tarjeta_cuenta_lo_que_ensena_su_lista(self):
        self._crear_de_todo()
        comunes = {
            'solicitudes sin lugar creado': ['Alta sin lugar'],
            'lugares por aprobar': ['Pendiente'],
            'cuotas por renovar': ['Termina en 30', 'Vencido'],
            'documentación por revisar': ['Repetido'],
            'mensajes de los últimos 7 días': ['Consulta'],
        }
        ocultos = {False: ['Repetido', 'Sin CIF', 'Sin cuota', 'Vencido'], True: ['Repetido']}
        for valor, nombres in ocultos.items():
            with self.subTest(mostrar_no_verificados=valor), override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=valor):
                tareas = self._tareas()
                esperado = {**comunes, 'lugares aprobados que no se ven': nombres}
                self.assertEqual({n: self._nombres_de_la_lista(t) for n, t in tareas.items()}, esperado)
                self.assertEqual({n: t['total'] for n, t in tareas.items()}, {n: len(v) for n, v in esperado.items()})

    def test_dice_el_motivo_y_enlaza_al_lugar(self):
        lugar = crear_lugar_publicable('Club <b>Sur</b>', suscripcion_activa=False)
        pagina = self.client.get('/admin/')
        self.assertContains(pagina, '1 lugar aprobado que no sale en la web')
        self.assertContains(pagina, f'/admin/lugares/lugar/{lugar.pk}/change/')
        self.assertContains(pagina, 'Club &lt;b&gt;Sur&lt;/b&gt;</a>: falta la cuota')

    def test_muchos_lugares_no_alargan_la_portada_ni_suman_consultas(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        crear_lugar_publicable('Club 0', suscripcion_activa=False)
        self.client.get('/admin/')
        with CaptureQueriesContext(connection) as con_uno:
            self.client.get('/admin/')
        for n in range(1, 8):
            crear_lugar_publicable(f'Club {n}', suscripcion_activa=False)
        with self.assertNumQueries(len(con_uno)):
            pagina = self.client.get('/admin/')
        self.assertEqual(len(pagina.context['tareas'][0]['ejemplos']), 5)
        self.assertContains(pagina, 'y 3 más en la lista')

    def test_sin_nada_pendiente(self):
        crear_lugar_publicable('Visible')
        self.assertContains(self.client.get('/admin/'), 'Todo al día: ahora mismo no hay nada pendiente.')

    def test_solo_ensena_lo_que_la_persona_puede_ver(self):
        from django.contrib.auth.models import Permission
        self._crear_de_todo()
        casos = {
            'view_lugar': {'lugares por aprobar', 'lugares aprobados que no se ven', 'cuotas por renovar',
                           'documentación por revisar'},
            'change_contacto': {'mensajes de los últimos 7 días'},
            'view_contactopendiente': {'solicitudes sin lugar creado'},
            'change_articulo': set(),
        }
        for permiso, esperado in casos.items():
            with self.subTest(permiso=permiso):
                persona = get_user_model().objects.create_user(permiso, password='x', is_staff=True)
                persona.user_permissions.add(Permission.objects.get(codename=permiso))
                entrar_como_personal(self.client, persona)
                self.assertEqual(set(self._tareas()), esperado)
                contiene = self.assertContains if esperado else self.assertNotContains
                contiene(self.client.get('/admin/'), 'Qué hay que hacer hoy')

    def test_las_secciones_por_tipo_tambien_filtran(self):
        crear_lugar_publicable('Gimnasio sin cuota', tipo='gimnasio', suscripcion_activa=False)
        crear_lugar_publicable('Piscina sin cuota', tipo='piscina', suscripcion_activa=False)
        lista = self.client.get('/admin/lugares/lugargimnasio/?situacion=ocultos').context['cl'].result_list
        self.assertEqual([lugar.nombre for lugar in lista], ['Gimnasio sin cuota'])


class CuentasTests(TestCase):
    """Cuentas de gestores con allauth en /api/auth/ (#71)."""

    base = '/api/auth/browser/v1'
    email = 'gestora@example.org'
    clave = 'Una-clave-larga-2026'

    def setUp(self):
        from django.core.cache import cache
        cache.clear()  # los límites de intentos se guardan en la caché

    def _post(self, ruta, datos, cliente=None):
        import json
        return (cliente or self.client).post(f'{self.base}{ruta}', json.dumps(datos), content_type='application/json')

    def _codigo(self):
        import re
        from django.core import mail
        cuerpo = mail.outbox[-1].body
        return re.search(r'^\s*([A-Z0-9]{4}-[A-Z0-9]{4})\s*$', cuerpo, re.MULTILINE).group(1)

    def _pendiente(self, respuesta):
        return [f['id'] for f in respuesta.json()['data']['flows'] if f.get('is_pending')]

    def test_registro_confirmacion_y_sesion(self):
        from django.core import mail
        respuesta = self._post('/auth/signup', {'email': self.email, 'password': self.clave})
        self.assertEqual(respuesta.status_code, 401)  # registrada, pero sin sesión hasta confirmar
        self.assertEqual(self._pendiente(respuesta), ['verify_email'])
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(mail.outbox[0].subject.startswith('[Deporteca]'))

        # Sin confirmar el correo no se puede entrar
        otro = self.client_class()
        entrar = self._post('/auth/login', {'email': self.email, 'password': self.clave}, otro)
        self.assertIn(entrar.status_code, (400, 401))
        self.assertEqual(otro.get(f'{self.base}/auth/session').status_code, 401)

        # Con el código del correo queda confirmada y con la sesión iniciada
        confirmar = self._post('/auth/email/verify', {'key': self._codigo()})
        self.assertEqual(confirmar.status_code, 200)
        self.assertTrue(confirmar.json()['meta']['is_authenticated'])
        self.assertEqual(self.client.get(f'{self.base}/auth/session').status_code, 200)

        # Salir
        self.assertEqual(self.client.delete(f'{self.base}/auth/session').status_code, 401)
        self.assertEqual(self.client.get(f'{self.base}/auth/session').status_code, 401)

    def test_los_correos_con_codigo_dicen_cuanto_dura(self):
        from django.conf import settings
        from django.core import mail
        self._post('/auth/signup', {'email': self.email, 'password': self.clave})
        self._post('/auth/email/verify', {'key': self._codigo()})
        self._post('/auth/password/request', {'email': self.email}, self.client_class())
        confirmar, cambiar = mail.outbox
        self.assertEqual(confirmar.subject, '[Deporteca] Confirma tu correo')
        self.assertEqual(cambiar.subject, '[Deporteca] Código para cambiar tu contraseña')
        self.assertIn(f'Dura {settings.ACCOUNT_EMAIL_VERIFICATION_BY_CODE_TIMEOUT // 60} minutos', confirmar.body)
        self.assertIn(f'Dura solo {settings.ACCOUNT_PASSWORD_RESET_BY_CODE_TIMEOUT // 60} minutos', cambiar.body)

    def test_gestor_no_es_personal(self):
        self._post('/auth/signup', {'email': self.email, 'password': self.clave})
        self._post('/auth/email/verify', {'key': self._codigo()})
        usuario = get_user_model().objects.get(email=self.email)
        self.assertFalse(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)
        self.assertEqual(self.client.get('/admin/').status_code, 302)  # el admin lo manda al login

    def test_clave_debil_rechazada(self):
        respuesta = self._post('/auth/signup', {'email': self.email, 'password': '12345678'})
        self.assertEqual(respuesta.status_code, 400)
        self.assertFalse(get_user_model().objects.filter(email=self.email).exists())

    def test_recuperar_clave_por_codigo(self):
        from allauth.account.models import EmailAddress
        from django.core import mail
        usuario = get_user_model().objects.create_user('gestora', self.email, self.clave)
        EmailAddress.objects.create(user=usuario, email=self.email, verified=True, primary=True)
        pedir = self._post('/auth/password/request', {'email': self.email})
        self.assertEqual(pedir.status_code, 401)
        self.assertEqual(self._pendiente(pedir), ['password_reset_by_code'])
        self.assertEqual(len(mail.outbox), 1)
        nueva = 'Otra-clave-larga-2027'
        cambiar = self._post('/auth/password/reset', {'key': self._codigo(), 'password': nueva})
        self.assertIn(cambiar.status_code, (200, 401))
        usuario.refresh_from_db()
        self.assertTrue(usuario.check_password(nueva))

    def _cambiar_clave(self, nueva='Otra-clave-larga-2027'):
        from allauth.account.models import EmailAddress
        usuario = get_user_model().objects.create_user('gestora', self.email, self.clave)
        EmailAddress.objects.create(user=usuario, email=self.email, verified=True, primary=True)
        self._post('/auth/password/request', {'email': self.email})
        respuesta = self._post('/auth/password/reset', {'key': self._codigo(), 'password': nueva})
        usuario.refresh_from_db()
        return usuario, respuesta

    @override_settings(FRONTEND_URL='https://web.example.org')
    def test_aviso_al_cambiar_la_clave(self):
        from django.core import mail
        self._cambiar_clave()
        self.assertEqual(len(mail.outbox), 2)  # el código y el aviso
        aviso = mail.outbox[1]
        self.assertEqual(aviso.to, [self.email])
        self.assertEqual(aviso.subject, '[Deporteca] Tu contraseña ha cambiado')
        self.assertIn('https://web.example.org/cuenta/recuperar', aviso.body)
        self.assertNotIn('Otra-clave-larga-2027', aviso.body)

    def test_clave_rechazada_no_avisa(self):
        from django.core import mail
        usuario, respuesta = self._cambiar_clave(nueva='12345678')
        self.assertEqual(respuesta.status_code, 400)
        self.assertTrue(usuario.check_password(self.clave))
        self.assertEqual(len(mail.outbox), 1)  # solo el código

    def test_si_falla_el_aviso_la_clave_se_cambia_igual(self):
        from unittest.mock import patch
        from allauth.account.adapter import DefaultAccountAdapter
        enviar = DefaultAccountAdapter.send_mail

        def falla_el_aviso(adaptador, plantilla, *args, **kwargs):
            if plantilla == 'account/email/password_reset':
                raise OSError('servidor de correo caído')
            return enviar(adaptador, plantilla, *args, **kwargs)

        with patch.object(DefaultAccountAdapter, 'send_mail', falla_el_aviso), \
                self.assertLogs('lugares.cuentas', level='ERROR'):
            usuario, respuesta = self._cambiar_clave()
        self.assertIn(respuesta.status_code, (200, 401))
        self.assertTrue(usuario.check_password('Otra-clave-larga-2027'))

    def test_correo_desconocido_no_se_distingue(self):
        # Pedir el cambio de contraseña de un correo que no existe responde igual
        respuesta = self._post('/auth/password/request', {'email': 'nadie@example.org'})
        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(self._pendiente(respuesta), ['password_reset_by_code'])

    def test_registro_con_correo_existente_no_se_distingue(self):
        from django.core import mail
        from django.core.cache import cache
        self._post('/auth/signup', {'email': self.email, 'password': self.clave})
        cache.clear()  # como si pasaran unos segundos (1 correo de confirmación cada 10 s por dirección)
        segundo = self._post('/auth/signup', {'email': self.email, 'password': self.clave}, self.client_class())
        self.assertEqual(segundo.status_code, 401)  # misma respuesta que un registro nuevo
        self.assertEqual(get_user_model().objects.filter(email=self.email).count(), 1)
        self.assertEqual(len(mail.outbox), 2)  # al dueño del correo le llega un aviso

    def test_limite_de_intentos_fallidos(self):
        from allauth.account.models import EmailAddress
        usuario = get_user_model().objects.create_user('gestora', self.email, self.clave)
        EmailAddress.objects.create(user=usuario, email=self.email, verified=True, primary=True)
        errores = [self._post('/auth/login', {'email': self.email, 'password': 'mal'}).json()['errors'][0]['code']
                   for _ in range(7)]
        self.assertEqual(errores[0], 'email_password_mismatch')
        self.assertEqual(errores[-1], 'too_many_login_attempts')
        # Bloqueado también con la contraseña buena hasta que pase el tiempo
        bien = self._post('/auth/login', {'email': self.email, 'password': self.clave})
        self.assertEqual(bien.json()['errors'][0]['code'], 'too_many_login_attempts')

    def test_csrf_obligatorio(self):
        import json
        from django.test import Client
        cliente = Client(enforce_csrf_checks=True)
        respuesta = cliente.post(f'{self.base}/auth/signup', json.dumps({'email': self.email, 'password': self.clave}),
                                 content_type='application/json')
        self.assertEqual(respuesta.status_code, 403)
        # Con la cookie y la cabecera CSRF sí se puede
        cliente.get(f'{self.base}/auth/session')
        token = cliente.cookies['csrftoken'].value
        respuesta = cliente.post(f'{self.base}/auth/signup', json.dumps({'email': self.email, 'password': self.clave}),
                                 content_type='application/json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(respuesta.status_code, 401)  # registrada, pendiente de confirmar


class DobleFactorPersonalTests(TestCase):
    """/admin/ pide contraseña y doble factor, con límite de intentos (#68)."""

    clave = 'Clave-del-personal-2026'

    def setUp(self):
        from django.core.cache import cache
        cache.clear()  # límites de intentos y códigos ya usados
        self.usuario = get_user_model().objects.create_superuser('jefa', 'jefa@example.org', self.clave)

    def _codigo(self, secreto, desfase=0):
        from allauth.mfa.totp.internal.auth import format_hotp_value, hotp_value
        return format_hotp_value(hotp_value(secreto, int(time.time()) // 30 + desfase))

    def _contrasena(self, clave=None, cliente=None, usuario='jefa', url='/admin/login/'):
        return (cliente or self.client).post(url, {'username': usuario, 'password': clave or self.clave})

    def _activar(self):
        """Primer acceso completo. Devuelve el secreto de la app y los códigos de respaldo."""
        self._contrasena()
        secreto = self.client.get('/admin/2fa/activar/').context['secreto']
        respuesta = self.client.post('/admin/2fa/activar/', {'code': self._codigo(secreto)})
        self.assertRedirects(respuesta, '/admin/2fa/codigos/', fetch_redirect_response=False)
        return secreto, self.client.get('/admin/2fa/codigos/').context['codigos']

    def test_la_contrasena_sola_no_abre_sesion(self):
        respuesta = self._contrasena()
        self.assertRedirects(respuesta, '/admin/2fa/', fetch_redirect_response=False)
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(self.client.get('/admin/').status_code, 302)
        self.assertRedirects(self.client.get('/admin/2fa/'), '/admin/2fa/activar/')

    def test_primer_acceso_activa_la_app_y_da_codigos(self):
        _, codigos = self._activar()
        self.assertEqual(len(codigos), 10)
        self.assertEqual(self.client.get('/admin/').status_code, 200)
        # Los códigos se ven una sola vez
        segunda = self.client.get('/admin/2fa/codigos/')
        self.assertIsNone(segunda.context['codigos'])
        self.assertNotContains(segunda, codigos[0])

    def test_activar_con_codigo_malo(self):
        self._contrasena()
        secreto = self.client.get('/admin/2fa/activar/').context['secreto']
        respuesta = self.client.post('/admin/2fa/activar/', {'code': 'nada'})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context['secreto'], secreto)  # el QR escaneado sigue valiendo
        self.assertEqual(self.client.get('/admin/').status_code, 302)

    def test_accesos_siguientes_piden_codigo(self):
        secreto, _ = self._activar()
        otro = self.client_class()
        self._contrasena(cliente=otro, url='/admin/login/?next=/admin/lugares/lugar/')
        # Ya activado: no se puede volver a dar de alta otra app solo con la contraseña
        self.assertRedirects(otro.get('/admin/2fa/activar/'), '/admin/2fa/')
        self.assertContains(otro.post('/admin/2fa/', {'code': '000'}), 'errornote')
        self.assertEqual(otro.get('/admin/').status_code, 302)
        respuesta = otro.post('/admin/2fa/', {'code': self._codigo(secreto)})
        self.assertRedirects(respuesta, '/admin/lugares/lugar/')

    def test_next_a_otra_web_se_ignora(self):
        secreto, _ = self._activar()
        otro = self.client_class()
        self._contrasena(cliente=otro, url='/admin/login/?next=https://malo.example/')
        self.assertRedirects(otro.post('/admin/2fa/', {'code': self._codigo(secreto)}), '/admin/')

    def test_codigo_de_respaldo_sirve_una_vez(self):
        _, codigos = self._activar()
        for esperado in (302, 200):  # entra; la segunda vez, error en la misma página
            otro = self.client_class()
            self._contrasena(cliente=otro)
            self.assertEqual(otro.post('/admin/2fa/', {'code': codigos[0]}).status_code, esperado)

    def test_codigos_nuevos_invalidan_los_anteriores(self):
        _, codigos = self._activar()
        self.assertEqual(self.client.post('/admin/2fa/codigos/', {'code': 'nada'}).status_code, 200)
        respuesta = self.client.post('/admin/2fa/codigos/', {'code': codigos[0]}, follow=True)
        nuevos = respuesta.context['codigos']
        self.assertEqual(len(nuevos), 10)
        self.assertFalse(set(nuevos) & set(codigos))

    def test_limite_de_contrasenas_fallidas(self):
        for _ in range(5):
            self.assertEqual(self._contrasena('mal').status_code, 200)
        # También con la buena, hasta que pase el tiempo
        respuesta = self._contrasena()
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('too_many_login_attempts',
                      [e.code for e in respuesta.context['form'].non_field_errors().as_data()])

    def test_limite_de_codigos_fallidos(self):
        secreto, _ = self._activar()
        otro = self.client_class()
        self._contrasena(cliente=otro)
        for _ in range(5):
            otro.post('/admin/2fa/', {'code': '000'})
        self.assertEqual(otro.post('/admin/2fa/', {'code': self._codigo(secreto)}).status_code, 200)
        self.assertEqual(otro.get('/admin/').status_code, 302)

    def test_la_espera_del_codigo_caduca(self):
        secreto, _ = self._activar()
        otro = self.client_class()
        self._contrasena(cliente=otro)
        with mock.patch('lugares.acceso_personal.time.time', return_value=time.time() + 11 * 60):
            respuesta = otro.post('/admin/2fa/', {'code': self._codigo(secreto)})
        self.assertRedirects(respuesta, '/admin/login/')

    def test_un_gestor_no_entra(self):
        get_user_model().objects.create_user('gestora', 'gestora@example.org', self.clave)
        self.assertEqual(self._contrasena(usuario='gestora').status_code, 200)
        self.assertRedirects(self.client.get('/admin/2fa/'), '/admin/login/')

    def test_paginas_2fa_sin_haber_entrado(self):
        for ruta in ('', 'activar/', 'codigos/'):
            with self.subTest(ruta=ruta):
                self.assertRedirects(self.client.get(f'/admin/2fa/{ruta}'), '/admin/login/')

    def test_sesion_de_personal_sin_2fa_es_anonima(self):
        # P. ej. una sesión abierta por otro camino o de antes de este cambio
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get('/admin/').status_code, 302)
        self.assertEqual(self.client.get('/api/lugares/panel-estado/').status_code, 403)
        entrar_como_personal(self.client, self.usuario)
        self.assertEqual(self.client.get('/api/lugares/panel-estado/').status_code, 200)

    def test_entrar_por_la_api_de_cuentas_no_da_permisos(self):
        import json
        from allauth.account.models import EmailAddress
        EmailAddress.objects.create(user=self.usuario, email=self.usuario.email, verified=True, primary=True)
        datos = json.dumps({'email': self.usuario.email, 'password': self.clave})
        self.client.post('/api/auth/browser/v1/auth/login', datos, content_type='application/json')
        self.assertEqual(self.client.get('/admin/').status_code, 302)
        self.assertEqual(self.client.get('/api/lugares/panel-estado/').status_code, 403)
        # Con la app activada, la API pide además el código
        self._activar()
        respuesta = self.client_class().post('/api/auth/browser/v1/auth/login', datos, content_type='application/json')
        self.assertEqual(respuesta.status_code, 401)
        self.assertIn('mfa_authenticate', [f['id'] for f in respuesta.json()['data']['flows'] if f.get('is_pending')])

    def test_restablecer_2fa(self):
        from io import StringIO
        from allauth.mfa.models import Authenticator
        from django.core.management import CommandError, call_command
        self._activar()
        call_command('restablecer_2fa', 'jefa', stdout=StringIO())
        self.assertFalse(Authenticator.objects.exists())
        otro = self.client_class()
        self._contrasena(cliente=otro)
        self.assertRedirects(otro.get('/admin/2fa/'), '/admin/2fa/activar/')
        with self.assertRaises(CommandError):
            call_command('restablecer_2fa', 'nadie', stdout=StringIO())

    def test_el_admin_no_ensena_los_secretos(self):
        from allauth.mfa.models import Authenticator
        secreto, _ = self._activar()
        totp = Authenticator.objects.get(type='totp')
        respuesta = self.client.get(f'/admin/mfa/authenticator/{totp.pk}/change/')
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, secreto)

    @override_settings(ALLAUTH_TRUSTED_PROXY_COUNT=1)
    def test_el_limite_por_ip_usa_la_del_visitante(self):
        def entrar(ip, usuario, clave='mal'):
            return self.client_class().post('/admin/login/', {'username': usuario, 'password': clave},
                                            HTTP_X_FORWARDED_FOR=ip)
        for n in range(11):
            entrar('203.0.113.1', f'nadie{n}')
        self.assertEqual(entrar('203.0.113.1', 'jefa', self.clave).status_code, 200)  # IP frenada
        self.assertEqual(entrar('203.0.113.2', 'jefa', self.clave).status_code, 302)


class AvisoAltasTests(APITestCase):
    """Cada alta nueva se ve en el admin y se avisa por correo (#34)."""

    datos_alta = {'name': 'Ana', 'email': 'ana@example.org', 'subject': 'Alta', 'message': '-'}

    def test_portada_del_admin_muestra_pendientes(self):
        from .models import Contacto
        Contacto.objects.create(**self.datos_alta)
        admin = get_user_model().objects.create_superuser('jefe', 'jefe@example.org', 'x')
        entrar_como_personal(self.client, admin)
        respuesta = self.client.get('/admin/')
        self.assertContains(respuesta, '1 solicitud sin lugar creado')
        self.assertContains(respuesta, '/admin/lugares/contactopendiente/?lugar_creado=no')

    def test_correo_a_los_destinatarios(self):
        from django.core import mail
        from django.test import override_settings
        datos = {**self.datos_alta, 'entidad': 'Club\nCon salto'}
        with override_settings(ENTITY_REQUEST_NOTIFICATION_EMAILS=['aviso@example.org'],
                               EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'):
            self.client.post('/api/contactos/', datos, format='json')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['aviso@example.org'])
        self.assertEqual(mail.outbox[0].subject, 'Nueva solicitud de entidad: Club Con salto')

    def test_fallo_del_correo_se_registra_y_el_alta_se_guarda(self):
        from django.test import override_settings
        from .models import Contacto
        with override_settings(ENTITY_REQUEST_NOTIFICATION_EMAILS=['aviso@example.org']), \
                mock.patch('lugares.signals.send_mail', side_effect=OSError('smtp caído')), \
                self.assertLogs('lugares.signals', level='ERROR'):
            respuesta = self.client.post('/api/contactos/', self.datos_alta, format='json')
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Contacto.objects.count(), 1)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', FRONTEND_URL='https://web.example.org')
class AvisoLugarPublicadoTests(APITestCase):
    """El gestor recibe un correo, una sola vez, cuando su lugar sale en la web."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_superuser('jefa', 'jefa@example.org', 'x')
        cls.gestora = User.objects.create_user('gestora', 'gestora@example.org', 'x')
        cls.lugar = crear_lugar_publicable('Club Nuevo', estado_aprobacion='pending', gestor=cls.gestora)

    def _guardar(self, lugar=None, update_fields=None, **cambios):
        lugar = lugar or self.lugar
        for campo, valor in cambios.items():
            setattr(lugar, campo, valor)
        with self.captureOnCommitCallbacks(execute=True):
            lugar.save(update_fields=update_fields)

    def _avisado(self):
        return Lugar.objects.get(pk=self.lugar.pk).aviso_publicacion_enviado

    def test_aprobar_envia_el_aviso_al_gestor(self):
        self.client.force_authenticate(self.admin)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(f'/api/lugares/{self.lugar.pk}/aprobar/')
        self.assertEqual(len(mail.outbox), 1)
        correo = mail.outbox[0]
        self.assertEqual(correo.to, ['gestora@example.org'])
        self.assertEqual(correo.subject, '«Club Nuevo» ya sale en Deporteca')
        self.assertIn(f'https://web.example.org/lugar/{self.lugar.pk}\n', correo.body)
        self.assertIn('https://web.example.org/cuenta\n', correo.body)
        self.assertIsNotNone(self._avisado())

    def test_desde_las_secciones_por_tipo_del_admin(self):
        """LugarOtro y las demás son modelos proxy: la señal llega con su clase."""
        entrar_como_personal(self.client, self.admin)
        datos = {'nombre': 'Club Nuevo', 'tipo': 'otro', 'cif': self.lugar.cif, 'estado_aprobacion': 'approved',
                 'suscripcion_activa': 'on', 'gestor': self.gestora.pk}
        for inline in ('ofertas_deportivas', 'eventos'):
            datos.update({f'{inline}-TOTAL_FORMS': 0, f'{inline}-INITIAL_FORMS': 0})
        with self.captureOnCommitCallbacks(execute=True):
            respuesta = self.client.post(f'/admin/lugares/lugarotro/{self.lugar.pk}/change/', datos)
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)

    def test_no_se_envia_hasta_que_termina_la_transaccion(self):
        with self.captureOnCommitCallbacks() as pendientes:
            self.lugar.estado_aprobacion = 'approved'
            self.lugar.save()
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(len(pendientes), 1)

    def test_dos_guardados_seguidos_un_solo_correo(self):
        antigua = Lugar.objects.get(pk=self.lugar.pk)
        # En la misma transacción…
        with self.captureOnCommitCallbacks(execute=True):
            self.lugar.estado_aprobacion = 'approved'
            self.lugar.save()
            self.lugar.save()
        self.assertEqual(len(mail.outbox), 1)
        fecha = self._avisado()
        # …después, y con un objeto leído antes del aviso, que no puede borrar la anotación.
        self._guardar()
        self._guardar(antigua, estado_aprobacion='approved')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self._avisado(), fecha)

    def test_ocultarlo_y_volver_a_aprobarlo_no_repite(self):
        for estado in ('approved', 'inactive', 'approved'):
            self._guardar(update_fields=['estado_aprobacion'], estado_aprobacion=estado)
        self.assertEqual(len(mail.outbox), 1)

    def test_aprobado_pero_oculto_espera_a_ser_visible(self):
        self._guardar(estado_aprobacion='approved', suscripcion_activa=False)
        self.assertEqual(len(mail.outbox), 0)
        self.assertIsNone(self._avisado())
        self._guardar(suscripcion_activa=True)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=True)
    def test_sin_cuota_si_el_interruptor_los_muestra(self):
        self._guardar(estado_aprobacion='approved', suscripcion_activa=False)
        self.assertEqual(len(mail.outbox), 1)

    def test_sin_gestor_o_sin_correo_espera_a_tenerlo(self):
        sin_correo = get_user_model().objects.create_user('sincorreo')
        for gestor in (None, sin_correo):
            with self.subTest(gestor=gestor):
                self._guardar(estado_aprobacion='approved', gestor=gestor)
                self.assertEqual(len(mail.outbox), 0)
                self.assertIsNone(self._avisado())
        self._guardar(gestor=self.gestora)
        self.assertEqual(len(mail.outbox), 1)

    def test_si_falla_el_correo_se_guarda_y_se_reintenta(self):
        with mock.patch('lugares.signals.send_mail', side_effect=OSError('smtp caído')), \
                self.assertLogs('lugares.signals', level='ERROR'):
            self._guardar(estado_aprobacion='approved')
        self.assertEqual(Lugar.objects.get(pk=self.lugar.pk).estado_aprobacion, 'approved')
        self.assertIsNone(self._avisado())
        self._guardar()
        self.assertEqual(len(mail.outbox), 1)

    def test_asunto_sin_saltos_de_linea(self):
        self._guardar(nombre='Club\r\nBcc: otra@example.org', estado_aprobacion='approved')
        self.assertEqual(mail.outbox[0].subject, '«Club Bcc: otra@example.org» ya sale en Deporteca')

    def test_campo_interno_y_de_solo_lectura(self):
        self.client.force_authenticate(self.gestora)
        respuesta = self.client.patch(
            f'/api/mi-lugar/{self.lugar.pk}/', {'aviso_publicacion_enviado': '2026-01-01T00:00:00Z'}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn('aviso_publicacion_enviado', respuesta.json())
        self.assertIsNone(self._avisado())
        self.client.force_authenticate(None)
        entrar_como_personal(self.client, self.admin)
        pagina = self.client.get(f'/admin/lugares/lugar/{self.lugar.pk}/change/')
        self.assertContains(pagina, 'Aviso de publicación enviado')
        self.assertNotContains(pagina, 'name="aviso_publicacion_enviado')

    def test_la_migracion_da_por_avisados_solo_los_visibles(self):
        migracion = import_module('lugares.migrations.0032_lugar_aviso_publicacion_enviado')
        ayer = timezone.localdate() - datetime.timedelta(days=1)
        crear_lugar_publicable('Visible')
        crear_lugar_publicable('Vencido', suscripcion_hasta=ayer)
        crear_lugar_publicable('Sin cuota', suscripcion_activa=False)
        crear_lugar_publicable('Sin CIF', cif='')
        for mostrar in (False, True):
            with self.subTest(mostrar=mostrar), override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=mostrar):
                Lugar.objects.update(aviso_publicacion_enviado=None)
                migracion.dar_por_avisados_los_visibles(apps, None)
                self.assertEqual(
                    set(Lugar.objects.filter(aviso_publicacion_enviado__isnull=False)),
                    set(Lugar.objects.publicables()))


class ConfiguracionDelCorreoTests(SimpleTestCase):
    """El correo se configura con variables de entorno (#51). Carga settings.py en otro proceso."""

    vacias = dict.fromkeys(['DJANGO_EMAIL_BACKEND', 'DEFAULT_FROM_EMAIL', 'EMAIL_HOST', 'EMAIL_PORT', 'EMAIL_TIMEOUT',
                            'EMAIL_HOST_USER', 'EMAIL_HOST_PASSWORD', 'EMAIL_USE_TLS', 'EMAIL_USE_SSL'], '')

    def _cargar(self, **variables):
        programa = ('import json, settings as s; print(json.dumps([s.EMAIL_BACKEND.split(".")[-2], s.EMAIL_HOST, '
                    's.EMAIL_PORT, s.EMAIL_USE_TLS, s.EMAIL_USE_SSL, s.EMAIL_TIMEOUT, s.DEFAULT_FROM_EMAIL]))')
        return self._ejecutar(programa, **variables)

    def _ejecutar(self, programa, **variables):
        # Las variables vacías ganan al .env de quien ejecuta los tests.
        entorno = {**os.environ, 'DJANGO_SECRET_KEY': 'x', **self.vacias, **variables}
        return subprocess.run([sys.executable, '-c', programa], env=entorno, capture_output=True, text=True,
                              cwd=Path(__file__).resolve().parent.parent)

    def test_sin_servidor_sale_por_la_consola(self):
        self.assertEqual(json.loads(self._cargar().stdout),
                         ['console', '', 25, False, False, 10, 'no-reply@deporteca.local'])

    def test_con_servidor_sale_por_smtp(self):
        resultado = self._cargar(EMAIL_HOST='smtp.example.org', EMAIL_PORT='587', EMAIL_USE_TLS='true',
                                 EMAIL_TIMEOUT='5', DEFAULT_FROM_EMAIL='avisos@example.org')
        self.assertEqual(json.loads(resultado.stdout),
                         ['smtp', 'smtp.example.org', 587, True, False, 5, 'avisos@example.org'])

    def test_el_backend_explicito_manda(self):
        resultado = self._cargar(EMAIL_HOST='localhost',
                                 DJANGO_EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend')
        self.assertEqual(json.loads(resultado.stdout)[0], 'console')

    def test_tls_y_ssl_a_la_vez_no_arranca(self):
        resultado = self._cargar(EMAIL_HOST='smtp.example.org', EMAIL_USE_TLS='true', EMAIL_USE_SSL='true')
        self.assertNotEqual(resultado.returncode, 0)
        self.assertIn('no pueden ir a la vez', resultado.stderr)

    def test_las_demas_opcionales_vacias_valen_como_sin_poner(self):
        """compose.demo.yaml pasa vacías las variables que no están en .env.demo."""
        programa = ('import json, settings as s; print(json.dumps([s.DEPORTECA_MOSTRAR_NO_VERIFICADOS, '
                    's.DEPORTECA_GEOCODER_URL, s.DEPORTECA_GEOCODER_USER_AGENT, s.DEPORTECA_GEOCODER_API_KEY, '
                    's.ENTITY_REQUEST_NOTIFICATION_EMAILS]))')
        vacias = dict.fromkeys(['DEPORTECA_MOSTRAR_NO_VERIFICADOS', 'DEPORTECA_GEOCODER_URL',
                                'DEPORTECA_GEOCODER_USER_AGENT', 'DEPORTECA_GEOCODER_API_KEY',
                                'ENTITY_REQUEST_NOTIFICATION_EMAILS'], '')
        resultado = self._ejecutar(programa, **vacias)
        self.assertEqual(json.loads(resultado.stdout),
                         [False, 'https://nominatim.openstreetmap.org', 'deporteca-app', '', []])


@override_settings(ENTITY_REQUEST_NOTIFICATION_EMAILS=['aviso@example.org'],
                   EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class MensajesDeContactoTests(APITestCase):
    """La página de contacto usa /api/contactos/ con tipo=consulta: no es una solicitud de alta (#25)."""

    consulta = {'tipo': 'consulta', 'name': 'Luis', 'email': 'luis@example.org',
                'subject': 'Duda\nhorarios', 'message': '¿Abrís en agosto?'}
    alta = {'name': 'Ana', 'email': 'ana@example.org', 'entidad': 'Club Ana', 'subject': 'Alta', 'message': '-'}

    def setUp(self):
        self.admin = get_user_model().objects.create_superuser('jefe', 'jefe@example.org', 'x')

    def test_consulta_se_guarda_con_su_tipo_y_su_correo(self):
        respuesta = self.client.post('/api/contactos/', self.consulta, format='json')
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Contacto.objects.get().tipo, 'consulta')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, 'Nuevo mensaje de contacto: Duda horarios')
        self.assertIn('¿Abrís en agosto?', mail.outbox[0].body)

    def test_sin_sesion_no_hace_falta_csrf(self):
        cliente = APIClient(enforce_csrf_checks=True)
        respuesta = cliente.post('/api/contactos/', self.consulta, format='json')
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED)

    def test_con_sesion_hace_falta_el_token_csrf(self):
        gestor = get_user_model().objects.create_user('gestora', 'gestora@example.org', 'x')
        cliente = APIClient(enforce_csrf_checks=True)
        cliente.force_login(gestor)
        respuesta = cliente.post('/api/contactos/', self.consulta, format='json')
        self.assertEqual(respuesta.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Contacto.objects.exists())
        # Lo que hace la web: cookie csrftoken + cabecera X-CSRFToken
        cliente.get('/api/auth/browser/v1/auth/session')
        respuesta = cliente.post('/api/contactos/', self.consulta, format='json',
                                 HTTP_X_CSRFTOKEN=cliente.cookies['csrftoken'].value)
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED)

    def test_sin_tipo_es_alta(self):
        self.client.post('/api/contactos/', self.alta, format='json')
        self.assertEqual(Contacto.objects.get().tipo, 'alta')
        self.assertEqual(mail.outbox[0].subject, 'Nueva solicitud de entidad: Club Ana')

    def test_tipo_desconocido_da_400(self):
        respuesta = self.client.post('/api/contactos/', {**self.consulta, 'tipo': 'otro'}, format='json')
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_pendientes_solo_muestra_altas(self):
        Contacto.objects.create(**self.alta)
        Contacto.objects.create(**{**self.consulta, 'name': 'Luis Consulta'})
        entrar_como_personal(self.client, self.admin)
        respuesta = self.client.get('/admin/lugares/contactopendiente/')
        self.assertContains(respuesta, 'Club Ana')
        self.assertNotContains(respuesta, 'Luis Consulta')
        portada = self.client.get('/admin/')
        self.assertContains(portada, '1 solicitud sin lugar creado')
        self.assertContains(portada, '1 mensaje en los últimos 7 días')

    def test_crear_lugar_omite_consultas(self):
        alta = Contacto.objects.create(**self.alta)
        consulta = Contacto.objects.create(**self.consulta)
        entrar_como_personal(self.client, self.admin)
        self.client.post('/admin/lugares/contacto/', {
            'action': 'crear_lugar_pendiente',
            '_selected_action': [alta.id, consulta.id],
        })
        self.assertEqual(list(Lugar.objects.values_list('nombre', flat=True)), ['Club Ana'])
        consulta.refresh_from_db()
        self.assertIsNone(consulta.lugar_vinculado)
        self.assertEqual(consulta.estado_solicitud, 'pending')


class ApiPublicaSinDatosInternosTests(APITestCase):
    """El público no recibe CIF, estado de aprobación, cuota ni documentación; el personal sí."""

    @classmethod
    def setUpTestData(cls):
        from .serializers import CAMPOS_INTERNOS_LUGAR
        cls.internos = CAMPOS_INTERNOS_LUGAR
        cls.lugar = crear_lugar_publicable('Club Público')
        cls.staff = get_user_model().objects.create_user('personal2', password='x', is_staff=True)

    def _respuestas(self):
        return {
            'lista': self.client.get('/api/lugares/').json()[0],
            'detalle': self.client.get(f'/api/lugares/{self.lugar.id}/').json(),
            'busqueda': self.client.get('/api/lugares/busqueda-avanzada/').json()['results'][0],
        }

    def test_publico_sin_campos_internos(self):
        for nombre, datos in self._respuestas().items():
            with self.subTest(respuesta=nombre):
                self.assertEqual(datos['nombre'], 'Club Público')
                self.assertFalse(self.internos & datos.keys(), f'{nombre} expone {self.internos & datos.keys()}')

    def test_personal_ve_todo(self):
        self.client.force_authenticate(self.staff)
        for nombre, datos in self._respuestas().items():
            with self.subTest(respuesta=nombre):
                self.assertTrue(self.internos <= datos.keys())


class ContenidoAntesDePublicarTests(APITestCase):
    """Un lugar en revisión puede preparar ofertas y eventos; el público no los ve hasta que es publicable (#72)."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.staff = User.objects.create_user('personal', password='x', is_staff=True)
        cls.deporte = Deporte.objects.create(nombre='Fútbol')
        cls.publicable = crear_lugar_publicable('Club activo')
        cls.en_revision = crear_lugar_publicable('Club en revisión', estado_aprobacion='pending')
        cls.evento_visible = Evento.objects.create(lugar=cls.publicable, titulo='Jornada abierta')
        # Antes de #72 esto lanzaba ValidationError.
        cls.oferta_preparada = OfertaDeportiva.objects.create(lugar=cls.en_revision, deporte=cls.deporte)
        cls.evento_preparado = Evento.objects.create(lugar=cls.en_revision, titulo='Torneo de bienvenida')

    def _ids_eventos(self):
        respuesta = self.client.get('/api/eventos/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        datos = respuesta.json()
        filas = datos['results'] if isinstance(datos, dict) else datos
        return {fila['id'] for fila in filas}

    def test_publico_solo_ve_eventos_de_lugares_publicables(self):
        self.assertEqual(self._ids_eventos(), {self.evento_visible.id})

    def test_detalle_de_evento_oculto_da_404(self):
        respuesta = self.client.get(f'/api/eventos/{self.evento_preparado.id}/')
        self.assertEqual(respuesta.status_code, status.HTTP_404_NOT_FOUND)

    def test_personal_ve_todos_los_eventos(self):
        self.client.force_authenticate(self.staff)
        self.assertEqual(self._ids_eventos(), {self.evento_visible.id, self.evento_preparado.id})

    def test_al_aprobar_sale_con_lo_preparado(self):
        self.en_revision.estado_aprobacion = 'approved'
        self.en_revision.save()

        self.assertIn(self.evento_preparado.id, self._ids_eventos())
        respuesta = self.client.get(f'/api/lugares/{self.en_revision.id}/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        datos = respuesta.json()
        self.assertEqual([o['id'] for o in datos['ofertas_deportivas']], [self.oferta_preparada.id])
        self.assertEqual([e['id'] for e in datos['eventos']], [self.evento_preparado.id])



class ProvinciasTests(TestCase):
    """El archivo de provincias está completo: el alta de un lugar obliga a elegir una."""

    def test_estan_las_50_provincias_ceuta_y_melilla(self):
        from django.core.management import call_command
        call_command('loaddata', 'provincias_y_ccaa.json', verbosity=0)
        self.assertEqual(Provincia.objects.count(), 52)
        self.assertEqual(ComunidadAutonoma.objects.count(), 19)
        self.assertFalse(ComunidadAutonoma.objects.filter(provincias__isnull=True).exists())


class EventosTerminadosTests(APITestCase):
    """El público no ve los eventos que ya han terminado, ni cuentan en los filtros."""

    @classmethod
    def setUpTestData(cls):
        cls.tipo = TipoEvento.objects.create(nombre='Torneo')
        cls.staff = get_user_model().objects.create_user('personal', password='x', is_staff=True)
        cls.con_vigentes = crear_lugar_publicable('Club con eventos')
        cls.solo_pasados = crear_lugar_publicable('Club de antes')
        ahora = timezone.now()
        hoy = timezone.localtime(ahora).replace(hour=0, minute=0, second=0, microsecond=0)
        dia = datetime.timedelta(days=1)
        for titulo, inicio, fin in (
            ('Sin fechas', None, None),
            ('Futuro', ahora + dia, None),
            ('Hoy, sin fin', hoy, None),
            ('En marcha', ahora - 3 * dia, ahora + dia),
        ):
            cls._crear(cls.con_vigentes, titulo, inicio, fin)
        for lugar in (cls.con_vigentes, cls.solo_pasados):
            cls._crear(lugar, 'Ayer, sin fin', hoy - datetime.timedelta(minutes=1), None)
            cls._crear(lugar, 'Terminado', ahora - dia, ahora - datetime.timedelta(minutes=1))
        cls.vigentes = {'Sin fechas', 'Futuro', 'Hoy, sin fin', 'En marcha'}

    @classmethod
    def _crear(cls, lugar, titulo, inicio, fin):
        Evento.objects.create(lugar=lugar, titulo=titulo, fecha_inicio=inicio, fecha_fin=fin, tipo_evento=cls.tipo)

    def _buscar(self, **filtros):
        datos = self.client.get('/api/lugares/busqueda-avanzada/', filtros).json()
        return [lugar['nombre'] for lugar in datos['results']]

    def test_la_ficha_solo_ensena_los_vigentes(self):
        datos = self.client.get(f'/api/lugares/{self.con_vigentes.id}/').json()
        self.assertEqual({e['titulo'] for e in datos['eventos']}, self.vigentes)
        self.assertEqual(self.client.get(f'/api/lugares/{self.solo_pasados.id}/').json()['eventos'], [])

    def test_el_listado_de_eventos_esconde_los_terminados_menos_al_personal(self):
        self.assertEqual({e['titulo'] for e in self.client.get('/api/eventos/').json()}, self.vigentes)
        self.client.force_authenticate(self.staff)
        self.assertEqual(len(self.client.get('/api/eventos/').json()), Evento.objects.count())

    def test_los_filtros_de_la_busqueda_no_cuentan_los_terminados(self):
        self.assertEqual(self._buscar(con_eventos='true'), ['Club con eventos'])
        self.assertEqual(self._buscar(tipo_evento_id=self.tipo.id), ['Club con eventos'])
        self.assertEqual(self._buscar(sin_eventos='true'), ['Club de antes'])

    def test_el_filtro_del_listado_de_lugares_tampoco(self):
        datos = self.client.get('/api/lugares/', {'tipo_evento_id': self.tipo.id}).json()
        filas = datos['results'] if isinstance(datos, dict) else datos
        self.assertEqual([lugar['nombre'] for lugar in filas], ['Club con eventos'])


class MiLugarTests(APITestCase):
    """«Mi espacio»: el gestor solo ve y edita sus lugares y solo los campos seguros (#72)."""

    @classmethod
    def setUpTestData(cls):
        from .models import CategoriaEdad, Servicio, Sexo, TipoCompeticion, TipoServicioOferta
        User = get_user_model()
        cls.catalogos = {
            'categoria_edad': CategoriaEdad.objects.create(nombre='Adultos').id,
            'tipo_competicion': TipoCompeticion.objects.create(nombre='Federada').id,
            'tipo_servicio': TipoServicioOferta.objects.create(nombre='Entrenamiento').id,
        }
        cls.gestora = User.objects.create_user('gestora', 'gestora@example.org', 'x')
        cls.otra = User.objects.create_user('otra', 'otra@example.org', 'x')
        cls.lugar = Lugar.objects.create(nombre='Club de la gestora', cif='B11111111', gestor=cls.gestora)
        cls.ajeno = Lugar.objects.create(nombre='Club ajeno', cif='B22222222', gestor=cls.otra)
        cls.sin_gestor = Lugar.objects.create(nombre='Club sin gestor')
        cls.deporte = Deporte.objects.create(nombre='Pádel')
        cls.sexo = Sexo.objects.create(opcion='Mixto')
        cls.servicio = Servicio.objects.create(nombre='Vestuarios')
        cls.oferta_ajena = OfertaDeportiva.objects.create(lugar=cls.ajeno, deporte=cls.deporte)

    def test_anonimo_recibe_403(self):
        for metodo, url in [
            ('get', '/api/mi-lugar/'),
            ('get', f'/api/mi-lugar/{self.lugar.id}/'),
            ('patch', f'/api/mi-lugar/{self.lugar.id}/'),
            ('get', f'/api/mi-lugar/{self.lugar.id}/ofertas/'),
            ('post', f'/api/mi-lugar/{self.lugar.id}/ofertas/'),
        ]:
            with self.subTest(metodo=metodo, url=url):
                self.assertEqual(getattr(self.client, metodo)(url, {}, format='json').status_code, 403)

    def test_lista_solo_mis_lugares(self):
        self.client.force_authenticate(self.gestora)
        datos = self.client.get('/api/mi-lugar/').json()
        self.assertEqual([lugar['id'] for lugar in datos], [self.lugar.id])
        self.assertNotIn('gestor', datos[0])
        self.assertNotIn('logo_url', datos[0])
        self.assertEqual(datos[0]['estado_aprobacion'], 'pending')

    def test_datos_para_completar_la_ficha(self):
        """La web marca los pasos del logo y de la oferta con `tiene_logo` y `ofertas_activas`."""
        self.client.force_authenticate(self.gestora)

        def datos():
            lista = self.client.get('/api/mi-lugar/').json()[0]
            detalle = self.client.get(f'/api/mi-lugar/{self.lugar.id}/').json()
            for campo in ('tiene_logo', 'ofertas_activas'):
                self.assertEqual(lista[campo], detalle[campo])
            return detalle['tiene_logo'], detalle['ofertas_activas']

        self.assertEqual(datos(), (False, 0))  # la oferta del lugar ajeno no cuenta
        oferta = OfertaDeportiva.objects.create(lugar=self.lugar, deporte=self.deporte, activa=False)
        self.assertEqual(datos(), (False, 0))  # en pausa no cuenta
        oferta.activa = True
        oferta.save()
        Lugar.objects.filter(pk=self.lugar.pk).update(logo_url='https://x.example/l.png')
        self.assertEqual(datos(), (True, 1))
        Lugar.objects.filter(pk=self.lugar.pk).update(logo_url=None, logo='images/logos/l.png')
        self.assertEqual(datos(), (True, 1))

        respuesta = self.client.patch(
            f'/api/mi-lugar/{self.lugar.id}/', {'tiene_logo': False, 'ofertas_activas': 9}, format='json')
        self.assertEqual((respuesta.json()['tiene_logo'], respuesta.json()['ofertas_activas']), (True, 1))

    def test_lugar_de_otro_da_404(self):
        self.client.force_authenticate(self.gestora)
        for metodo in ('get', 'patch'):
            for lugar in (self.ajeno, self.sin_gestor):
                with self.subTest(metodo=metodo, lugar=lugar.nombre):
                    respuesta = getattr(self.client, metodo)(f'/api/mi-lugar/{lugar.id}/', {'telefono': '1'}, format='json')
                    self.assertEqual(respuesta.status_code, 404)
        self.ajeno.refresh_from_db()
        self.assertIsNone(self.ajeno.telefono)

    def test_personal_sin_lugares_no_ve_los_de_otros(self):
        staff = get_user_model().objects.create_user('personal', password='x', is_staff=True)
        self.client.force_authenticate(staff)
        self.assertEqual(self.client.get('/api/mi-lugar/').json(), [])
        self.assertEqual(self.client.get(f'/api/mi-lugar/{self.lugar.id}/').status_code, 404)

    def test_gestor_edita_campos_permitidos(self):
        self.client.force_authenticate(self.gestora)
        respuesta = self.client.patch(f'/api/mi-lugar/{self.lugar.id}/', {
            'descripcion': 'Club de barrio', 'telefono': '600000000', 'web': 'https://club.example.org',
            'instagram_link': 'https://instagram.com/club', 'servicios': [self.servicio.id], 'accesible': True,
        }, format='json')
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.lugar.refresh_from_db()
        self.assertEqual(self.lugar.descripcion, 'Club de barrio')
        self.assertEqual(self.lugar.telefono, '600000000')
        self.assertTrue(self.lugar.accesible)
        self.assertEqual(list(self.lugar.servicios.all()), [self.servicio])

    def test_campos_bloqueados_se_ignoran(self):
        self.client.force_authenticate(self.gestora)
        respuesta = self.client.patch(f'/api/mi-lugar/{self.lugar.id}/', {
            'estado_aprobacion': 'approved', 'suscripcion_activa': True, 'requiere_documentacion': False,
            'cif': 'X0000000', 'nombre': 'Otro nombre', 'gestor': self.otra.id, 'logo_url': 'https://x.example/l.png',
        }, format='json')
        self.assertEqual(respuesta.status_code, 200)
        self.lugar.refresh_from_db()
        self.assertEqual(self.lugar.estado_aprobacion, 'pending')
        self.assertFalse(self.lugar.suscripcion_activa)
        self.assertEqual(self.lugar.cif, 'B11111111')
        self.assertEqual(self.lugar.nombre, 'Club de la gestora')
        self.assertEqual(self.lugar.gestor, self.gestora)
        self.assertIsNone(self.lugar.logo_url)

    def test_otro_usuario_no_puede_borrar_ni_crear(self):
        self.client.force_authenticate(self.gestora)
        self.assertEqual(self.client.delete(f'/api/mi-lugar/{self.lugar.id}/').status_code, 405)
        self.assertEqual(self.client.post('/api/mi-lugar/', {'nombre': 'Nuevo'}, format='json').status_code, 405)

    def test_logo_imagen_y_no_imagen(self):
        import io
        import shutil
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media)
        self.client.force_authenticate(self.gestora)
        url = f'/api/mi-lugar/{self.lugar.id}/'
        with self.settings(MEDIA_ROOT=media):
            texto = SimpleUploadedFile('logo.png', b'esto no es una imagen', content_type='image/png')
            self.assertEqual(self.client.patch(url, {'logo': texto}, format='multipart').status_code, 400)

            imagen = io.BytesIO()
            Image.new('RGB', (10, 10), 'red').save(imagen, 'PNG')
            png = SimpleUploadedFile('logo.png', imagen.getvalue(), content_type='image/png')
            Lugar.objects.filter(pk=self.lugar.pk).update(logo_url='https://x.example/l.png')
            respuesta = self.client.patch(url, {'logo': png}, format='multipart')
            self.assertEqual(respuesta.status_code, 200, respuesta.content)
            self.lugar.refresh_from_db()
            self.assertTrue(self.lugar.logo.name.startswith('images/logos/'))
            self.assertIsNone(self.lugar.logo_url)  # el archivo sustituye a la URL externa

    def test_logo_demasiado_grande(self):
        from unittest import mock as _mock
        from . import serializers as s
        self.client.force_authenticate(self.gestora)
        import io
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        imagen = io.BytesIO()
        Image.new('RGB', (10, 10), 'red').save(imagen, 'PNG')
        png = SimpleUploadedFile('logo.png', imagen.getvalue(), content_type='image/png')
        with _mock.patch.object(s, 'LOGO_MAX_BYTES', 10):
            respuesta = self.client.patch(f'/api/mi-lugar/{self.lugar.id}/', {'logo': png}, format='multipart')
        self.assertEqual(respuesta.status_code, 400)

    def test_ofertas_propias(self):
        self.client.force_authenticate(self.gestora)
        base = f'/api/mi-lugar/{self.lugar.id}/ofertas/'
        datos = {'deporte': self.deporte.id, 'sexo_permitido': self.sexo.id, **self.catalogos}
        creada = self.client.post(base, {**datos, 'lugar': self.ajeno.id}, format='json')
        self.assertEqual(creada.status_code, 201, creada.content)
        oferta = OfertaDeportiva.objects.get(pk=creada.json()['id'])
        self.assertEqual(oferta.lugar, self.lugar)  # el lugar lo pone el servidor
        self.assertEqual(creada.json()['deporte_nombre'], 'Pádel')

        repetida = self.client.post(base, datos, format='json')
        self.assertEqual(repetida.status_code, 400)  # misma combinación: error claro, no un 500

        self.assertEqual([o['id'] for o in self.client.get(base).json()], [oferta.id])
        self.assertEqual(self.client.patch(f'{base}{oferta.id}/', {'activa': False}, format='json').status_code, 200)
        oferta.refresh_from_db()
        self.assertFalse(oferta.activa)
        self.assertEqual(self.client.delete(f'{base}{oferta.id}/').status_code, 204)
        self.assertFalse(OfertaDeportiva.objects.filter(pk=oferta.id).exists())

    def test_ofertas_de_otro_lugar(self):
        self.client.force_authenticate(self.gestora)
        base = f'/api/mi-lugar/{self.ajeno.id}/ofertas/'
        self.assertEqual(self.client.get(base).status_code, 404)
        self.assertEqual(self.client.post(base, {'deporte': self.deporte.id}, format='json').status_code, 404)
        # La oferta ajena tampoco se alcanza a través de mi lugar
        mia = f'/api/mi-lugar/{self.lugar.id}/ofertas/{self.oferta_ajena.id}/'
        self.assertEqual(self.client.patch(mia, {'activa': False}, format='json').status_code, 404)
        self.assertEqual(self.client.delete(mia).status_code, 404)
        self.assertEqual(self.client.delete(f'{base}{self.oferta_ajena.id}/').status_code, 404)
        self.assertTrue(OfertaDeportiva.objects.filter(pk=self.oferta_ajena.id, activa=True).exists())


@override_settings(ENTITY_REQUEST_NOTIFICATION_EMAILS=['personal@example.org'])
class AltaConCuentaTests(APITestCase):
    """El alta crea un lugar pendiente con su gestor y la solicitud de siempre (#33)."""

    @classmethod
    def setUpTestData(cls):
        from .models import ComunidadAutonoma, Provincia
        User = get_user_model()
        cls.gestora = User.objects.create_user('gestora', 'gestora@example.org', 'x')
        cls.madrid = ComunidadAutonoma.objects.create(nombre='Comunidad de Madrid')
        cls.prov_madrid = Provincia.objects.create(nombre='Madrid', comunidad_autonoma=cls.madrid)
        cls.otra_ca = ComunidadAutonoma.objects.create(nombre='Galicia')
        cls.futbol = Deporte.objects.create(nombre='Fútbol')
        cls.natacion = Deporte.objects.create(nombre='Natación')

    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def datos(self, **cambios):
        datos = {
            'nombre_contacto': 'Ana', 'entidad': 'Club Nuevo', 'cif': 'b12345678', 'tipo': 'club_asociacion',
            'telefono': '600000000', 'direccion': 'Calle Mayor 1, Madrid', 'provincia': self.prov_madrid.id,
            'latitud': '40.416775', 'longitud': '-3.703790', 'descripcion': 'Club de barrio',
            'deportes': [self.futbol.id, self.natacion.id, self.futbol.id],
        }
        datos.update(cambios)
        return datos

    def test_anonimo_recibe_403(self):
        self.assertEqual(self.client.post('/api/altas/', self.datos(), format='json').status_code, 403)
        self.assertFalse(Lugar.objects.exists())

    def test_alta_crea_lugar_pendiente_con_gestor(self):
        self.client.force_authenticate(self.gestora)
        respuesta = self.client.post('/api/altas/', self.datos(), format='json')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        lugar = Lugar.objects.get()
        self.assertEqual(respuesta.json()['id'], lugar.id)
        self.assertEqual(lugar.gestor, self.gestora)
        self.assertEqual(lugar.estado_aprobacion, 'pending')
        self.assertFalse(lugar.suscripcion_activa)
        self.assertEqual(lugar.cif, 'B12345678')
        self.assertEqual(lugar.email, 'gestora@example.org')
        self.assertEqual(lugar.comunidad_autonoma, self.madrid)  # sale de la provincia
        self.assertEqual(sorted(o.deporte.nombre for o in lugar.ofertas_deportivas.all()), ['Fútbol', 'Natación'])

        # La solicitud de siempre, enlazada, con aviso en el admin y por correo
        contacto = Contacto.objects.get()
        self.assertEqual((contacto.tipo, contacto.estado_solicitud), ('alta', 'pending'))
        self.assertEqual(contacto.lugar_vinculado, lugar)
        self.assertEqual(contacto.name, 'Ana')
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Club Nuevo', mail.outbox[0].subject)

        # Aparece en «Mi espacio» del gestor
        self.assertEqual([l['id'] for l in self.client.get('/api/mi-lugar/').json()], [lugar.id])

    def test_no_sale_en_el_mapa_ni_en_la_busqueda(self):
        self.client.force_authenticate(self.gestora)
        self.client.post('/api/altas/', self.datos(), format='json')
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/lugares/').json(), [])
        self.assertEqual(self.client.get('/api/lugares/busqueda-avanzada/').json()['count'], 0)

    def test_al_aprobar_la_solicitud_deja_de_estar_pendiente(self):
        self.client.force_authenticate(self.gestora)
        self.client.post('/api/altas/', self.datos(), format='json')
        lugar = Lugar.objects.get()
        lugar.estado_aprobacion = 'approved'
        lugar.save()
        self.assertEqual(Contacto.objects.get().estado_solicitud, 'activated')

    def test_activar_desde_la_solicitud(self):
        staff = get_user_model().objects.create_superuser('personal', 'p@example.org', 'x')
        self.client.force_authenticate(self.gestora)
        self.client.post('/api/altas/', self.datos(), format='json')
        self.client.force_authenticate(None)
        entrar_como_personal(self.client, staff)
        self.assertContains(self.client.get('/admin/'), '1 lugar por aprobar')
        contacto = Contacto.objects.get()
        self.client.post('/admin/lugares/contacto/', {
            'action': 'activar_lugar_vinculado', '_selected_action': [contacto.id],
        })
        contacto.refresh_from_db()
        self.assertEqual(contacto.estado_solicitud, 'activated')
        self.assertEqual(Lugar.objects.get().estado_aprobacion, 'approved')
        self.assertNotContains(self.client.get('/admin/'), '1 lugar por aprobar')
        self.assertNotContains(self.client.get('/admin/lugares/contactopendiente/'), 'solicitud(es) pendiente(s)')

    def test_validacion(self):
        self.client.force_authenticate(self.gestora)
        casos = {
            'sin cif': self.datos(cif='  '),
            'sin entidad': self.datos(entidad=''),
            'provincia de otra comunidad': self.datos(comunidad_autonoma=self.otra_ca.id),
            'solo latitud': self.datos(longitud=None),
            'deporte inexistente': self.datos(deportes=[999999]),
            'web no válida': self.datos(web='no es una web'),
        }
        for nombre, datos in casos.items():
            with self.subTest(nombre):
                self.assertEqual(self.client.post('/api/altas/', datos, format='json').status_code, 400)
        self.assertFalse(Lugar.objects.exists())
        self.assertFalse(Contacto.objects.exists())

    def test_no_se_pueden_fijar_campos_del_personal(self):
        self.client.force_authenticate(self.gestora)
        otra = get_user_model().objects.create_user('otra', 'otra@example.org', 'x')
        self.client.post('/api/altas/', self.datos(estado_aprobacion='approved', suscripcion_activa=True,
                                                   gestor=otra.id), format='json')
        lugar = Lugar.objects.get()
        self.assertEqual(lugar.estado_aprobacion, 'pending')
        self.assertFalse(lugar.suscripcion_activa)
        self.assertEqual(lugar.gestor, self.gestora)

    def test_limite_de_altas(self):
        from rest_framework.throttling import ScopedRateThrottle
        self.client.force_authenticate(self.gestora)
        with mock.patch.dict(ScopedRateThrottle.THROTTLE_RATES, {'formularios': '2/hour'}):
            codigos = [self.client.post('/api/altas/', self.datos(entidad=f'Club {i}', cif=f'B0000000{i}'),
                                        format='json').status_code for i in range(3)]
        self.assertEqual(codigos, [201, 201, status.HTTP_429_TOO_MANY_REQUESTS])


class AltaDePrincipioAFinTests(TestCase):
    """Registro → código del correo → alta, con la sesión real de allauth (#33)."""

    base, email, clave = CuentasTests.base, CuentasTests.email, CuentasTests.clave
    setUp, _post, _codigo = CuentasTests.setUp, CuentasTests._post, CuentasTests._codigo

    def test_registro_y_alta(self):
        import json
        alta = {'nombre_contacto': 'Ana', 'entidad': 'Club Real', 'cif': 'B87654321'}
        self._post('/auth/signup', {'email': self.email, 'password': self.clave})

        # Sin confirmar el correo no hay sesión, así que tampoco alta
        sin_confirmar = self.client.post('/api/altas/', json.dumps(alta), content_type='application/json')
        self.assertEqual(sin_confirmar.status_code, 403)
        self.assertFalse(Lugar.objects.exists())

        self._post('/auth/email/verify', {'key': self._codigo()})
        respuesta = self.client.post('/api/altas/', json.dumps(alta), content_type='application/json')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        lugar = Lugar.objects.get()
        self.assertEqual(lugar.gestor.email, self.email)
        self.assertEqual(lugar.estado_aprobacion, 'pending')
        self.assertEqual(Contacto.objects.get().lugar_vinculado, lugar)


class BusquedaPorCercaniaTests(APITestCase):
    """Deporte + cercanía: distancia a cada lugar, radio y orden por distancia (#42)."""

    URL = '/api/lugares/busqueda-avanzada/'
    # Puerta del Sol (Madrid) como punto de partida.
    ORIGEN = {'latitud': '40.4168', 'longitud': '-3.7038'}

    @classmethod
    def setUpTestData(cls):
        cls.rugby = Deporte.objects.create(nombre='Rugby')
        cls.futbol = Deporte.objects.create(nombre='Fútbol')
        # Nombres al revés de la distancia, para que el orden alfabético no coincida.
        cls.lejos = crear_lugar_publicable('A Toledo', latitud=39.8628, longitud=-4.0273)        # ~67 km
        cls.medio = crear_lugar_publicable('B Alcalá', latitud=40.4818, longitud=-3.3640)        # ~30 km
        cls.cerca = crear_lugar_publicable('C Retiro', latitud=40.4153, longitud=-3.6845)        # ~1,6 km
        cls.sin_coordenadas = crear_lugar_publicable('D Sin coordenadas')
        cls.otro_deporte = crear_lugar_publicable('E Fútbol cerca', latitud=40.4170, longitud=-3.7000)
        for lugar in (cls.lejos, cls.medio, cls.cerca, cls.sin_coordenadas):
            OfertaDeportiva.objects.create(lugar=lugar, deporte=cls.rugby)
        OfertaDeportiva.objects.create(lugar=cls.otro_deporte, deporte=cls.futbol)

    def _buscar(self, **params):
        respuesta = self.client.get(self.URL, params)
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        return respuesta.json()['results']

    def test_sin_origen_orden_alfabetico_y_sin_distancia(self):
        filas = self._buscar(deporte_id=self.rugby.id)
        self.assertEqual([f['id'] for f in filas],
                         [self.lejos.id, self.medio.id, self.cerca.id, self.sin_coordenadas.id])
        self.assertTrue(all(f['distance_from_query_point'] is None for f in filas))

    def test_con_origen_ordena_por_distancia(self):
        filas = self._buscar(deporte_id=self.rugby.id, **self.ORIGEN)
        self.assertEqual([f['id'] for f in filas],
                         [self.cerca.id, self.medio.id, self.lejos.id, self.sin_coordenadas.id])
        distancias = [f['distance_from_query_point'] for f in filas]
        self.assertLess(distancias[0], 2)
        self.assertTrue(25 < distancias[1] < 35)
        self.assertTrue(60 < distancias[2] < 75)
        self.assertIsNone(distancias[3])

    def test_radio_deja_solo_los_cercanos(self):
        filas = self._buscar(deporte_id=self.rugby.id, radio_km='40', **self.ORIGEN)
        self.assertEqual([f['id'] for f in filas], [self.cerca.id, self.medio.id])
        filas = self._buscar(deporte_id=self.rugby.id, radio_km='5', **self.ORIGEN)
        self.assertEqual([f['id'] for f in filas], [self.cerca.id])

    def test_el_deporte_sigue_filtrando(self):
        filas = self._buscar(deporte_id=self.futbol.id, radio_km='5', **self.ORIGEN)
        self.assertEqual([f['id'] for f in filas], [self.otro_deporte.id])

    def test_cuenta_y_paginas_respetan_el_orden(self):
        datos = self.client.get(self.URL, {'deporte_id': self.rugby.id, 'page_size': 2, 'page': 2,
                                           **self.ORIGEN}).json()
        self.assertEqual(datos['count'], 4)
        self.assertEqual([f['id'] for f in datos['results']], [self.lejos.id, self.sin_coordenadas.id])

    def test_valores_no_validos_se_ignoran(self):
        alfabetico = [self.lejos.id, self.medio.id, self.cerca.id, self.sin_coordenadas.id]
        for params in (
            {'latitud': 'x', 'longitud': 'y', 'radio_km': '5'},
            {'latitud': '95', 'longitud': '-3.7', 'radio_km': '5'},
            {'latitud': 'nan', 'longitud': 'nan'},
        ):
            with self.subTest(params=params):
                self.assertEqual([f['id'] for f in self._buscar(deporte_id=self.rugby.id, **params)], alfabetico)
        # Radio no válido con un origen válido: se ordena por distancia, sin recortar.
        for radio in ('abc', '0', '-3'):
            with self.subTest(radio=radio):
                filas = self._buscar(deporte_id=self.rugby.id, radio_km=radio, **self.ORIGEN)
                self.assertEqual(len(filas), 4)
                self.assertEqual(filas[0]['id'], self.cerca.id)

    @override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=True)
    def test_verificados_siguen_primero(self):
        Lugar.objects.filter(pk=self.cerca.pk).update(suscripcion_activa=False)
        filas = self._buscar(deporte_id=self.rugby.id, **self.ORIGEN)
        self.assertEqual([f['id'] for f in filas],
                         [self.medio.id, self.lejos.id, self.sin_coordenadas.id, self.cerca.id])


class ArticuloModeloTests(TestCase):
    """Un artículo es propio (contenido) o un enlace externo, nunca las dos cosas ni ninguna (#27)."""

    def test_propio_y_externo_son_validos(self):
        propio = Articulo.objects.create(titulo='Estirar bien', resumen='r', contenido='Texto')
        externo = Articulo.objects.create(titulo='Enlace', resumen='r', url_externa='https://example.org/a')
        self.assertFalse(propio.es_externo)
        self.assertTrue(externo.es_externo)
        self.assertEqual(propio.estado, 'borrador')

    def test_sin_contenido_ni_url_falla(self):
        with self.assertRaises(ValidationError):
            Articulo.objects.create(titulo='Vacío', resumen='r', contenido='   ')
        self.assertFalse(Articulo.objects.exists())

    def test_contenido_y_url_a_la_vez_falla(self):
        with self.assertRaises(ValidationError):
            Articulo.objects.create(titulo='Doble', resumen='r', contenido='x', url_externa='https://example.org')

    def test_restriccion_en_la_base_de_datos(self):
        # Aunque alguien se salte save() (p. ej. con update), la base de datos lo impide.
        articulo = Articulo.objects.create(titulo='Base', resumen='r', contenido='x')
        with self.assertRaises(IntegrityError), transaction.atomic():
            Articulo.objects.filter(pk=articulo.pk).update(contenido='')

    def test_slug_se_genera_y_no_se_repite(self):
        uno = Articulo.objects.create(titulo='Correr en invierno', resumen='r', contenido='x')
        dos = Articulo.objects.create(titulo='Correr en invierno', resumen='r', contenido='y')
        self.assertEqual(uno.slug, 'correr-en-invierno')
        self.assertEqual(dos.slug, 'correr-en-invierno-2')


class ArticuloApiTests(APITestCase):
    """API pública de artículos: solo lectura y solo publicados (#27)."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.staff = User.objects.create_user('personal-art', password='x', is_staff=True)
        cls.usuario = User.objects.create_user('usuario-art', password='x')
        cls.propio = Articulo.objects.create(
            titulo='Propio', resumen='Resumen propio', contenido='Texto completo',
            estado='publicado', fecha=datetime.date(2026, 1, 2),
        )
        cls.externo = Articulo.objects.create(
            titulo='Externo', resumen='Resumen externo', url_externa='https://example.org/nota',
            estado='publicado', fecha=datetime.date(2026, 1, 3),
        )
        cls.borrador = Articulo.objects.create(titulo='Borrador', resumen='r', contenido='x')

    def test_listado_publico_solo_publicados_y_mas_recientes_primero(self):
        respuesta = self.client.get('/api/articulos/')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual([a['titulo'] for a in respuesta.data['results']], ['Externo', 'Propio'])
        self.assertEqual([a['tipo'] for a in respuesta.data['results']], ['externo', 'propio'])
        self.assertNotIn('contenido', respuesta.data['results'][0])

    def test_detalle_por_slug_con_contenido(self):
        respuesta = self.client.get(f'/api/articulos/{self.propio.slug}/')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['contenido'], 'Texto completo')
        self.assertEqual(respuesta.data['url_externa'], '')

    def test_borrador_no_se_ve_ni_para_el_personal(self):
        for usuario in (None, self.usuario, self.staff):
            self.client.force_authenticate(usuario)
            self.assertEqual(self.client.get(f'/api/articulos/{self.borrador.slug}/').status_code, 404)
            titulos = [a['titulo'] for a in self.client.get('/api/articulos/').data['results']]
            self.assertNotIn('Borrador', titulos)

    def test_sin_escritura(self):
        detalle = f'/api/articulos/{self.propio.slug}/'
        for usuario in (None, self.usuario, self.staff):
            self.client.force_authenticate(usuario)
            self.assertEqual(self.client.post('/api/articulos/', {'titulo': 'x'}).status_code, 405)
            self.assertEqual(self.client.patch(detalle, {'titulo': 'x'}).status_code, 405)
            self.assertEqual(self.client.delete(detalle).status_code, 405)
        self.propio.refresh_from_db()
        self.assertEqual(self.propio.titulo, 'Propio')


class ArticuloAdminTests(TestCase):
    """El personal crea, edita, borra y publica artículos desde el admin (#28)."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_superuser('admin-art', 'admin-art@example.org', 'x')
        cls.usuario = User.objects.create_user('usuario-admin-art', password='x')
        cls.noticias = CategoriaArticulo.objects.create(nombre='Noticias')

    def _datos(self, **extra):
        datos = {
            'titulo': 'Cómo elegir zapatillas', 'slug': '', 'resumen': 'Consejos básicos',
            'fecha': '2026-02-01', 'estado': 'borrador', 'contenido': 'Texto de prueba', 'url_externa': '',
            'categoria': self.noticias.pk,
        }
        datos.update(extra)
        return datos

    def test_usuario_sin_permiso_no_entra(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.get('/admin/lugares/articulo/')
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn('/admin/login/', respuesta['Location'])

    def test_crear_editar_y_borrar(self):
        entrar_como_personal(self.client, self.admin)
        self.assertEqual(self.client.get('/admin/lugares/articulo/').status_code, 200)
        self.assertEqual(self.client.get('/admin/lugares/articulo/add/').status_code, 200)

        respuesta = self.client.post('/admin/lugares/articulo/add/', self._datos())
        self.assertEqual(respuesta.status_code, 302)
        articulo = Articulo.objects.get()
        self.assertEqual(articulo.slug, 'como-elegir-zapatillas')
        self.assertEqual(articulo.estado, 'borrador')

        url = f'/admin/lugares/articulo/{articulo.pk}/change/'
        self.assertEqual(self.client.get(url).status_code, 200)
        respuesta = self.client.post(url, self._datos(
            slug=articulo.slug, estado='publicado', contenido='', url_externa='https://example.org/z',
        ))
        self.assertEqual(respuesta.status_code, 302)
        articulo.refresh_from_db()
        self.assertEqual(articulo.estado, 'publicado')
        self.assertTrue(articulo.es_externo)

        respuesta = self.client.post(f'/admin/lugares/articulo/{articulo.pk}/delete/', {'post': 'yes'})
        self.assertEqual(respuesta.status_code, 302)
        self.assertFalse(Articulo.objects.exists())

    def test_formulario_rechaza_propio_y_externo_a_la_vez(self):
        entrar_como_personal(self.client, self.admin)
        respuesta = self.client.post('/admin/lugares/articulo/add/', self._datos(url_externa='https://example.org'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'no las dos cosas')
        self.assertFalse(Articulo.objects.exists())

    def test_acciones_publicar_y_borrador_cambian_lo_que_ve_el_publico(self):
        articulo = Articulo.objects.create(titulo='Acción', resumen='r', contenido='x')
        self.assertEqual(self.client.get('/api/articulos/').json()['results'], [])

        entrar_como_personal(self.client, self.admin)
        self.client.post('/admin/lugares/articulo/', {'action': 'publicar', '_selected_action': [articulo.pk]})
        articulo.refresh_from_db()
        self.assertEqual(articulo.estado, 'publicado')
        self.client.logout()
        self.assertEqual([a['titulo'] for a in self.client.get('/api/articulos/').json()['results']], ['Acción'])

        entrar_como_personal(self.client, self.admin)
        self.client.post('/admin/lugares/articulo/', {'action': 'pasar_a_borrador', '_selected_action': [articulo.pk]})
        articulo.refresh_from_db()
        self.assertEqual(articulo.estado, 'borrador')
        self.assertEqual(self.client.get(f'/api/articulos/{articulo.slug}/').status_code, 404)

    @override_settings(FRONTEND_URL='https://web.example.org')
    def test_ver_en_el_sitio_lleva_a_la_pagina_del_articulo(self):
        # #30: el botón «Ver en el sitio» del admin abre la página pública (o la otra web, si es externo).
        propio = Articulo.objects.create(titulo='Ver en la web', resumen='r', contenido='x')
        externo = Articulo.objects.create(titulo='Fuera', resumen='r', url_externa='https://example.org/fuera')
        self.assertEqual(propio.get_absolute_url(), 'https://web.example.org/articulos/ver-en-la-web')
        self.assertEqual(externo.get_absolute_url(), 'https://example.org/fuera')

        entrar_como_personal(self.client, self.admin)
        self.assertContains(
            self.client.get(f'/admin/lugares/articulo/{propio.pk}/change/'), 'Ver en el sitio',
        )


    def test_la_categoria_es_obligatoria_en_el_formulario(self):
        entrar_como_personal(self.client, self.admin)
        respuesta = self.client.post('/admin/lugares/articulo/add/', self._datos(categoria=''))
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('categoria', respuesta.context['adminform'].form.errors)

    def test_autor_por_defecto_sin_ensenar_el_nombre_de_usuario(self):
        entrar_como_personal(self.client, self.admin)
        url = '/admin/lugares/articulo/add/'
        self.assertEqual(self.client.get(url).context['adminform'].form.initial['autor'], '')
        self.admin.first_name, self.admin.last_name = 'Ana', 'García'
        self.admin.save()
        self.assertEqual(self.client.get(url).context['adminform'].form.initial['autor'], 'Ana García')

    def test_filtro_por_tipo_y_listas_de_clasificacion(self):
        Articulo.objects.create(titulo='Dentro', resumen='r', contenido='x', categoria=self.noticias)
        Articulo.objects.create(titulo='Fuera', resumen='r', url_externa='https://example.org/a')
        entrar_como_personal(self.client, self.admin)
        for tipo, titulo in (('propio', 'Dentro'), ('externo', 'Fuera')):
            lista = self.client.get(f'/admin/lugares/articulo/?tipo={tipo}').context['cl'].result_list
            self.assertEqual([a.titulo for a in lista], [titulo])
        self.assertEqual(self.client.get('/admin/lugares/etiquetaarticulo/').status_code, 200)
        lista = self.client.get('/admin/lugares/categoriaarticulo/').context['cl'].result_list
        self.assertEqual([(c.nombre, c.total) for c in lista], [('Noticias', 1)])


class ArticuloClasificacionTests(APITestCase):
    """Categorías, etiquetas, fuente, filtros y páginas del listado de artículos."""

    @classmethod
    def setUpTestData(cls):
        cls.noticias = CategoriaArticulo.objects.create(nombre='Noticias')
        cls.tactica = CategoriaArticulo.objects.create(nombre='Táctica y técnica')
        cls.futbol = EtiquetaArticulo.objects.create(nombre='Fútbol')
        cls.salud = EtiquetaArticulo.objects.create(nombre='Salud')
        cls.sin_usar = EtiquetaArticulo.objects.create(nombre='Sin usar')
        cls.propio = cls._crear('Calentar bien', 1, cls.tactica, [cls.futbol, cls.salud], contenido='Los músculos')
        cls.externo = cls._crear('La liga', 2, cls.noticias, [cls.futbol], url_externa='https://www.example.org/a')
        cls._crear('Oculto', 3, cls.noticias, [cls.sin_usar], contenido='x', estado='borrador')

    @staticmethod
    def _crear(titulo, dia, categoria, etiquetas, **datos):
        articulo = Articulo.objects.create(**{
            'titulo': titulo, 'resumen': 'r', 'fecha': datetime.date(2026, 1, dia), 'categoria': categoria,
            'estado': 'publicado', **datos})
        articulo.etiquetas.set(etiquetas)
        return articulo

    def _titulos(self, **filtros):
        respuesta = self.client.get('/api/articulos/', filtros)
        self.assertEqual(respuesta.status_code, 200)
        return [a['titulo'] for a in respuesta.data['results']]

    def test_filtros_solos_y_combinados(self):
        self.assertEqual(self._titulos(), ['La liga', 'Calentar bien'])
        self.assertEqual(self._titulos(orden='antiguos'), ['Calentar bien', 'La liga'])
        self.assertEqual(self._titulos(categoria='noticias'), ['La liga'])
        self.assertEqual(self._titulos(etiqueta='futbol'), ['La liga', 'Calentar bien'])
        self.assertEqual(self._titulos(etiqueta='futbol', tipo='propio'), ['Calentar bien'])
        self.assertEqual(self._titulos(tipo='externo'), ['La liga'])
        self.assertEqual(self._titulos(categoria='noticias', tipo='propio'), [])
        self.assertEqual(self.client.get('/api/articulos/', {'tipo': 'otro'}).status_code, 400)

    def test_buscar_sin_tildes_y_sin_repetir(self):
        self.assertEqual(self._titulos(q='musculos'), ['Calentar bien'])
        self.assertEqual(self._titulos(q='example'), ['La liga'])
        self.assertEqual(self._titulos(q='futbol'), ['La liga', 'Calentar bien'])
        self.assertEqual(self._titulos(q='oculto'), [])

    def test_datos_de_la_tarjeta(self):
        externo = self.client.get('/api/articulos/').data['results'][0]
        self.assertEqual(externo['fuente'], 'example.org')  # sin nombre de la fuente, el dominio
        self.assertEqual(externo['categoria'], {'slug': 'noticias', 'nombre': 'Noticias'})
        self.assertEqual([dict(e) for e in externo['etiquetas']], [{'slug': 'futbol', 'nombre': 'Fútbol'}])

    def test_paginas(self):
        for n in range(12):
            self._crear(f'Más {n}', 10, self.noticias, [self.futbol], contenido='x')
        with self.assertNumQueries(3):  # total, artículos con su categoría y etiquetas
            primera = self.client.get('/api/articulos/').data
        self.assertEqual((primera['count'], len(primera['results'])), (14, 12))
        self.assertEqual(self._titulos(pagina=2), ['La liga', 'Calentar bien'])
        self.assertEqual(self.client.get('/api/articulos/', {'pagina': 3}).status_code, 404)

    def test_filtros_disponibles_solo_con_articulos_publicados(self):
        datos = self.client.get('/api/articulos-filtros/').data
        self.assertEqual([c['slug'] for c in datos['categorias']], ['noticias', 'tactica-y-tecnica'])
        self.assertEqual([e['slug'] for e in datos['etiquetas']], ['futbol', 'salud'])

    def test_la_fuente_escrita_manda_y_un_propio_no_tiene(self):
        self.externo.fuente = 'Diario de ejemplo'
        self.externo.save()
        self.propio.fuente = 'Algo'
        self.propio.save()
        self.assertEqual((self.externo.fuente, self.propio.fuente), ('Diario de ejemplo', ''))

    def test_no_hay_dos_etiquetas_casi_iguales_y_el_slug_no_cambia(self):
        for nombre in ('futbol', ' FÚTBOL ', '¡!'):
            with self.subTest(nombre=nombre), self.assertRaises(ValidationError):
                EtiquetaArticulo.objects.create(nombre=nombre)
        self.futbol.nombre = 'Balompié'
        self.futbol.save()
        self.assertEqual(self.futbol.slug, 'futbol')

    def test_no_se_borra_una_categoria_con_articulos(self):
        with self.assertRaises(ProtectedError):
            self.noticias.delete()


class FiltrosPorPerfilTests(APITestCase):
    """Filtros por perfil (#43): una misma oferta cumple todos los filtros; accesible y servicios."""

    URL = '/api/lugares/busqueda-avanzada/'

    @classmethod
    def setUpTestData(cls):
        cls.futbol = Deporte.objects.create(nombre='Fútbol')
        cls.baloncesto = Deporte.objects.create(nombre='Baloncesto')
        cls.masculino = Sexo.objects.create(opcion='Masculino')
        cls.femenino = Sexo.objects.create(opcion='Femenino')
        cls.federada = TipoCompeticion.objects.create(nombre='Federada')
        cls.municipal = TipoCompeticion.objects.create(nombre='Municipal')
        cls.parking = Servicio.objects.create(nombre='Parking')

        # «A Mezcla»: fútbol masculino federado + baloncesto femenino municipal.
        cls.mezcla = crear_lugar_publicable('A Mezcla')
        OfertaDeportiva.objects.create(lugar=cls.mezcla, deporte=cls.futbol, sexo_permitido=cls.masculino,
                                       tipo_competicion=cls.federada)
        OfertaDeportiva.objects.create(lugar=cls.mezcla, deporte=cls.baloncesto, sexo_permitido=cls.femenino,
                                       tipo_competicion=cls.municipal)
        # «B Femenino»: fútbol femenino municipal, accesible y con parking.
        cls.femenino_lugar = crear_lugar_publicable('B Femenino', accesible=True)
        cls.femenino_lugar.servicios.add(cls.parking)
        OfertaDeportiva.objects.create(lugar=cls.femenino_lugar, deporte=cls.futbol, sexo_permitido=cls.femenino,
                                       tipo_competicion=cls.municipal)

    def _ids(self, **params):
        respuesta = self.client.get(self.URL, params)
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        return [f['id'] for f in respuesta.json()['results']]

    def test_una_misma_oferta_cumple_todos_los_filtros(self):
        # Antes salía «A Mezcla»: tiene fútbol (masculino) y algo femenino (baloncesto).
        self.assertEqual(self._ids(deporte_id=self.futbol.id, sexo_id=self.femenino.id), [self.femenino_lugar.id])
        self.assertEqual(self._ids(deporte_id=self.futbol.id, tipo_competicion_id=self.municipal.id),
                         [self.femenino_lugar.id])
        self.assertEqual(self._ids(sexo_id=self.masculino.id, tipo_competicion_id=self.federada.id),
                         [self.mezcla.id])
        self.assertEqual(self._ids(sexo_id=self.femenino.id, tipo_competicion_id=self.municipal.id),
                         [self.mezcla.id, self.femenino_lugar.id])
        self.assertEqual(self._ids(deporte_id=self.baloncesto.id, sexo_id=self.masculino.id), [])

    def test_un_solo_filtro_sigue_igual(self):
        self.assertEqual(self._ids(sexo_id=self.femenino.id), [self.mezcla.id, self.femenino_lugar.id])
        self.assertEqual(self._ids(tipo_competicion_id=self.federada.id), [self.mezcla.id])

    def test_una_oferta_en_pausa_no_cumple_los_filtros(self):
        # El público no ve esa oferta en la ficha, así que el lugar tampoco sale al filtrar por ella.
        OfertaDeportiva.objects.filter(lugar=self.mezcla, deporte=self.futbol).update(activa=False)
        for params, esperado in (
            ({'deporte_id': self.futbol.id}, [self.femenino_lugar.id]),
            ({'sexo_id': self.masculino.id}, []),
            ({'tipo_competicion_id': self.federada.id}, []),
            ({'deporte_id': self.baloncesto.id}, [self.mezcla.id]),  # su otra oferta sigue activa
            ({}, [self.mezcla.id, self.femenino_lugar.id]),  # sin filtros de oferta sale igual
        ):
            with self.subTest(params=params):
                self.assertEqual(self._ids(**params), esperado)
                filas = self.client.get('/api/lugares/', params).json()
                filas = filas['results'] if isinstance(filas, dict) else filas
                self.assertEqual([f['id'] for f in filas], esperado)

    def test_accesible_y_servicio(self):
        self.assertEqual(self._ids(accesible='true'), [self.femenino_lugar.id])
        self.assertEqual(self._ids(servicio_id=self.parking.id), [self.femenino_lugar.id])
        # Sin marcar (o con un valor no válido) no recorta.
        self.assertEqual(self._ids(accesible='false'), [self.mezcla.id, self.femenino_lugar.id])
        self.assertEqual(self._ids(servicio_id='x'), [self.mezcla.id, self.femenino_lugar.id])

    def test_api_de_lugares_tambien_filtra_por_perfil(self):
        for params in ({'accesible': 'true'}, {'servicio_id': self.parking.id}):
            with self.subTest(params=params):
                filas = self.client.get('/api/lugares/', params).json()
                filas = filas['results'] if isinstance(filas, dict) else filas
                self.assertEqual([f['id'] for f in filas], [self.femenino_lugar.id])


class BusquedaPorTextoTests(APITestCase):
    """El texto (q) busca en nombre, descripción, dirección y deporte de las ofertas públicas."""

    URL = '/api/lugares/busqueda-avanzada/'

    @classmethod
    def setUpTestData(cls):
        cls.rugby = Deporte.objects.create(nombre='Rugby')
        cls.tenis = Deporte.objects.create(nombre='Tenis')
        cls.masculino = Sexo.objects.create(opcion='Masculino')
        cls.femenino = Sexo.objects.create(opcion='Femenino')

        # «A Norte»: dos ofertas de rugby (masculino y sin sexo) y tenis femenino.
        cls.norte = crear_lugar_publicable('A Norte')
        OfertaDeportiva.objects.create(lugar=cls.norte, deporte=cls.rugby, sexo_permitido=cls.masculino)
        OfertaDeportiva.objects.create(lugar=cls.norte, deporte=cls.rugby)
        OfertaDeportiva.objects.create(lugar=cls.norte, deporte=cls.tenis, sexo_permitido=cls.femenino)
        # «B Sur»: rugby femenino.
        cls.sur = crear_lugar_publicable('B Sur')
        OfertaDeportiva.objects.create(lugar=cls.sur, deporte=cls.rugby, sexo_permitido=cls.femenino)
        # «C Pausado»: su oferta de rugby está en pausa, el público no la ve.
        cls.pausado = crear_lugar_publicable('C Pausado')
        OfertaDeportiva.objects.create(lugar=cls.pausado, deporte=cls.rugby, activa=False)
        # Coinciden por el nombre o la descripción, sin ofertas.
        cls.contiene = crear_lugar_publicable('D Club de Rugby')
        cls.empieza = crear_lugar_publicable('Rugby Este')
        cls.descripcion = crear_lugar_publicable('A Descripción', descripcion='Campo de rugby')

    def _datos(self, **params):
        respuesta = self.client.get(self.URL, params)
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        return respuesta.json()

    def _ids(self, **params):
        return [f['id'] for f in self._datos(**params)['results']]

    def test_encuentra_por_deporte_sin_repetir_y_en_orden(self):
        # Nombre que empieza por el texto, nombre que lo contiene y el resto por orden alfabético.
        esperado = [self.empieza.id, self.contiene.id, self.descripcion.id, self.norte.id, self.sur.id]
        self.assertEqual(self._ids(q='rugby'), esperado)
        self.assertEqual(self._ids(q='RUG'), esperado)
        self.assertEqual(self._ids(q='tenis'), [self.norte.id])

    def test_una_oferta_en_pausa_no_cuenta(self):
        self.assertNotIn(self.pausado.id, self._ids(q='rugby'))
        self.assertEqual(self._ids(q='pausado'), [self.pausado.id])

    def test_total_y_paginas(self):
        paginas = [self._datos(q='rugby', page=n, page_size=2) for n in (1, 2, 3)]
        self.assertEqual([p['count'] for p in paginas], [5, 5, 5])
        ids = [f['id'] for p in paginas for f in p['results']]
        self.assertEqual(ids, self._ids(q='rugby'))

    def test_el_deporte_del_texto_y_los_filtros_son_de_la_misma_oferta(self):
        # «A Norte» tiene rugby masculino y tenis femenino: no es rugby femenino.
        self.assertEqual(self._ids(q='rugby', sexo_id=self.femenino.id), [self.sur.id])
        self.assertEqual(self._ids(q='rugby', sexo_id=self.masculino.id), [self.norte.id])
        self.assertEqual(self._ids(q='rugby', deporte_id=self.rugby.id), [self.norte.id, self.sur.id])
        self.assertEqual(self._ids(q='rugby', deporte_id=self.tenis.id), [])
        # Si el texto coincide con el nombre del lugar, los filtros se aplican como siempre.
        self.assertEqual(self._ids(q='norte', sexo_id=self.femenino.id), [self.norte.id])

    def test_un_lugar_no_publicable_no_sale_por_su_deporte(self):
        oculto = crear_lugar_publicable('E Oculto', estado_aprobacion='pending')
        OfertaDeportiva.objects.create(lugar=oculto, deporte=self.rugby)
        self.assertNotIn(oculto.id, self._ids(q='rugby'))


class BusquedaSinTildesTests(APITestCase):
    """«fútbol» y «futbol» dan lo mismo, esté como esté guardado (#155)."""

    URL = '/api/lugares/busqueda-avanzada/'

    @classmethod
    def setUpTestData(cls):
        cls.andalucia = ComunidadAutonoma.objects.create(nombre='Andalucía')
        cls.cadiz = Provincia.objects.create(nombre='Cádiz', comunidad_autonoma=cls.andalucia)
        # El mismo texto guardado con y sin tilde, en cada campo en el que se busca.
        cls.con = crear_lugar_publicable('Fútbol Este', provincia=cls.cadiz, comunidad_autonoma=cls.andalucia)
        cls.sin = crear_lugar_publicable('Futbol Oeste')
        cls.contiene = crear_lugar_publicable('A Club de Fútbol')
        cls.descripcion = crear_lugar_publicable('B Descripción', descripcion='Campo de futbol')
        cls.direccion = crear_lugar_publicable('C Dirección', direccion='Calle del Fútbol 3')
        cls.deporte_con = crear_lugar_publicable('D Uno')
        cls.deporte_sin = crear_lugar_publicable('E Dos')
        cls.futbol_7 = Deporte.objects.create(nombre='Fútbol 7')
        OfertaDeportiva.objects.create(lugar=cls.deporte_con, deporte=cls.futbol_7)
        OfertaDeportiva.objects.create(lugar=cls.deporte_sin, deporte=Deporte.objects.create(nombre='Futbol Playa'))
        crear_lugar_publicable('F Otro')

    def _datos(self, **params):
        respuesta = self.client.get(self.URL, params)
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        return respuesta.json()

    def _ids(self, **params):
        return [f['id'] for f in self._datos(**params)['results']]

    def test_mismos_resultados_y_mismo_orden_con_y_sin_tilde(self):
        # Empiezan por el texto, lo contienen en el nombre y el resto, cada grupo por nombre.
        esperado = [self.con.id, self.sin.id, self.contiene.id, self.descripcion.id, self.direccion.id,
                    self.deporte_con.id, self.deporte_sin.id]
        for q in ('fútbol', 'futbol', 'FÚTBOL', 'FUTBOL'):
            with self.subTest(q=q):
                self.assertEqual(self._ids(q=q), esperado)

    def test_total_y_paginas(self):
        for q in ('fútbol', 'futbol'):
            with self.subTest(q=q):
                paginas = [self._datos(q=q, page=n, page_size=3) for n in (1, 2, 3)]
                self.assertEqual([p['count'] for p in paginas], [7, 7, 7])
                self.assertEqual([f['id'] for p in paginas for f in p['results']], self._ids(q=q))

    def test_con_filtros_de_oferta(self):
        for q in ('fútbol', 'futbol'):
            with self.subTest(q=q):
                self.assertEqual(self._ids(q=q, deporte_id=self.futbol_7.id), [self.deporte_con.id])

    def test_los_comodines_siguen_siendo_texto(self):
        self.assertEqual(self._ids(q='%'), [])
        self.assertEqual(self._ids(q='f_tbol'), [])

    def test_filtros_de_texto_de_la_api_de_lugares(self):
        for params, esperado in (
            ({'nombre': 'fútbol'}, {self.con.id, self.sin.id, self.contiene.id}),
            ({'nombre': 'futbol'}, {self.con.id, self.sin.id, self.contiene.id}),
            ({'provincia': 'cadiz'}, {self.con.id}),
            ({'provincia': 'cádiz'}, {self.con.id}),
            ({'comunidad_autonoma': 'andalucia'}, {self.con.id}),
        ):
            with self.subTest(params=params):
                filas = self.client.get('/api/lugares/', params).json()
                self.assertEqual({f['id'] for f in filas}, esperado)

    def test_buscadores_del_admin(self):
        # Todos los search_fields propios son válidos, y el de lugares encuentra con y sin tilde.
        from django.contrib import admin

        jefa = get_user_model().objects.create_superuser('jefa-tildes', 'jefa-tildes@example.org', 'x')
        entrar_como_personal(self.client, jefa)
        for modelo, modelo_admin in admin.site._registry.items():
            if modelo._meta.app_label != 'lugares' or not modelo_admin.search_fields:
                continue
            with self.subTest(modelo=modelo.__name__):
                url = f'/admin/lugares/{modelo._meta.model_name}/'
                self.assertEqual(self.client.get(url, {'q': 'fútbol'}).status_code, status.HTTP_200_OK)
        for q in ('fútbol', 'futbol'):
            with self.subTest(q=q):
                respuesta = self.client.get('/admin/lugares/lugar/', {'q': q})
                self.assertEqual(
                    {lugar.id for lugar in respuesta.context['cl'].result_list},
                    {self.con.id, self.sin.id, self.contiene.id, self.descripcion.id, self.direccion.id},
                )


class TildesDeLosCatalogosTests(TestCase):
    """La migración corrige los nombres antiguos sin duplicar ni tocar lo demás (#155)."""

    def _migrar(self):
        import_module('lugares.migrations.0034_tildes_catalogos').poner_tildes(apps, None)

    def _sembrar(self):
        from io import StringIO

        from django.core.management import call_command

        call_command('seed_catalogos', stdout=StringIO())

    def test_renombra_conservando_el_id_y_el_seed_no_duplica(self):
        from .models import CategoriaEdad

        tildes = import_module('lugares.migrations.0034_tildes_catalogos').TILDES
        antiguas = {
            (modelo, nuevo): apps.get_model('lugares', modelo).objects.create(nombre=antiguo).pk
            for modelo, nombres in tildes.items() for antiguo, nuevo in nombres.items()
        }
        self._migrar()
        self._sembrar()
        for (modelo, nuevo), pk in antiguas.items():
            with self.subTest(nombre=nuevo):
                self.assertEqual(apps.get_model('lugares', modelo).objects.get(nombre=nuevo).pk, pk)
        self.assertEqual(
            [Deporte.objects.count(), TipoServicioOferta.objects.count(), CategoriaEdad.objects.count()],
            [20, 5, 11],
        )

    def test_no_toca_nombres_distintos_ni_choca_con_uno_que_ya_existe(self):
        Deporte.objects.create(nombre='Padel')
        Deporte.objects.create(nombre='Pádel')
        Deporte.objects.create(nombre='Padel Indoor')
        self._migrar()
        self.assertEqual(set(Deporte.objects.values_list('nombre', flat=True)), {'Padel', 'Pádel', 'Padel Indoor'})


class RegistroDeBusquedasTests(APITestCase):
    """Cada búsqueda se guarda para las estadísticas (#60), sin datos de quién busca."""

    URL = '/api/lugares/busqueda-avanzada/'
    ESTADISTICAS = '/api/lugares/estadisticas-busqueda/'

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.staff = User.objects.create_user('personal', password='x', is_staff=True)
        cls.usuario = User.objects.create_user('usuario', password='x')
        cls.madrid = Provincia.objects.create(
            nombre='Madrid', comunidad_autonoma=ComunidadAutonoma.objects.create(nombre='Comunidad de Madrid'))
        cls.sevilla = Provincia.objects.create(
            nombre='Sevilla', comunidad_autonoma=ComunidadAutonoma.objects.create(nombre='Andalucía'))
        cls.futbol = Deporte.objects.create(nombre='Fútbol')
        cls.tenis = Deporte.objects.create(nombre='Tenis')
        cls.femenino = Sexo.objects.create(opcion='Femenino')
        cls.escuela = TipoServicioOferta.objects.create(nombre='Escuela')
        crear_lugar_publicable('Club Uno', provincia=cls.madrid)

    def _buscar(self, **params):
        self.assertEqual(self.client.get(self.URL, params).status_code, status.HTTP_200_OK)

    def test_guarda_los_filtros_elegidos(self):
        self._buscar(provincia_id=self.madrid.id, deporte_id=self.futbol.id, tipo_lugar='piscina',
                     tipo_servicio_oferta_id=self.escuela.id, sexo_id=self.femenino.id)
        log = SearchLog.objects.get()
        self.assertEqual(log.provincia, self.madrid)
        self.assertEqual(log.deporte, self.futbol)
        self.assertEqual(log.tipo_lugar, 'piscina')
        self.assertEqual(log.tipo_servicio_oferta, self.escuela)
        self.assertEqual(log.sexo, self.femenino)
        self.assertIsNotNone(log.created_at)

    def test_sin_datos_personales(self):
        campos = {f.name for f in SearchLog._meta.get_fields()}
        for prohibido in ('user', 'usuario', 'ip', 'user_agent', 'session'):
            self.assertNotIn(prohibido, campos)
        self.client.force_authenticate(self.usuario)
        self._buscar(provincia_id=self.madrid.id)
        self.assertEqual(SearchLog.objects.count(), 1)

    def test_cargar_mas_no_cuenta_otra_vez(self):
        self._buscar(deporte_id=self.futbol.id)
        self._buscar(deporte_id=self.futbol.id, page=2)
        self.assertEqual(SearchLog.objects.count(), 1)

    def test_valores_que_no_existen_no_rompen_la_busqueda(self):
        self._buscar(provincia_id=99999, deporte_id=99999, tipo_lugar='inventado')
        log = SearchLog.objects.get()
        self.assertIsNone(log.provincia)
        self.assertIsNone(log.deporte)
        self.assertEqual(log.tipo_lugar, '')

    def _crear_logs(self):
        hoy = timezone.now()
        filas = [
            (self.madrid, self.futbol, 'piscina', 3),
            (self.madrid, self.tenis, 'gimnasio', 1),
            (self.sevilla, self.futbol, 'piscina', 2),
            (None, self.futbol, '', 1),
        ]
        for provincia, deporte, tipo_lugar, veces in filas:
            for _ in range(veces):
                SearchLog.objects.create(provincia=provincia, deporte=deporte, tipo_lugar=tipo_lugar)
        antiguo = SearchLog.objects.create(provincia=self.madrid, deporte=self.futbol, sexo=self.femenino)
        SearchLog.objects.filter(pk=antiguo.pk).update(created_at=hoy - datetime.timedelta(days=40))

    def test_agregar_por_cualquier_combinacion(self):
        self._crear_logs()
        filas = SearchLog.objects.agrupar('provincia', 'deporte')
        self.assertEqual(filas[0], {'provincia': self.madrid.id, 'provincia_nombre': 'Madrid',
                                    'deporte': self.futbol.id, 'deporte_nombre': 'Fútbol', 'total': 4})
        self.assertEqual(sum(f['total'] for f in filas), 8)
        self.assertIn({'provincia': None, 'provincia_nombre': None, 'deporte': self.futbol.id,
                       'deporte_nombre': 'Fútbol', 'total': 1}, filas)

        por_tipo = SearchLog.objects.filtrar(deporte=self.futbol.id).agrupar('tipo_lugar')
        self.assertEqual(por_tipo[0], {'tipo_lugar': 'piscina', 'tipo_lugar_nombre': 'Piscina', 'total': 5})

        filtrado = SearchLog.objects.filtrar(provincia=self.madrid.id, genero=self.femenino.id)
        self.assertEqual(filtrado.count(), 1)
        desde = timezone.localdate() - datetime.timedelta(days=7)
        self.assertEqual(SearchLog.objects.filtrar(provincia=self.madrid.id, desde=desde).count(), 4)
        with self.assertRaises(ValueError):
            SearchLog.objects.agrupar('usuario')

    def test_estadisticas_con_filtros_y_agrupacion(self):
        self._crear_logs()
        self.client.force_authenticate(self.staff)
        datos = self.client.get(self.ESTADISTICAS, {
            'deporte_id': self.futbol.id, 'agrupar_por': 'provincia,tipo_lugar',
        }).json()
        self.assertEqual(datos['total_busquedas'], 7)
        self.assertEqual(datos['agrupado'][0]['provincia_nombre'], 'Madrid')
        self.assertEqual(datos['agrupado'][0]['tipo_lugar'], 'piscina')
        self.assertEqual(datos['agrupado'][0]['total'], 3)
        self.assertEqual(datos['top_provincias'][0], {'provincia': self.madrid.id, 'provincia_nombre': 'Madrid',
                                                      'total': 4})
        self.assertEqual(datos['top_tipos_lugar'][0]['tipo_lugar'], 'piscina')
        self.assertEqual(datos['top_generos'], [{'genero': self.femenino.id, 'genero_nombre': 'Femenino',
                                                 'total': 1}])

        sin_agrupar = self.client.get(self.ESTADISTICAS).json()
        self.assertEqual(sin_agrupar['total_busquedas'], 8)
        self.assertNotIn('agrupado', sin_agrupar)

    def test_estadisticas_parametros_no_validos(self):
        self.client.force_authenticate(self.staff)
        for params in ({'agrupar_por': 'usuario'}, {'desde': 'ayer'}, {'provincia_id': 'x'}):
            with self.subTest(params=params):
                self.assertEqual(self.client.get(self.ESTADISTICAS, params).status_code,
                                 status.HTTP_400_BAD_REQUEST)

    def test_estadisticas_solo_para_el_personal(self):
        self.assertEqual(self.client.get(self.ESTADISTICAS).status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.usuario)
        self.assertEqual(self.client.get(self.ESTADISTICAS).status_code, status.HTTP_403_FORBIDDEN)


class VisitasYClicsTests(APITestCase):
    """Visitas a la ficha y clics en los contactos, contados por lugar y día sin datos personales (#46)."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.staff = User.objects.create_user('personal', password='x', is_staff=True)
        cls.usuario = User.objects.create_user('usuario', password='x')
        cls.gestora = User.objects.create_user('gestora', password='x')
        cls.lugar = crear_lugar_publicable('Club Visitado', gestor=cls.gestora)
        cls.otro = crear_lugar_publicable('Club Otro')
        cls.oculto = Lugar.objects.create(nombre='Club Oculto', estado_aprobacion='pending')

    def setUp(self):
        from django.core.cache import cache
        cache.clear()  # los límites por IP se guardan en la caché

    def _contar(self, lugar, tipo):
        return self.client.post(f'/api/lugares/{lugar.id}/interaccion/', {'tipo': tipo}, format='json')

    def test_anonimo_suma_visitas_y_clics_en_una_fila_por_dia(self):
        for tipo in ('visita', 'visita', 'telefono', 'como_llegar'):
            self.assertEqual(self._contar(self.lugar, tipo).status_code, status.HTTP_204_NO_CONTENT)
        self._contar(self.otro, 'visita')
        hoy = timezone.localdate()
        self.assertEqual(InteraccionLugar.objects.get(lugar=self.lugar, tipo='visita', dia=hoy).total, 2)
        self.assertEqual(InteraccionLugar.objects.filter(lugar=self.lugar).count(), 3)
        self.assertEqual(list(InteraccionLugar.objects.por_lugar()), [
            {'lugar': self.lugar.id, 'visitas': 2, 'clics': 2},
            {'lugar': self.otro.id, 'visitas': 1, 'clics': 0},
        ])

    def test_usuario_con_sesion_cuenta(self):
        self.client.force_authenticate(self.usuario)
        self._contar(self.lugar, 'web')
        self.assertEqual(InteraccionLugar.objects.get().total, 1)

    def test_sin_datos_personales(self):
        campos = {f.name for f in InteraccionLugar._meta.get_fields()}
        self.assertEqual(campos, {'id', 'lugar', 'tipo', 'dia', 'total'})

    def test_personal_y_gestor_del_lugar_no_cuentan(self):
        for usuario in (self.staff, self.gestora):
            with self.subTest(usuario=usuario.username):
                self.client.force_authenticate(usuario)
                self.assertEqual(self._contar(self.lugar, 'visita').status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(InteraccionLugar.objects.exists())
        # La gestora sí cuenta como visitante en el lugar de otro.
        self._contar(self.otro, 'visita')
        self.assertEqual(InteraccionLugar.objects.get().lugar, self.otro)

    def test_lugar_no_publicado_o_inexistente_da_404(self):
        self.assertEqual(self._contar(self.oculto, 'visita').status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.post('/api/lugares/99999/interaccion/', {'tipo': 'visita'},
                                          format='json').status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(InteraccionLugar.objects.exists())

    def test_tipo_no_valido_da_400(self):
        for cuerpo in ({'tipo': 'compra'}, {}):
            with self.subTest(cuerpo=cuerpo):
                respuesta = self.client.post(f'/api/lugares/{self.lugar.id}/interaccion/', cuerpo, format='json')
                self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(InteraccionLugar.objects.exists())

    def test_solo_post(self):
        self.assertEqual(self.client.get(f'/api/lugares/{self.lugar.id}/interaccion/').status_code,
                         status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_limite_por_ip(self):
        from rest_framework.throttling import ScopedRateThrottle
        with mock.patch.dict(ScopedRateThrottle.THROTTLE_RATES, {'interacciones': '2/min'}):
            codigos = [self._contar(self.lugar, 'visita').status_code for _ in range(3)]
        self.assertEqual(codigos, [204, 204, status.HTTP_429_TOO_MANY_REQUESTS])
        self.assertEqual(InteraccionLugar.objects.get().total, 2)

    def test_registrar_por_fechas(self):
        ayer = timezone.localdate() - datetime.timedelta(days=1)
        InteraccionLugar.registrar(self.lugar, 'visita', dia=ayer)
        InteraccionLugar.registrar(self.lugar, 'visita')
        InteraccionLugar.registrar(self.lugar, 'email')
        self.assertEqual(list(InteraccionLugar.objects.entre(desde=timezone.localdate()).por_lugar()),
                         [{'lugar': self.lugar.id, 'visitas': 1, 'clics': 1}])
        self.assertEqual(list(InteraccionLugar.objects.entre(hasta=ayer).por_lugar()),
                         [{'lugar': self.lugar.id, 'visitas': 1, 'clics': 0}])

    def test_admin_solo_lectura(self):
        from django.contrib.admin.sites import site
        modelo_admin = site._registry[InteraccionLugar]
        peticion = mock.Mock(user=self.staff)
        self.assertFalse(modelo_admin.has_add_permission(peticion))
        self.assertFalse(modelo_admin.has_change_permission(peticion))


class RankingTests(APITestCase):
    """Ranking público (#55): lo más buscado (#60) y los lugares más vistos (#46), con filtros."""

    URL = '/api/ranking/'

    @classmethod
    def setUpTestData(cls):
        cls.madrid = Provincia.objects.create(
            nombre='Madrid', comunidad_autonoma=ComunidadAutonoma.objects.create(nombre='Comunidad de Madrid'))
        cls.sevilla = Provincia.objects.create(
            nombre='Sevilla', comunidad_autonoma=ComunidadAutonoma.objects.create(nombre='Andalucía'))
        cls.futbol = Deporte.objects.create(nombre='Fútbol')
        cls.tenis = Deporte.objects.create(nombre='Tenis')
        cls.masculino = Sexo.objects.create(opcion='Masculino')
        cls.femenino = Sexo.objects.create(opcion='Femenino')
        cls.clases = TipoServicioOferta.objects.create(nombre='Clases')

        # «Club Fútbol» (Madrid): fútbol masculino + tenis femenino con clases.
        cls.club = crear_lugar_publicable('Club Fútbol', provincia=cls.madrid, tipo='club_asociacion')
        OfertaDeportiva.objects.create(lugar=cls.club, deporte=cls.futbol, sexo_permitido=cls.masculino)
        OfertaDeportiva.objects.create(lugar=cls.club, deporte=cls.tenis, sexo_permitido=cls.femenino,
                                       tipo_servicio=cls.clases)
        # «Piscina Sur» (Sevilla): fútbol femenino.
        cls.piscina = crear_lugar_publicable('Piscina Sur', provincia=cls.sevilla, tipo='piscina')
        OfertaDeportiva.objects.create(lugar=cls.piscina, deporte=cls.futbol, sexo_permitido=cls.femenino)
        # Oculto: no publicable, aunque tenga visitas no sale.
        cls.oculto = Lugar.objects.create(nombre='Club Oculto', estado_aprobacion='pending', provincia=cls.madrid)

        hoy = timezone.localdate()
        hace_60 = hoy - datetime.timedelta(days=60)
        for lugar, tipo, total, dia in (
            (cls.club, 'visita', 5, hoy),
            (cls.club, 'telefono', 2, hoy),
            (cls.piscina, 'visita', 8, hoy),
            (cls.piscina, 'web', 1, hoy),
            (cls.club, 'visita', 20, hace_60),  # fuera de los últimos 30 días
            (cls.oculto, 'visita', 99, hoy),
        ):
            InteraccionLugar.objects.create(lugar=lugar, tipo=tipo, total=total, dia=dia)

        for datos in (
            {'deporte': cls.futbol, 'provincia': cls.madrid},
            {'deporte': cls.futbol, 'provincia': cls.sevilla, 'sexo': cls.femenino},
            {'deporte': cls.tenis, 'provincia': cls.madrid, 'tipo_lugar': 'piscina'},
            {'provincia': cls.madrid},  # sin deporte: cuenta en el total, no en el top de deportes
        ):
            SearchLog.objects.create(**datos)
        viejo = SearchLog.objects.create(deporte=cls.tenis)
        SearchLog.objects.filter(pk=viejo.pk).update(
            created_at=timezone.now() - datetime.timedelta(days=60))

    def _get(self, **params):
        respuesta = self.client.get(self.URL, params)
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.content)
        return respuesta.json()

    def _lugares(self, **params):
        return [(f['nombre'], f['visitas'], f['clics']) for f in self._get(**params)['lugares_mas_vistos']]

    def test_una_oferta_en_pausa_no_cumple_los_filtros(self):
        self.assertEqual(self._lugares(deporte_id=self.tenis.id), [('Club Fútbol', 5, 2)])
        OfertaDeportiva.objects.filter(lugar=self.club, deporte=self.tenis).update(activa=False)
        self.assertEqual(self._lugares(deporte_id=self.tenis.id), [])
        self.assertEqual(self._lugares(), [('Piscina Sur', 8, 1), ('Club Fútbol', 5, 2)])

    def test_anonimo_ve_el_ranking_de_los_ultimos_30_dias(self):
        datos = self._get()
        self.assertEqual(datos['periodo']['dias'], 30)
        self.assertEqual(datos['total_busquedas'], 4)
        self.assertEqual([(f['deporte_nombre'], f['total']) for f in datos['deportes_mas_buscados']],
                         [('Fútbol', 2), ('Tenis', 1)])
        self.assertEqual([(f['tipo_lugar'], f['total']) for f in datos['tipos_lugar_mas_buscados']],
                         [('piscina', 1)])
        # Más visitas primero; el lugar oculto no sale aunque tenga más.
        self.assertEqual(self._lugares(), [('Piscina Sur', 8, 1), ('Club Fútbol', 5, 2)])
        primero = datos['lugares_mas_vistos'][0]
        self.assertEqual(primero['posicion'], 1)
        self.assertEqual(primero['provincia_nombre'], 'Sevilla')
        self.assertEqual(primero['tipo_nombre'], 'Piscina')
        self.assertTrue(primero['verificado'])

    def test_periodo(self):
        self.assertEqual(self._get(dias='todo')['total_busquedas'], 5)
        self.assertEqual(self._lugares(dias='todo'), [('Club Fútbol', 25, 2), ('Piscina Sur', 8, 1)])
        self.assertEqual(self._get(dias='todo')['deportes_mas_buscados'][1]['total'], 2)  # tenis

    def test_filtro_por_provincia_y_tipo_de_lugar(self):
        datos = self._get(provincia_id=self.madrid.id)
        self.assertEqual(datos['total_busquedas'], 3)
        self.assertEqual(self._lugares(provincia_id=self.madrid.id), [('Club Fútbol', 5, 2)])
        self.assertEqual(self._lugares(tipo_lugar='piscina'), [('Piscina Sur', 8, 1)])
        self.assertEqual(self._get(tipo_lugar='piscina')['total_busquedas'], 1)

    def test_filtro_por_deporte_y_genero_en_una_misma_oferta(self):
        self.assertEqual(self._lugares(deporte_id=self.futbol.id), [('Piscina Sur', 8, 1), ('Club Fútbol', 5, 2)])
        # «Género» = público del lugar: fútbol femenino solo lo ofrece la piscina; el club tiene
        # fútbol (masculino) y algo femenino (tenis), pero no en la misma oferta.
        self.assertEqual(self._lugares(deporte_id=self.futbol.id, sexo_id=self.femenino.id),
                         [('Piscina Sur', 8, 1)])
        self.assertEqual(self._get(deporte_id=self.futbol.id, sexo_id=self.femenino.id)['total_busquedas'], 1)
        self.assertEqual(self._lugares(tipo_servicio_oferta_id=self.clases.id), [('Club Fútbol', 5, 2)])

    def test_sin_resultados(self):
        datos = self._get(provincia_id=self.sevilla.id, tipo_lugar='gimnasio')
        self.assertEqual(datos['total_busquedas'], 0)
        self.assertEqual(datos['lugares_mas_vistos'], [])
        self.assertEqual(datos['deportes_mas_buscados'], [])

    def test_parametros_no_validos_dan_400(self):
        for params in ({'provincia_id': 'x'}, {'tipo_lugar': 'castillo'}, {'dias': '0'}, {'dias': 'mucho'}):
            with self.subTest(params=params):
                self.assertEqual(self.client.get(self.URL, params).status_code, status.HTTP_400_BAD_REQUEST)

    def test_no_publicables_no_salen_ni_para_el_personal(self):
        User = get_user_model()
        self.client.force_authenticate(User.objects.create_user('personal', password='x', is_staff=True))
        nombres = [f[0] for f in self._lugares()]
        self.assertNotIn('Club Oculto', nombres)

    def test_sin_datos_de_quien_busca_o_visita(self):
        datos = self._get()
        self.assertEqual(set(datos), {'periodo', 'total_busquedas', 'deportes_mas_buscados',
                                      'tipos_lugar_mas_buscados', 'lugares_mas_vistos'})
        self.assertEqual(set(datos['lugares_mas_vistos'][0]), {
            'posicion', 'id', 'nombre', 'tipo', 'tipo_nombre', 'provincia_nombre', 'verificado', 'visitas', 'clics'})

    def test_solo_lectura(self):
        self.assertEqual(self.client.post(self.URL, {}).status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


def hoja_xlsx(*filas, titulos=('Nombre *', 'Tipo de lugar *', 'Dirección *', 'Provincia *', 'CIF / NIF', 'Deportes', 'Teléfono')):
    from openpyxl import Workbook
    libro = Workbook()
    for fila in (titulos, *filas):
        libro.active.append(list(fila))
    salida = io.BytesIO()
    libro.save(salida)
    return SimpleUploadedFile('lugares.xlsx', salida.getvalue())


class CargarLugaresTests(TestCase):
    """Cargar lugares desde una hoja de cálculo, en el admin (#64)."""

    CARGAR = '/admin/lugares/lugar/cargar/'
    REVISAR = '/admin/lugares/lugar/cargar/revisar/'
    SITUAR = '/admin/lugares/lugar/situar/'
    BUENA = ('Club Norte', 'Club / asociación', 'Calle Mayor, 1, Burgos', 'Burgos', 'g-12345678', 'Tenis, pádel', 947000000.0)

    @classmethod
    def setUpTestData(cls):
        cls.jefa = get_user_model().objects.create_superuser('jefa', 'jefa@example.org', 'x')
        comunidad = ComunidadAutonoma.objects.create(nombre='Castilla y León de prueba')
        otra = ComunidadAutonoma.objects.create(nombre='Otra de prueba')
        cls.burgos = Provincia.objects.get_or_create(nombre='Burgos', defaults={'comunidad_autonoma': comunidad})[0]
        cls.valencia = Provincia.objects.get_or_create(
            nombre='Valencia/València', defaults={'comunidad_autonoma': otra})[0]
        cls.bizkaia = Provincia.objects.get_or_create(nombre='Bizkaia', defaults={'comunidad_autonoma': otra})[0]
        for nombre in ('Tenis', 'Pádel', 'Fútbol 7', 'Fútbol Sala'):
            Deporte.objects.get_or_create(nombre=nombre)

    def setUp(self):
        entrar_como_personal(self.client, self.jefa)
        # Ninguna prueba sale a internet ni espera entre búsquedas.
        self.buscar = mock.patch('lugares.carga_admin.buscar_en_provincia', return_value=None).start()
        self.geocodificador = mock.patch('lugares.models.crear_geocodificador').start()
        mock.patch('lugares.carga_admin.PAUSA_ENTRE_BUSQUEDAS', 0).start()
        self.addCleanup(mock.patch.stopall)

    def _subir(self, archivo, estado='pending', **datos):
        return self.client.post(self.CARGAR, {'archivo': archivo, 'estado': estado, **datos})

    def _revisar(self, *filas, **opciones):
        archivo = hoja_xlsx(*filas, **({'titulos': opciones.pop('titulos')} if 'titulos' in opciones else {}))
        self.assertRedirects(self._subir(archivo, **opciones), self.REVISAR, fetch_redirect_response=False)
        return self.client.get(self.REVISAR)

    def _confirmar(self, pagina):
        return self.client.post(self.REVISAR, {'clave': pagina.context['clave']})

    def _errores(self, *fila, **opciones):
        return ' '.join(self._revisar(fila, **opciones).context['filas'][0].errores)

    def test_de_principio_a_fin(self):
        pagina = self._revisar(self.BUENA)
        self.assertContains(pagina, 'Cargar 1 lugar')
        self.assertEqual(Lugar.objects.count(), 0)  # revisar no guarda nada

        respuesta = self._confirmar(pagina)
        self.assertRedirects(respuesta, self.SITUAR + '?empezar=1', fetch_redirect_response=False)
        lugar = Lugar.objects.get()
        self.assertEqual(
            (lugar.nombre, lugar.tipo, lugar.cif, lugar.telefono, lugar.provincia, lugar.comunidad_autonoma, lugar.estado_aprobacion),
            ('Club Norte', 'club_asociacion', 'G12345678', '947000000', self.burgos, self.burgos.comunidad_autonoma, 'pending'))
        self.assertEqual({o.deporte.nombre for o in lugar.ofertas_deportivas.all()}, {'Tenis', 'Pádel'})
        self.geocodificador.assert_not_called()  # las direcciones se buscan después, por tandas
        from django.contrib.admin.models import LogEntry
        self.assertIn('hoja de cálculo', LogEntry.objects.get().change_message)

        # Doble clic: la segunda vez no carga nada.
        self.assertRedirects(self._confirmar(pagina), self.CARGAR, fetch_redirect_response=False)
        self.assertEqual(Lugar.objects.count(), 1)

    def test_las_filas_malas_no_frenan_a_las_buenas(self):
        pagina = self._revisar(self.BUENA, ('Sin provincia', 'Gimnasio', 'Calle 2'), ('', '', '', ''))
        self.assertEqual((pagina.context['buenas'], pagina.context['con_errores']), (1, 1))
        self.assertContains(pagina, 'Falta «Provincia»')
        self._confirmar(pagina)
        self.assertEqual(list(Lugar.objects.values_list('nombre', flat=True)), ['Club Norte'])

        # Se corrige y se sube la lista entera: solo entra el que faltaba.
        pagina = self._revisar(self.BUENA, ('Sin provincia', 'Gimnasio', 'Calle 2', 'Burgos'))
        self.assertEqual((pagina.context['buenas'], pagina.context['repetidas']), (1, 1))
        self._confirmar(pagina)
        self.assertEqual(Lugar.objects.count(), 2)

    def test_errores_que_se_explican(self):
        self.assertIn('¿Querías decir', self._errores('A', 'Gimnasio', 'Calle 1', 'Burgo'))
        self.assertIn('«Fútbol 7» o «Fútbol Sala»', self._errores('A', 'Gimnasio', 'Calle 1', 'Burgos', '', 'futbol'))
        self.assertIn('letras dañadas', self._errores('Alcorc\ufffdn', 'Gimnasio', 'Calle 1', 'Burgos'))
        self.assertIn('no es un tipo de lugar', self._errores('A', 'Bar', 'Calle 1', 'Burgos'))
        base = ('Nombre', 'Tipo', 'Dirección', 'Provincia')
        for titulo, valor in (('Correo', 'no-es-un-correo'), ('Web', 'dos palabras'), ('Accesible', 'quizá'),
                              ('Latitud', '40,4'), ('Instagram', 'javascript://alert(1)')):
            with self.subTest(titulo):
                self.assertTrue(self._errores('A', 'Gimnasio', 'Calle 1', 'Burgos', valor, titulos=(*base, titulo)))

    def test_valores_escritos_de_otra_forma(self):
        titulos = ('NOMBRE', 'tipo', 'direccion', 'provincia', 'Web', 'Instagram', 'Latitud', 'Longitud', 'Accesible', 'Notas')
        pagina = self._revisar(
            ('Uno', 'CLUB', 'Calle 1', 'valencia', 'club.example', '@club.uno', '39,4699', -0.3763, 'Sí', 'x'),
            ('Dos', 'polideportivo', 'Calle 2', 'Vizcaya'), titulos=titulos)
        uno, dos = pagina.context['filas']
        self.assertEqual((uno.errores, dos.errores), ([], []))
        self.assertEqual((uno.lugar.provincia, dos.lugar.provincia), (self.valencia, self.bizkaia))
        self.assertEqual(uno.lugar.web, 'https://club.example')
        self.assertEqual(uno.lugar.instagram_link, 'https://www.instagram.com/club.uno')
        self.assertEqual((str(uno.lugar.latitud), str(uno.lugar.longitud)), ('39.469900', '-0.376300'))
        self.assertTrue(uno.lugar.accesible)
        self.assertEqual(pagina.context['sin_usar'], ['Notas'])

    def test_repetidos_y_mismo_cif(self):
        Lugar.objects.create(nombre='Club Sur', provincia=self.burgos, cif='B1')
        pagina = self._revisar(
            ('club  sur', 'Gimnasio', 'Calle 1', 'Burgos'),      # ya existe
            ('Club Este', 'Gimnasio', 'Calle 2', 'Burgos', 'b1'),  # otro con el mismo CIF
            ('Club Este', 'Gimnasio', 'Calle 3', 'Burgos'),      # repetido dentro del archivo
            ('Club Este', 'Gimnasio', 'Calle 4', 'Bizkaia'))     # mismo nombre en otra provincia
        filas = pagina.context['filas']
        self.assertEqual([fila.repetido for fila in filas], [True, False, True, False])
        self.assertIn('mismo CIF', filas[1].avisos[0])
        self.assertIn('mismo nombre', filas[3].avisos[0])
        self._confirmar(pagina)
        self.assertEqual(Lugar.objects.filter(nombre='Club Este', requiere_documentacion=True).count(), 2)

    def test_aprobados_con_cuota(self):
        hasta = timezone.localdate() + datetime.timedelta(days=365)
        sin_cif = ('Sin CIF', 'Gimnasio', 'Calle 2', 'Burgos')
        with override_settings(DEPORTECA_MOSTRAR_NO_VERIFICADOS=False):
            pagina = self._revisar(self.BUENA, sin_cif, estado='approved_paid', suscripcion_hasta=hasta.isoformat())
            self.assertEqual(pagina.context['saldran'], 1)
            self.assertIn('CIF', pagina.context['filas'][1].que_falta)
            self._confirmar(pagina)
            self.assertEqual([lugar.nombre for lugar in Lugar.objects.publicables()], ['Club Norte'])
        self.assertEqual(Lugar.objects.get(nombre='Club Norte').suscripcion_hasta, hasta)
        self.assertEqual(len(mail.outbox), 0)

    def test_aprobados_sin_cuota(self):
        self._confirmar(self._revisar(self.BUENA, estado='approved'))
        lugar = Lugar.objects.get()
        self.assertEqual((lugar.estado_aprobacion, lugar.suscripcion_activa), ('approved', False))

    def test_csv_de_excel_en_espanol(self):
        texto = 'Nombre;Tipo;Dirección;Provincia\r\nPeña Ciclista;Otro;"Calle 1; bajo";Burgos\r\n'
        self._subir(SimpleUploadedFile('lista.csv', texto.encode('cp1252')))
        fila, = self.client.get(self.REVISAR).context['filas']
        self.assertEqual((fila.errores, fila.lugar.nombre, fila.lugar.direccion), ([], 'Peña Ciclista', 'Calle 1; bajo'))

    def test_archivos_que_no_valen(self):
        casos = {
            'tiene que ser .xlsx o .csv': SimpleUploadedFile('lista.pdf', b'x'),
            'No se ha podido leer': SimpleUploadedFile('lista.xlsx', b'no es un excel'),
            'Faltan columnas obligatorias': SimpleUploadedFile('lista.csv', b'Nombre,Tipo\nA,Otro\n'),
            'No se encuentra la fila con los': SimpleUploadedFile('lista.csv', b'a,b\n1,2\n'),
            'La lista está vacía': hoja_xlsx(),
            'Hay más de una columna': SimpleUploadedFile('lista.csv', b'Nombre,Club,Tipo\nA,B,Otro\n'),
            'Hay más de 300 lugares': hoja_xlsx(*[(f'Club {n}', 'Otro', 'Calle', 'Burgos') for n in range(301)]),
        }
        for mensaje, archivo in casos.items():
            with self.subTest(mensaje):
                self.assertContains(self._subir(archivo), mensaje)

    def test_la_plantilla_se_puede_subir(self):
        from openpyxl import load_workbook
        libro = load_workbook(io.BytesIO(self.client.get(self.CARGAR + 'plantilla/').content))
        libro['Lugares'].cell(row=2, column=1, value='Desde la plantilla')
        for columna, valor in enumerate(('Gimnasio', 'Calle 1', 'Burgos'), start=2):
            libro['Lugares'].cell(row=2, column=columna, value=valor)
        salida = io.BytesIO()
        libro.save(salida)
        self._subir(SimpleUploadedFile('p.xlsx', salida.getvalue()))
        pagina = self.client.get(self.REVISAR)
        self.assertEqual((pagina.context['buenas'], pagina.context['sin_usar']), (1, []))

    def test_buscar_direcciones_por_tandas(self):
        lugares = [Lugar(nombre=f'Club {n}', direccion=f'Calle {n}', provincia=self.burgos) for n in range(12)]
        for lugar in lugares:
            lugar.save(geocodificar=False)
        self.buscar.side_effect = lambda direccion, provincia: None if direccion == 'Calle 3' else Point(42.34, -3.69)

        pagina = self.client.post(self.SITUAR, {'desde': 0})
        self.assertEqual((pagina.context['quedan'], pagina.context['seguir']), (2, True))
        pagina = self.client.post(self.SITUAR, {'desde': pagina.context['desde']})
        self.assertTrue(pagina.context['terminado'])
        self.assertEqual([lugar.nombre for lugar in pagina.context['no_encontrados']], ['Club 3'])
        self.assertEqual(self.buscar.call_count, 12)  # el que no se encuentra no se repite sin fin
        self.assertEqual(Lugar.objects.filter(latitud__isnull=False).count(), 11)

    def test_si_el_servicio_de_mapas_falla_se_para(self):
        Lugar(nombre='Club', direccion='Calle 1').save(geocodificar=False)
        self.buscar.side_effect = GeocoderUnavailable('caído')
        pagina = self.client.post(self.SITUAR, {'desde': 0})
        self.assertEqual((pagina.context['fallo'], pagina.context['seguir'], pagina.context['quedan']), (True, False, 1))
        self.assertContains(pagina, 'no responde')

    def test_abreviaturas_de_las_direcciones(self):
        with mock.patch('lugares.geocodificacion.crear_geocodificador') as crear:
            crear.return_value.geocode.return_value = None
            buscar_en_provincia('C/ Asturias, s/n, 28320 Pinto', 'Madrid')
            buscar_en_provincia('Av. del Puerto, 3, Valencia', 'Valencia/València')
        self.assertEqual([llamada.args[0] for llamada in crear.return_value.geocode.call_args_list],
                         ['Calle Asturias, 28320 Pinto, Madrid', 'Avenida del Puerto, 3, Valencia'])

    def test_permisos(self):
        from django.contrib.auth.models import Permission
        persona = get_user_model().objects.create_user('persona', password='x', is_staff=True)
        persona.user_permissions.add(Permission.objects.get(codename='view_lugar'))
        entrar_como_personal(self.client, persona)
        for url in (self.CARGAR, self.REVISAR, self.CARGAR + 'plantilla/', self.SITUAR):
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.assertNotContains(self.client.get('/admin/lugares/lugar/'), 'Cargar desde una hoja')

    def test_el_boton_solo_esta_en_la_lista_general(self):
        lista = self.client.get('/admin/lugares/lugar/')
        self.assertContains(lista, 'Cargar desde una hoja')
        self.assertContains(lista, 'Buscar direcciones en el mapa')
        self.assertNotContains(self.client.get('/admin/lugares/lugargimnasio/'), 'Cargar desde una hoja')

    def test_cancelar(self):
        self._revisar(self.BUENA)
        self.client.post(self.REVISAR, {'cancelar': 'Cancelar'})
        self.assertRedirects(self.client.get(self.REVISAR), self.CARGAR, fetch_redirect_response=False)
        self.assertEqual(Lugar.objects.count(), 0)
