from django.conf import settings
from django.db import migrations, models
from django.db.models import Q
from django.utils import timezone


def dar_por_avisados_los_visibles(apps, schema_editor):
    """Los lugares que ya se ven en la web no reciben un aviso atrasado.

    Es la regla de LugarQuerySet.publicables() en el momento de esta migración.
    """
    Lugar = apps.get_model('lugares', 'Lugar')
    visibles = Lugar.objects.filter(
        estado_aprobacion='approved', requiere_documentacion=False, aviso_publicacion_enviado__isnull=True)
    if not getattr(settings, 'DEPORTECA_MOSTRAR_NO_VERIFICADOS', False):
        visibles = visibles.filter(
            Q(suscripcion_hasta__isnull=True) | Q(suscripcion_hasta__gte=timezone.localdate()),
            suscripcion_activa=True,
        ).exclude(cif__isnull=True).exclude(cif='')
    visibles.update(aviso_publicacion_enviado=timezone.now())


class Migration(migrations.Migration):

    dependencies = [
        ('lugares', '0031_lugar_documentacion_revisada'),
    ]

    operations = [
        migrations.AddField(
            model_name='lugar',
            name='aviso_publicacion_enviado',
            field=models.DateTimeField(blank=True, editable=False, help_text='Cuándo se avisó por correo al gestor de que el lugar ya sale en la web. Se envía una sola vez. En los lugares que ya eran visibles al añadir este aviso, es la fecha de ese cambio.', null=True, verbose_name='Aviso de publicación enviado'),
        ),
        migrations.RunPython(dar_por_avisados_los_visibles, migrations.RunPython.noop),
    ]
