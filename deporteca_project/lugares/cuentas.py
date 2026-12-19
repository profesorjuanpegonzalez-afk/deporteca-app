"""Ajustes propios de las cuentas (django-allauth)."""
import logging

from allauth.account.adapter import DefaultAccountAdapter
from django.conf import settings

logger = logging.getLogger(__name__)


class AdaptadorCuentas(DefaultAccountAdapter):
    """Avisos de seguridad de la cuenta, como «tu contraseña ha cambiado».

    El cambio ya está hecho cuando se envía el aviso: si el correo falla, queda en el registro
    y quien ha cambiado la contraseña no ve un error.
    """

    def send_notification_mail(self, template_prefix, user, context=None, email=None):
        contexto = {'frontend_url': settings.FRONTEND_URL, **(context or {})}
        try:
            super().send_notification_mail(template_prefix, user, contexto, email)
        except Exception:
            logger.exception("No se ha podido enviar el aviso «%s» a la cuenta %s", template_prefix, user.pk)
