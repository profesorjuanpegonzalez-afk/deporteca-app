from allauth.mfa.models import Authenticator
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = (
        'Quita el doble factor de una cuenta (móvil perdido y sin códigos de respaldo). '
        'La próxima vez que entre en /admin/ tendrá que activarlo de nuevo (#68).'
    )

    def add_arguments(self, parser):
        parser.add_argument('usuario', help='Nombre de usuario de la cuenta')

    def handle(self, *args, **options):
        User = get_user_model()
        try:
            usuario = User.objects.get_by_natural_key(options['usuario'])
        except User.DoesNotExist:
            raise CommandError(f'No existe el usuario «{options["usuario"]}».')
        borrados, _ = Authenticator.objects.filter(user=usuario).delete()
        if borrados:
            self.stdout.write(self.style.SUCCESS(
                f'Doble factor de «{usuario}» borrado. Al entrar en /admin/ se le pedirá activarlo otra vez.'
            ))
        else:
            self.stdout.write(f'«{usuario}» no tenía el doble factor activado: nada que borrar.')
