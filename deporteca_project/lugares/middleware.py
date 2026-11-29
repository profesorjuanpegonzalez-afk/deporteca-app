from django.conf import settings
from django.http import Http404


class AdminHostMiddleware:
    """Responde 404 en /admin/ salvo desde los hosts de DJANGO_ADMIN_ALLOWED_HOSTS.

    Así una web pública puede ocultar el admin y dejarlo solo en un host interno.
    Si la lista está vacía, el admin funciona en cualquier host.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        allowed = settings.ADMIN_ALLOWED_HOSTS
        if allowed and request.path.startswith('/admin/') and request.get_host() not in allowed:
            raise Http404()
        return self.get_response(request)
