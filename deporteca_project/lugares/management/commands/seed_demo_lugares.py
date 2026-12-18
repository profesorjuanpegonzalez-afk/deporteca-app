"""Datos ficticios para una demo o para desarrollo.

Uso: python manage.py seed_demo_lugares

- Carga comunidades y provincias (provincias_y_ccaa.json) si la tabla está vacía.
- Carga los catálogos (seed_catalogos).
- Crea o actualiza lugares inventados, todos publicables, con sus ofertas.

Se puede ejecutar varias veces: no duplica nada. Todos los datos son inventados:
correos y webs en example.org, teléfonos 900 000 0xx y CIF de prueba.
"""
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from lugares.models import (
    CategoriaEdad,
    ComunidadAutonoma,
    Deporte,
    Lugar,
    OfertaDeportiva,
    Provincia,
    Sexo,
    TipoCompeticion,
    TipoServicioOferta,
)

FIXTURE_PROVINCIAS = Path(__file__).resolve().parents[3] / 'provincias_y_ccaa.json'

# El nombre identifica al lugar al repetir el comando: si se cambia aquí, se crea otro.
# (nombre, tipo, provincia, latitud, longitud, accesible,
#  [(deporte, sexo, categoría de edad, tipo de competición, tipo de servicio), ...])
LUGARES_DEMO = [
    ("Club Atletismo Retiro Demo", "club_asociacion", "Madrid", 40.415300, -3.684500, True, [
        ("Atletismo", "Mixto", "Infantil", "Federada", "Entrenamiento y competición"),
        ("Atletismo", "Femenino", "Sénior", "Federada", "Entrenamiento y competición"),
    ]),
    ("Gimnasio Castellana Demo", "gimnasio", "Madrid", 40.453000, -3.688300, True, [
        ("Gimnasia Deportiva", "Mixto", "Benjamín", "Escolar", "Entrenamiento"),
    ]),
    ("Piscina Montjuïc Demo", "piscina", "Barcelona", 41.364000, 2.153000, True, [
        ("Natación", "Mixto", "Alevín", "Federada", "Entrenamiento y competición"),
        ("Waterpolo", "Masculino", "Cadete", "Federada", "Entrenamiento y competición"),
        ("Natación", "Mixto", "Prebenjamín", "Torneos no oficiales", "Campus Verano"),
    ]),
    ("Club Baloncesto Eixample Demo", "club_asociacion", "Barcelona", 41.387000, 2.170000, False, [
        ("Baloncesto 5x5", "Femenino", "Infantil", "Federada", "Entrenamiento y competición"),
        ("Baloncesto 3x3", "Mixto", "Júnior", "Torneos no oficiales", "Entrenamiento"),
    ]),
    ("Centro Deportivo Turia Demo", "centro", "Valencia/València", 39.470000, -0.376000, True, [
        ("Pádel", "Mixto", "Sénior", "Municipal", "Entrenamiento"),
        ("Tenis", "Mixto", "Alevín", "Escolar", "Tecnificación"),
    ]),
    ("Club Voley Triana Demo", "club_asociacion", "Sevilla", 37.377000, -5.987000, False, [
        ("Vóley","Femenino", "Cadete", "Federada", "Entrenamiento y competición"),
    ]),
    ("Escuela Fútbol Malagueta Demo", "club_asociacion", "Málaga", 36.720000, -4.420000, False, [
        ("Fútbol 7", "Mixto", "Benjamín", "Municipal", "Entrenamiento y competición"),
        ("Fútbol Sala", "Masculino", "Infantil", "Escolar", "Campus Navidad"),
    ]),
    ("Frontón y Escalada Abando Demo", "centro", "Bizkaia", 43.263000, -2.935000, True, [
        ("Escalada", "Mixto", "Juvenil", "Torneos no oficiales", "Entrenamiento"),
    ]),
    ("Club Rugby Ebro Demo", "club_asociacion", "Zaragoza", 41.656000, -0.877000, False, [
        ("Rugby", "Femenino", "Alevín", "Federada", "Entrenamiento y competición"),
        ("Rugby", "Mixto", "Infantil", "Municipal", "Entrenamiento"),
    ]),
    ("Piscina Riazor Demo", "piscina", "A Coruña", 43.370000, -8.396000, True, [
        ("Natación", "Mixto", "Sénior", "Municipal", "Entrenamiento"),
    ]),
    ("Club Balonmano Segura Demo", "club_asociacion", "Murcia", 37.984000, -1.128000, False, [
        ("Balonmano", "Masculino", "Cadete", "Federada", "Entrenamiento y competición"),
    ]),
    ("Sala Esgrima Pisuerga Demo", "centro", "Valladolid", 41.652000, -4.724000, True, [
        ("Esgrima", "Mixto", "Infantil", "Federada", "Tecnificación"),
    ]),
    ("Centro Hockey Palma Demo", "centro", "Illes Balears", 39.570000, 2.650000, False, [
        ("Hockey Hierba", "Mixto", "Alevín", "Escolar", "Campus Verano"),
    ]),
    ("Gimnasio Alhambra Demo", "gimnasio", "Granada", 37.177000, -3.598000, True, [
        ("Gimnasia Deportiva", "Femenino", "Juvenil", "Federada", "Entrenamiento y competición"),
    ]),
]


class Command(BaseCommand):
    help = "Carga datos ficticios: provincias, catálogos y lugares publicables con ofertas"

    @transaction.atomic
    def handle(self, *args, **options):
        if not ComunidadAutonoma.objects.exists():
            call_command('loaddata', str(FIXTURE_PROVINCIAS), verbosity=0)
            self.stdout.write("comunidades y provincias: cargadas desde provincias_y_ccaa.json")
        call_command('seed_catalogos', stdout=self.stdout)

        creados = 0
        for indice, (nombre, tipo, provincia, lat, lng, accesible, ofertas) in enumerate(LUGARES_DEMO, start=1):
            prov = self._buscar(Provincia, nombre=provincia)
            lugar, creado = Lugar.objects.update_or_create(
                nombre=nombre,
                defaults={
                    'cif': f"B9{indice:07d}",
                    'tipo': tipo,
                    'descripcion': "Entidad ficticia para la demo de Deporteca. Los datos no son reales.",
                    'direccion': f"Calle de Ejemplo {indice}, {prov.nombre}",
                    'latitud': lat,
                    'longitud': lng,
                    'provincia': prov,
                    'comunidad_autonoma': prov.comunidad_autonoma,
                    'telefono': f"900 000 {indice:03d}",
                    'email': f"lugar{indice}@example.org",
                    'web': f"https://example.org/lugar-{indice}",
                    'accesible': accesible,
                    'estado_aprobacion': 'approved',
                    'suscripcion_activa': True,
                },
            )
            creados += creado
            for deporte, sexo, categoria, competicion, servicio in ofertas:
                OfertaDeportiva.objects.get_or_create(
                    lugar=lugar,
                    deporte=self._buscar(Deporte, nombre=deporte),
                    sexo_permitido=self._buscar(Sexo, opcion=sexo),
                    categoria_edad=self._buscar(CategoriaEdad, nombre=categoria),
                    tipo_competicion=self._buscar(TipoCompeticion, nombre=competicion),
                    tipo_servicio=self._buscar(TipoServicioOferta, nombre=servicio),
                    defaults={'activa': True},
                )
            if not lugar.puede_publicar_contenido:
                raise CommandError(f"{nombre} no queda publicable: {lugar.avisos_publicacion}")

        self.stdout.write(self.style.SUCCESS(
            f"Lugares demo: {len(LUGARES_DEMO)} publicables ({creados} nuevos)."
        ))

    @staticmethod
    def _buscar(modelo, **filtro):
        try:
            return modelo.objects.get(**filtro)
        except modelo.DoesNotExist:
            raise CommandError(f"Falta {modelo._meta.verbose_name} {filtro} en la base de datos.")
