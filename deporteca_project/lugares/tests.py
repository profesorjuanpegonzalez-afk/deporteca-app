from unittest import mock

from django.contrib.auth import get_user_model
from rest_framework import status
from geopy.exc import GeocoderServiceError
from rest_framework.test import APITestCase

from .filters import LugarFilter
from .models import Lugar


def crear_lugar_publicable(nombre, **campos):
    datos = {'estado_aprobacion': 'approved', 'cif': f'B{abs(hash(nombre)) % 10**8:08d}', 'suscripcion_activa': True}
    datos.update(campos)
    return Lugar.objects.create(nombre=nombre, **datos)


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
        with self.assertLogs('lugares.filters', level='WARNING') as logs:
            LugarFilter(datos, queryset=Lugar.objects.all()).qs.count()
        salida = '\n'.join(logs.output)
        self.assertNotIn(self.DIRECCION, salida)
        return salida

    def test_error_de_geocodificacion(self):
        with mock.patch('lugares.filters.Nominatim') as nominatim:
            nominatim.return_value.geocode.side_effect = GeocoderServiceError(f'fallo con {self.DIRECCION}')
            salida = self._filtrar({'address_query': self.DIRECCION, 'radio_km': '5'})
        self.assertIn('GeocoderServiceError', salida)

    def test_direccion_no_encontrada(self):
        with mock.patch('lugares.filters.Nominatim') as nominatim:
            nominatim.return_value.geocode.return_value = None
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
        with mock.patch('lugares.views.Nominatim') as nominatim, self.assertLogs('lugares.views', level='ERROR') as logs:
            nominatim.return_value.geocode.side_effect = RuntimeError('detalle-interno-secreto')
            respuesta = self.client.get('/api/address-suggestions/search/', {'query': 'Madrid'})
        self.assertEqual(respuesta.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertNotIn('detalle-interno-secreto', respuesta.content.decode())
        self.assertIn('detalle-interno-secreto', '\n'.join(logs.output))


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
            'estado: pendiente de revision', 'falta el CIF', 'falta la cuota (suscripción activa)',
        ])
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
        self.client.force_login(self.admin)
        respuesta = self.client.post('/admin/lugares/contacto/', {
            'action': 'activar_lugar_vinculado', '_selected_action': ids,
        }, follow=True)
        mensajes = self._mensajes(respuesta)
        self.assertIn('1 lugar(es) activados y visibles en el mapa.', mensajes)
        self.assertIn('«Club sin cuota» activado, pero no sale en el mapa: '
                      'falta la cuota (suscripción activa).', mensajes)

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
            ['«Club aprobado» guardado, pero no sale en el mapa: falta el CIF; '
             'falta la cuota (suscripción activa).'],
        )

    def test_paginas_del_admin(self):
        lugar = Lugar.objects.create(nombre='Club sin cuota', cif='B33333333', estado_aprobacion='approved')
        self.client.force_login(self.admin)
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
        self.assertEqual(datos['motivos_no_visible'], ['falta la cuota (suscripción activa)'])


class AvisoAltasTests(APITestCase):
    """Cada alta nueva se ve en el admin y se avisa por correo (#34)."""

    datos_alta = {'name': 'Ana', 'email': 'ana@example.org', 'subject': 'Alta', 'message': '-'}

    def test_portada_del_admin_muestra_pendientes(self):
        from .models import Contacto
        Contacto.objects.create(**self.datos_alta)
        admin = get_user_model().objects.create_superuser('jefe', 'jefe@example.org', 'x')
        self.client.force_login(admin)
        respuesta = self.client.get('/admin/')
        self.assertContains(respuesta, 'Revisar ahora')
        self.assertContains(respuesta, '/admin/lugares/contactopendiente/')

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
