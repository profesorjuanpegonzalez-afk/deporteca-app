import logging

from functools import partial

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from .models import Contacto, Lugar

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Contacto)
def notify_new_entity_request(sender, instance, created, **kwargs):
    if not created:
        return

    recipients = getattr(settings, 'ENTITY_REQUEST_NOTIFICATION_EMAILS', None)
    if not recipients:
        recipients = [email for _, email in getattr(settings, 'ADMINS', [])]

    if not recipients:
        return

    # Los textos vienen del formulario público: sin saltos de línea en el asunto.
    if instance.tipo == 'consulta':
        asunto = " ".join(str(instance.subject).split())
        subject = f"Nuevo mensaje de contacto: {asunto}"
        message = (
            f"Se ha recibido un mensaje desde la página de contacto.\n\n"
            f"Nombre: {instance.name}\n"
            f"Email: {instance.email}\n"
            f"Asunto: {instance.subject}\n\n"
            f"{instance.message}\n"
        )
    else:
        nombre = " ".join(str(instance.entidad or instance.name).split())
        subject = f"Nueva solicitud de entidad: {nombre}"
        message = _texto_alta(instance)

    # Si el correo falla, el mensaje se guarda igual, pero el fallo queda en el registro.
    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@deporteca.local'),
            recipient_list=recipients,
        )
    except Exception:
        logger.exception("No se ha podido enviar el aviso del mensaje %s", instance.id)


# Sin `sender`: los lugares guardados desde las secciones por tipo del admin (LugarGimnasio,
# LugarPiscina…) envían la señal con su propia clase, no con Lugar.
@receiver(post_save)
def programar_aviso_publicacion(sender, instance, raw=False, **kwargs):
    if raw or not isinstance(instance, Lugar) or instance.aviso_publicacion_enviado:
        return
    # robust: un error en el aviso queda en el registro y no estropea el guardado, que ya está hecho.
    transaction.on_commit(partial(avisar_lugar_publicado, instance.pk), robust=True)


def avisar_lugar_publicado(lugar_id):
    """Avisa al gestor, una sola vez, de que su lugar ya se ve en la web.

    Mira lo que hay en la base de datos, no el objeto que se guardó. La fila queda bloqueada
    mientras se envía, para que dos guardados a la vez no manden dos correos.
    """
    with transaction.atomic():
        lugar = (
            Lugar.objects.select_for_update(of=('self',), no_key=True)
            .select_related('gestor')
            .filter(pk=lugar_id, aviso_publicacion_enviado__isnull=True, gestor__isnull=False)
            .first()
        )
        if lugar is None or not lugar.gestor.email or not lugar.puede_publicar_contenido:
            return

        nombre = " ".join(lugar.nombre.split())  # sin saltos de línea en el asunto
        try:
            send_mail(
                subject=f"«{nombre}» ya sale en Deporteca",
                message=(
                    f"Hola:\n\n"
                    f"«{nombre}» ya se puede ver en Deporteca:\n"
                    f"{settings.FRONTEND_URL}/lugar/{lugar.pk}\n\n"
                    f"Puedes cambiar la ficha y las ofertas cuando quieras en «Mi espacio»:\n"
                    f"{settings.FRONTEND_URL}/cuenta\n\n"
                    f"Un saludo,\n"
                    f"Deporteca\n"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[lugar.gestor.email],
            )
        except Exception:
            # Sin anotar: se vuelve a intentar la próxima vez que se guarde el lugar.
            logger.exception("No se ha podido avisar al gestor de que el lugar %s ya es visible", lugar_id)
            return
        Lugar.objects.filter(pk=lugar_id).update(aviso_publicacion_enviado=timezone.now())


def _texto_alta(instance):
    return (
        f"Se ha recibido una nueva solicitud de entidad.\n\n"
        f"Entidad: {instance.entidad or '-'}\n"
        f"Contacto: {instance.name}\n"
        f"Email: {instance.email}\n"
        f"Telefono: {instance.telefono or '-'}\n"
        f"Tipo de lugar: {instance.tipo_lugar or '-'}\n"
        f"Direccion: {instance.direccion or '-'}\n"
        f"Presentacion: {instance.presentacion or '-'}\n"
        f"Estado: {instance.estado_solicitud}\n"
        f"Solicitud ID: {instance.id}\n"
    )
