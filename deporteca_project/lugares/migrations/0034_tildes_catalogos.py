from django.db import migrations

# Nombres que cargaba seed_catalogos sin tilde → nombre bien escrito (#155).
TILDES = {
    'Deporte': {
        'Futbol 7': 'Fútbol 7',
        'Futbol Sala': 'Fútbol Sala',
        'Voley': 'Vóley',
        'Natacion': 'Natación',
        'Padel': 'Pádel',
    },
    'TipoServicioOferta': {
        'Entrenamiento y competicion': 'Entrenamiento y competición',
        'Tecnificacion': 'Tecnificación',
    },
    'CategoriaEdad': {
        'Prebenjamin': 'Prebenjamín',
        'Benjamin': 'Benjamín',
        'Alevin': 'Alevín',
        'Junior': 'Júnior',
        'Senior': 'Sénior',
    },
}


def poner_tildes(apps, schema_editor):
    """Cambia solo las filas con el nombre antiguo exacto, y solo si el nuevo no existe ya.

    La fila conserva su id, así que las ofertas y las estadísticas no cambian, y volver a
    ejecutar seed_catalogos no crea duplicados.
    """
    for modelo, nombres in TILDES.items():
        filas = apps.get_model('lugares', modelo).objects
        for antiguo, nuevo in nombres.items():
            if not filas.filter(nombre=nuevo).exists():
                filas.filter(nombre=antiguo).update(nombre=nuevo)


class Migration(migrations.Migration):

    dependencies = [
        ('lugares', '0033_extension_unaccent'),
    ]

    operations = [
        migrations.RunPython(poner_tildes, migrations.RunPython.noop),
    ]
