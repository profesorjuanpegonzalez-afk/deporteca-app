"""Portada del admin: qué hay que hacer hoy.

Cada tarjeta enlaza a una lista ya filtrada. La cuenta y el filtro de la lista salen de la misma
consulta (LugarQuerySet o los filtros de admin.py), así que el número siempre coincide.
"""
import datetime
from urllib.parse import urlencode

from django.contrib import admin
from django.urls import reverse
from django.utils import timezone

from .models import Contacto, ContactoPendiente, Lugar, mostrar_no_verificados

MAX_EJEMPLOS = 5


def _lista(modelo, **filtros):
    return f"{reverse(f'admin:lugares_{modelo._meta.model_name}_changelist')}?{urlencode(filtros)}"


def _ejemplos(lugares, total, explicar):
    """Los primeros lugares de la tarjeta, cada uno con su motivo y el enlace a su ficha."""
    return {
        'ejemplos': [
            {'nombre': lugar.nombre, 'motivo': explicar(lugar),
             'enlace': reverse('admin:lugares_lugar_change', args=[lugar.pk])}
            for lugar in lugares[:MAX_EJEMPLOS]
        ],
        'resto': max(total - MAX_EJEMPLOS, 0),
    }


def _fecha_cuota(lugar):
    return f"{'venció' if lugar.cuota_vencida else 'termina'} el {lugar.suscripcion_hasta:%d/%m/%Y}"


def _tareas_de_lugares():
    por_aprobar = Lugar.objects.filter(estado_aprobacion='pending').count()
    yield {
        'nombre': "lugares por aprobar",
        'total': por_aprobar,
        'titulo': "1 lugar por aprobar" if por_aprobar == 1 else f"{por_aprobar} lugares por aprobar",
        'texto': "Revisa sus datos y decide si se aprueba o se rechaza.",
        'enlace': _lista(Lugar, estado_aprobacion__exact='pending'),
    }

    ocultos = Lugar.objects.aprobados_ocultos()
    total = ocultos.count()
    yield {
        'nombre': "lugares aprobados que no se ven",
        'total': total,
        'titulo': "1 lugar aprobado que no sale en la web" if total == 1
        else f"{total} lugares aprobados que no salen en la web",
        'texto': "Ya están aprobados, pero les falta algo para que la gente los vea.",
        'enlace': _lista(Lugar, situacion='ocultos'),
        **(_ejemplos(ocultos, total, lambda lugar: '; '.join(lugar.motivos_no_visible)) if total else {}),
    }

    cuotas = Lugar.objects.cuota_por_renovar().order_by('suscripcion_hasta', 'nombre')
    total = cuotas.count()
    yield {
        'nombre': "cuotas por renovar",
        'total': total,
        'titulo': "1 cuota vencida o a punto de terminar" if total == 1
        else f"{total} cuotas vencidas o a punto de terminar",
        'texto': "Terminan en los próximos 30 días o ya han terminado. Sin la cuota al día, el lugar deja de "
                 + ("estar verificado." if mostrar_no_verificados() else "salir en la web."),
        'enlace': _lista(Lugar, situacion='cuotas'),
        **(_ejemplos(cuotas, total, _fecha_cuota) if total else {}),
    }

    documentos = Lugar.objects.documentacion_por_revisar().count()
    yield {
        'nombre': "documentación por revisar",
        'total': documentos,
        'titulo': "1 lugar con documentación por revisar" if documentos == 1
        else f"{documentos} lugares con documentación por revisar",
        'texto': "Otro lugar tiene el mismo nombre o CIF. Pide un documento que lo acredite y, cuando lo hayas "
                 "visto, marca «Documentación revisada» en su ficha.",
        'enlace': _lista(Lugar, situacion='documentacion'),
    }


def _tarea_solicitudes():
    total = ContactoPendiente.objects.filter(
        tipo='alta', estado_solicitud='pending', lugar_vinculado__isnull=True).count()
    return {
        'nombre': "solicitudes sin lugar creado",
        'total': total,
        'titulo': "1 solicitud sin lugar creado" if total == 1 else f"{total} solicitudes sin lugar creado",
        'texto': "Alguien pidió entrar en Deporteca, pero su lugar todavía no existe. Selecciona la solicitud y "
                 "elige la acción «Crear un lugar pendiente…».",
        'enlace': _lista(ContactoPendiente, lugar_creado='no'),
    }


def _tarea_mensajes():
    # Las mismas fechas que el filtro «Últimos 7 días» de Django, para que salga marcado en la lista.
    hoy = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    fechas = {'created_at__gte': hoy - datetime.timedelta(days=7), 'created_at__lt': hoy + datetime.timedelta(days=1)}
    total = Contacto.objects.filter(tipo='consulta', **fechas).count()
    return {
        'nombre': "mensajes de los últimos 7 días",
        'total': total,
        'titulo': "1 mensaje en los últimos 7 días" if total == 1 else f"{total} mensajes en los últimos 7 días",
        'texto': "Enviados desde la página de contacto. Aquí no se sabe cuáles están contestados: se cuentan todos.",
        'enlace': _lista(Contacto, tipo__exact='consulta', **fechas),
    }


def tareas_de_hoy(request):
    """Tarjetas con algo pendiente y nombres de lo que está al día, solo de las secciones que puede ver."""
    def puede_ver(modelo):
        return admin.site.get_model_admin(modelo).has_view_or_change_permission(request)

    tareas = []
    if puede_ver(ContactoPendiente):
        tareas.append(_tarea_solicitudes())
    if puede_ver(Lugar):
        tareas.extend(_tareas_de_lugares())
    if puede_ver(Contacto):
        tareas.append(_tarea_mensajes())
    return {
        'hay_tareas_que_mirar': bool(tareas),
        'tareas': [tarea for tarea in tareas if tarea['total']],
        'tareas_al_dia': [tarea['nombre'] for tarea in tareas if not tarea['total']],
    }
