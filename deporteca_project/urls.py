# deporteca_project/deporteca_project/urls.py
from django.contrib import admin # type: ignore
from django.urls import path, include # type: ignore
from django.conf import settings # type: ignore # Importar settings para servir archivos de media
from django.conf.urls.static import static # type: ignore # Importar static para servir archivos de media

from lugares import acceso_personal

# --- ELIMINADO: DefaultRouter y router.register() de aquí ---
# Estas configuraciones deben estar en lugares/urls.py

urlpatterns = [
    # Acceso del personal con doble factor (#68). Van antes que el admin para sustituir su login.
    path('admin/login/', acceso_personal.entrar),
    path('admin/2fa/', acceso_personal.segundo_factor, name='admin_2fa'),
    path('admin/2fa/activar/', acceso_personal.activar, name='admin_2fa_activar'),
    path('admin/2fa/codigos/', acceso_personal.codigos, name='admin_2fa_codigos'),
    path('admin/', admin.site.urls),
    # --- CAMBIO CLAVE AQUÍ: Incluir las URLs de la app 'lugares' bajo el prefijo 'api/' ---
    # Esto asume que 'lugares/urls.py' ya no tiene el prefijo 'api/' y solo define las rutas del router.
    # Cuentas (#71): /api/auth/browser/v1/... (registro, confirmar correo, entrar, salir, contraseña)
    path('api/auth/', include('allauth.headless.urls')),
    path('api/', include('lugares.urls')),
]

# Servir archivos de medios durante el desarrollo (esto sí va en el urls.py principal)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
