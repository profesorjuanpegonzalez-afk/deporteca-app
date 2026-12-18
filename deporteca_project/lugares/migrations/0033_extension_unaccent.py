from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


class Migration(migrations.Migration):
    """Búsqueda sin tildes (#155).

    `unaccent` es una extensión «de confianza» desde PostgreSQL 13: la crea el propietario de la
    base de datos, sin ser superusuario. Si ya existe, no se hace nada.
    """

    dependencies = [
        ('lugares', '0032_lugar_aviso_publicacion_enviado'),
    ]

    operations = [
        UnaccentExtension(),
    ]
