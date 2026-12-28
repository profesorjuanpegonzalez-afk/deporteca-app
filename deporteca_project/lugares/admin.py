from django.contrib import admin
from django.contrib import messages
from django import forms
from django.conf import settings
from django.contrib.admin.utils import unquote
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from allauth.mfa.models import Authenticator
from .models import (
    ComunidadAutonoma, Provincia, Deporte, Sexo, CategoriaEdad, Lugar, OfertaDeportiva,
    TipoEvento, Evento, TipoCompeticion, TipoServicioOferta, SearchLog, Contacto, Sugerencia,
    LugarClubAsociacion, LugarGimnasio, LugarPiscina, LugarCentroDeportivo, LugarOtro, ContactoPendiente,
    Servicio, Articulo, CategoriaArticulo, EtiquetaArticulo, InteraccionLugar
)
from .carga_admin import CargaDeLugares
from .situacion_admin import CuotaForm, aplicar_aprobacion, que_pasara, situacion
from .tareas_admin import tareas_de_hoy

APROBAR = "Aprobar"
APROBAR_CON_CUOTA = "Aprobar y marcar la cuota como pagada"


def sin_tildes(*campos):
    """search_fields del admin sin distinguir tildes, como el buscador de la web (#155)."""
    return tuple(f'{campo}__unaccent__icontains' for campo in campos)


class SinBorrarDesdeLaCasilla:
    """Quita el aspa roja junto a las casillas (gestor, provincia, deporte…).

    Parecía quitar el valor de la ficha, pero borraba esa cuenta o esa provincia de todo Deporteca.
    Quien tiene que borrarlas puede hacerlo en su propia sección.
    """

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        campo = super().formfield_for_dbfield(db_field, request, **kwargs)
        if campo and hasattr(campo.widget, 'can_delete_related'):
            campo.widget.can_delete_related = False
        return campo


# Inline para OfertaDeportiva en LugarAdmin (sin cambios)
class OfertaDeportivaInline(SinBorrarDesdeLaCasilla, admin.TabularInline):
    model = OfertaDeportiva
    fields = ['deporte', 'sexo_permitido', 'categoria_edad', 'tipo_competicion', 'tipo_servicio', 'activa']
    extra = 1

# --- NUEVO INLINE PARA EVENTOS ---
class EventoInline(SinBorrarDesdeLaCasilla, admin.TabularInline):
    model = Evento
    fields = ['titulo', 'tipo_evento', 'fecha_inicio', 'fecha_fin', 'precio', 'es_gratuito', 'link_noticia', 'descripcion']
    extra = 1 # Número de formularios vacíos para añadir eventos
    max_num = 5 # Opcional: limitar el número de eventos que se pueden añadir directamente aquí
# --- FIN NUEVO INLINE ---

# Formulario personalizado para el LugarAdmin (sin cambios)
class LugarAdminForm(forms.ModelForm):
    class Meta:
        model = Lugar
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # No son obligatorios para guardar, pero sin ellos el lugar no se publica.
        if not settings.DEPORTECA_MOSTRAR_NO_VERIFICADOS:
            if 'cif' in self.fields:
                self.fields['cif'].help_text = 'Necesario para que el lugar salga en la web.'
            if 'suscripcion_activa' in self.fields:
                self.fields['suscripcion_activa'].help_text += ' Sin ella, el lugar no sale en la web.'

    def clean(self):
        cleaned_data = super().clean()
        logo = cleaned_data.get('logo')
        logo_url = cleaned_data.get('logo_url')

        if logo and logo_url:
            raise forms.ValidationError(
                "Elige solo una opción para el logo: sube un archivo o pon la dirección de una imagen, no las dos cosas."
            )
        return cleaned_data

def avisar_no_visible(model_admin, request, lugar, prefijo="guardado"):
    """Aviso en el admin: el lugar está aprobado pero no sale en la web, y por qué."""
    model_admin.message_user(
        request,
        f"«{lugar.nombre}» {prefijo}, pero no sale en la web: {'; '.join(lugar.motivos_no_visible)}.",
        level=messages.WARNING,
    )


class SituacionFilter(admin.SimpleListFilter):
    """Los mismos grupos que las tarjetas de la portada (tareas_admin.py)."""
    title = "situación"
    parameter_name = 'situacion'

    def lookups(self, request, model_admin):
        return [
            ('ocultos', "Aprobado, pero no sale en la web"),
            ('cuotas', "Cuota vencida o que termina en 30 días"),
            ('documentacion', "Con documentación por revisar"),
        ]

    def queryset(self, request, queryset):
        if self.value() == 'ocultos':
            return queryset.aprobados_ocultos()
        if self.value() == 'cuotas':
            return queryset.cuota_por_renovar()
        if self.value() == 'documentacion':
            return queryset.documentacion_por_revisar()
        return queryset


@admin.register(Lugar)
class LugarAdmin(CargaDeLugares, SinBorrarDesdeLaCasilla, admin.ModelAdmin):
    form = LugarAdminForm
    change_form_template = 'admin/lugares/lugar/change_form.html'  # la misma en las secciones por tipo
    list_display = (
        'nombre', 'tipo', 'estado_aprobacion', 'cif', 'suscripcion_activa', 'suscripcion_hasta', 'verificado',
        'visible', 'que_falta', 'falta_documentacion', 'comunidad_autonoma', 'provincia', 'telefono', 'email', 
        'web_link', 'instagram_link_display', 'x_link_display', 
        'display_logo_source'
    )
    list_filter = (
        SituacionFilter,
        'tipo',
        'estado_aprobacion',
        'comunidad_autonoma', 
        'provincia', 
        'suscripcion_activa',
        'requiere_documentacion',
        'ofertas_deportivas__deporte', 
        'ofertas_deportivas__categoria_edad', 
        'ofertas_deportivas__sexo_permitido',
        'ofertas_deportivas__tipo_competicion',
        'ofertas_deportivas__tipo_servicio',
        'eventos__tipo_evento', # --- NUEVO FILTRO POR TIPO DE EVENTO ---
    )
    search_fields = sin_tildes('nombre', 'descripcion', 'direccion')
    inlines = [OfertaDeportivaInline, EventoInline] # --- AÑADIR EventoInline AQUÍ ---
    # La documentación pendiente la calcula Lugar.save(); el personal la resuelve con «Documentación revisada».
    readonly_fields = ('que_falta', 'falta_documentacion', 'motivo_documentacion', 'aviso_publicacion_enviado')
    autocomplete_fields = ('gestor',)
    
    fieldsets = (
        ('Datos básicos', {
            'fields': ('nombre', 'tipo', 'cif', 'descripcion', 'accesible'),
        }),
        ('Aprobación y cuota', {
            'fields': ('que_falta', 'estado_aprobacion', 'suscripcion_activa', 'suscripcion_hasta'),
        }),
        ('Documentación', {
            'fields': ('falta_documentacion', 'motivo_documentacion', 'documentacion_revisada'),
            'description': 'Solo hace falta cuando dos lugares tienen el mismo nombre o CIF. Se comprueba solo al '
                           'guardar y, mientras falte, este lugar no sale en la web.',
        }),
        ('Ubicación', {
            'fields': ('direccion', 'provincia', 'comunidad_autonoma', 'latitud', 'longitud'),
        }),
        ('Gestor', {
            'fields': ('gestor', 'aviso_publicacion_enviado'),
        }),
        ('Contacto', {
            'fields': ('telefono', 'email', 'web', 'instagram_link', 'x_link'),
        }),
        ('Logo', {
            'fields': ('logo', 'logo_url'),
            'description': 'Sube un archivo o pon la dirección de una imagen, solo una de las dos cosas.',
        }),
    )

    def web_link(self, obj):
        return obj.web if obj.web else "-"
    web_link.short_description = "Web"

    def instagram_link_display(self, obj):
        return obj.instagram_link if obj.instagram_link else "-"
    instagram_link_display.short_description = "Instagram"

    def x_link_display(self, obj):
        return obj.x_link if obj.x_link else "-"
    x_link_display.short_description = "X (Twitter)"

    def display_logo_source(self, obj):
        if obj.logo:
            return "Archivo subido"
        elif obj.logo_url:
            return "Imagen de otra web"
        return "Sin logo"
    display_logo_source.short_description = "Logo"

    @admin.display(boolean=True, description="Verificado (cuota al día)")
    def verificado(self, obj):
        return obj.verificado

    @admin.display(boolean=True, description="Sale en la web")
    def visible(self, obj):
        return obj.puede_publicar_contenido

    # Con palabras: el icono de Django pondría una cruz roja cuando todo está bien.
    @admin.display(description="Falta revisar documentación", ordering='requiere_documentacion')
    def falta_documentacion(self, obj):
        return "Sí" if obj.requiere_documentacion else "No"

    @admin.display(description="Qué falta para salir en la web")
    def que_falta(self, obj):
        if obj.pk is None:
            return "-"
        return "; ".join(obj.motivos_no_visible) or "Nada: sale en la web"

    def save_model(self, request, obj, form, change):
        ya_salia = change and Lugar.objects.publicables().filter(pk=obj.pk).exists()
        super().save_model(request, obj, form, change)
        # Aprobado pero oculto: decir qué falta, para que no parezca que se ha publicado.
        if obj.estado_aprobacion == 'approved' and obj.motivos_no_visible:
            avisar_no_visible(self, request, obj)
        elif obj.puede_publicar_contenido and not ya_salia:
            # P. ej. al escribir el CIF que faltaba: tras «Guardar» se vuelve a la lista, sin el recuadro.
            self.message_user(request, f"«{obj.nombre}» ya sale en la web.", messages.SUCCESS)

    # --- Recuadro «cómo está y qué hacer» y botones para aprobar (situacion_admin.py) ---

    def _direccion(self, pagina, lugar):
        # Cada sección por tipo vuelve a la suya, no a la lista general.
        return reverse(f'admin:{self.opts.app_label}_{self.opts.model_name}_{pagina}', args=[lugar.pk])

    def _botones_aprobar(self, lugar):
        if lugar.estado_aprobacion == 'approved':
            return []
        aprobar = {'texto': APROBAR, 'enlace': self._direccion('aprobar', lugar)}
        if lugar.verificado:
            return [{**aprobar, 'principal': True}]  # la cuota ya está al día
        return [
            {'texto': APROBAR_CON_CUOTA, 'enlace': self._direccion('aprobar_con_cuota', lugar), 'principal': True},
            aprobar,
        ]

    def render_change_form(self, request, context, add=False, change=False, form_url='', obj=None):
        if change and obj is not None and not context.get('is_popup'):
            # De la base de datos: si el formulario tiene errores, `obj` lleva ya los cambios sin guardar.
            guardado = Lugar.objects.get(pk=obj.pk)
            puede_cambiar = self.has_change_permission(request, obj)
            context['situacion'] = {
                **situacion(guardado),
                'puede_cambiar': puede_cambiar,
                'botones': self._botones_aprobar(guardado) if puede_cambiar else [],
            }
        return super().render_change_form(request, context, add, change, form_url, obj)

    def get_urls(self):
        nombre = f'{self.opts.app_label}_{self.opts.model_name}'
        return [
            *self.urls_de_carga(),
            path('<path:object_id>/aprobar/', self.admin_site.admin_view(self.aprobar_view),
                 name=f'{nombre}_aprobar'),
            path('<path:object_id>/aprobar-con-cuota/', self.admin_site.admin_view(self.aprobar_view),
                 {'con_cuota': True}, name=f'{nombre}_aprobar_con_cuota'),
            *super().get_urls(),
        ]

    def aprobar_view(self, request, object_id, con_cuota=False):
        """Con GET solo explica qué va a pasar; con POST aprueba, por el guardado normal de Lugar."""
        lugar = self.get_object(request, unquote(object_id))
        if lugar is None:
            return self._get_obj_does_not_exist_redirect(request, self.opts, object_id)
        if not self.has_change_permission(request, lugar):
            raise PermissionDenied

        volver = self._direccion('change', lugar)
        if lugar.estado_aprobacion == 'approved':
            # Doble clic, u otra persona lo ha aprobado mientras tanto.
            self.message_user(request, f"«{lugar.nombre}» ya estaba aprobado. No se ha cambiado nada.", messages.INFO)
            return HttpResponseRedirect(volver)

        form = None
        if con_cuota:
            vigente = None if lugar.cuota_vencida else lugar.suscripcion_hasta
            form = CuotaForm(request.POST if request.method == 'POST' else None,
                             initial={'suscripcion_hasta': vigente})

        if request.method == 'POST' and (form is None or form.is_valid()):
            self._aprobar(request, lugar, con_cuota, form.cleaned_data['suscripcion_hasta'] if form else None)
            return HttpResponseRedirect(volver)

        return TemplateResponse(request, 'admin/lugares/lugar/aprobar.html', {
            **self.admin_site.each_context(request),
            'title': "Aprobar el lugar y marcar la cuota como pagada" if con_cuota else "Aprobar el lugar",
            'opts': self.opts,
            'lugar': lugar,
            'que_pasara': que_pasara(lugar, con_cuota),
            'form': form,
            'boton': APROBAR_CON_CUOTA if con_cuota else APROBAR,
            'volver': volver,
        })

    def _aprobar(self, request, lugar, con_cuota, hasta):
        ya_avisado = lugar.aviso_publicacion_enviado
        with transaction.atomic():
            # Solo estos campos: el gestor puede estar editando los demás a la vez.
            lugar.save(update_fields=aplicar_aprobacion(lugar, con_cuota, hasta))
            historial = "Lugar aprobado."
            if con_cuota:
                historial += f" Cuota pagada hasta el {hasta:%d/%m/%Y}." if hasta else " Cuota pagada, sin fecha de fin."
            self.log_change(request, lugar, historial)

        if lugar.motivos_no_visible:
            avisar_no_visible(self, request, lugar, prefijo="aprobado")
            return
        self.message_user(request, f"«{lugar.nombre}» aprobado: ya sale en la web.", messages.SUCCESS)
        if ya_avisado or not (lugar.gestor and lugar.gestor.email):
            return
        # El correo sale al terminar la transacción (signals.py), que solo anota la fecha si se ha enviado.
        if Lugar.objects.filter(pk=lugar.pk, aviso_publicacion_enviado__isnull=False).exists():
            self.message_user(request, f"Hemos avisado a su gestor en {lugar.gestor.email}.", messages.SUCCESS)
        else:
            self.message_user(
                request, f"No se ha podido enviar el correo a su gestor ({lugar.gestor.email}). Se intentará otra vez "
                         "la próxima vez que se guarde el lugar.", messages.WARNING)

# Formulario personalizado para DeporteAdmin (sin cambios)
class DeporteAdminForm(forms.ModelForm):
    class Meta:
        model = Deporte
        fields = '__all__'

    def clean(self):
        cleaned_data = super().clean()
        icon_image = cleaned_data.get('icon_image')
        icon_url = cleaned_data.get('icon_url')

        if not icon_image and not icon_url:
            raise forms.ValidationError(
                "Falta el icono del deporte: sube un archivo o pon la dirección de una imagen."
            )
        if icon_image and icon_url:
            raise forms.ValidationError(
                "Elige solo una opción para el icono: sube un archivo o pon la dirección de una imagen, no las dos cosas."
            )
        return cleaned_data

@admin.register(Deporte)
class DeporteAdmin(admin.ModelAdmin):
    form = DeporteAdminForm 
    list_display = ('nombre', 'display_icon_source',) 
    search_fields = sin_tildes('nombre')
    fields = ('nombre', 'icon_image', 'icon_url',) 

    def display_icon_source(self, obj):
        if obj.icon_image:
            return "Archivo subido"
        elif obj.icon_url:
            return "Imagen de otra web"
        return "Sin icono"
    display_icon_source.short_description = "Icono"


# Registra los demás modelos con sus administradores usando @admin.register() (sin cambios)
@admin.register(CategoriaEdad)
class CategoriaEdadAdmin(admin.ModelAdmin):
    list_display = ('nombre',)
    search_fields = sin_tildes('nombre')

@admin.register(Sexo) 
class SexoAdmin(admin.ModelAdmin):
    list_display = ('opcion',)
    search_fields = ('opcion',)

@admin.register(ComunidadAutonoma)
class ComunidadAutonomaAdmin(admin.ModelAdmin):
    list_display = ('nombre',)
    search_fields = sin_tildes('nombre')

@admin.register(Provincia)
class ProvinciaAdmin(SinBorrarDesdeLaCasilla, admin.ModelAdmin):
    list_display = ('nombre', 'comunidad_autonoma')
    list_filter = ('comunidad_autonoma',)
    search_fields = sin_tildes('nombre')

# --- NUEVO: Registrar TipoEvento y Evento (si quieres gestionarlos por separado también) ---
@admin.register(TipoEvento)
class TipoEventoAdmin(admin.ModelAdmin):
    list_display = ('nombre',)
    search_fields = sin_tildes('nombre')

@admin.register(Evento)
class EventoAdmin(SinBorrarDesdeLaCasilla, admin.ModelAdmin):
    list_display = ('titulo', 'lugar', 'tipo_evento', 'fecha_inicio', 'fecha_fin', 'precio', 'es_gratuito')
    list_filter = ('tipo_evento', 'lugar', 'fecha_inicio', 'fecha_fin')
    search_fields = sin_tildes('titulo', 'descripcion', 'lugar__nombre')
    date_hierarchy = 'fecha_inicio' # Permite navegar por fechas

@admin.register(TipoCompeticion)
class TipoCompeticionAdmin(admin.ModelAdmin):
    list_display = ('nombre',)
    search_fields = sin_tildes('nombre')

@admin.register(TipoServicioOferta)
class TipoServicioOfertaAdmin(admin.ModelAdmin):
    list_display = ('nombre',)
    search_fields = sin_tildes('nombre')


@admin.register(Servicio)
class ServicioAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'descripcion')
    search_fields = sin_tildes('nombre', 'descripcion')


@admin.register(SearchLog)
class SearchLogAdmin(admin.ModelAdmin):
    list_display = (
        'created_at',
        'query',
        'provincia',
        'deporte',
        'sexo',
        'categoria_edad',
        'tipo_competicion',
        'tipo_servicio_oferta',
        'tipo_lugar',
        'result_count',
    )
    list_filter = ('created_at', 'provincia', 'deporte', 'sexo', 'categoria_edad', 'tipo_competicion',
                   'tipo_servicio_oferta', 'tipo_lugar')
    search_fields = sin_tildes('query')
    date_hierarchy = 'created_at'

    # Es un registro (#60): se consulta y se puede borrar, pero no se crea ni se edita a mano.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(InteraccionLugar)
class InteraccionLugarAdmin(admin.ModelAdmin):
    """Contadores de visitas y clics por lugar y día (#46). Base del ranking (#55)."""
    list_display = ('dia', 'lugar', 'tipo', 'total')
    list_filter = ('tipo', 'dia')
    search_fields = sin_tildes('lugar__nombre')
    date_hierarchy = 'dia'
    list_select_related = ('lugar',)

    # Son contadores que suma la web: se consultan y se pueden borrar, no se crean ni se editan a mano.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


admin.site.unregister(Authenticator)


@admin.register(Authenticator)
class DobleFactorAdmin(admin.ModelAdmin):
    """Doble factor de cada cuenta (#68). Sustituye a la página de allauth, que enseña los secretos.

    Borrar las filas de una persona le restablece el 2FA: lo activará de nuevo al entrar.
    """
    list_display = ('cuenta', 'tipo', 'creado', 'ultimo_uso')
    list_filter = ('type',)
    fields = readonly_fields = list_display  # sin `data`, que guarda los secretos

    @admin.display(description="Cuenta", ordering='user')
    def cuenta(self, obj):
        return obj.user

    @admin.display(description="Tipo", ordering='type')
    def tipo(self, obj):
        return {
            Authenticator.Type.TOTP: "App del móvil",
            Authenticator.Type.RECOVERY_CODES: "Códigos de respaldo",
        }.get(obj.type, obj.get_type_display())

    @admin.display(description="Activado", ordering='created_at')
    def creado(self, obj):
        return obj.created_at

    @admin.display(description="Último uso", ordering='last_used_at', empty_value="Nunca")
    def ultimo_uso(self, obj):
        return obj.last_used_at

    # El modelo es de allauth y su nombre está en inglés: aquí se cambia el título de la página.
    def changelist_view(self, request, extra_context=None):
        return super().changelist_view(
            request, {'title': "Doble factor de cada cuenta", **(extra_context or {})})

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(CategoriaArticulo, EtiquetaArticulo)
class ClasificacionArticuloAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'articulos')
    search_fields = sin_tildes('nombre')

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(total=Count('articulos'))

    @admin.display(description="Artículos", ordering='total')
    def articulos(self, obj):
        return obj.total


class ArticuloForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Obligatoria aquí y no en el modelo: los artículos anteriores a las categorías no la tienen.
        if 'categoria' in self.fields:
            self.fields['categoria'].required = True


class TipoDeArticuloFilter(admin.SimpleListFilter):
    title = "tipo"
    parameter_name = 'tipo'

    def lookups(self, request, model_admin):
        return [('propio', "Propio"), ('externo', "Enlace externo")]

    def queryset(self, request, queryset):
        if self.value() == 'propio':
            return queryset.filter(url_externa='')
        if self.value() == 'externo':
            return queryset.exclude(url_externa='')
        return queryset


@admin.register(Articulo)
class ArticuloAdmin(SinBorrarDesdeLaCasilla, admin.ModelAdmin):
    """Artículos de la sección de noticias (#28): crear, editar, borrar y publicar.

    El público solo ve los publicados (la API usa `Articulo.objects.publicados()`).
    """
    form = ArticuloForm
    list_display = ('titulo', 'estado', 'tipo', 'categoria', 'fecha', 'actualizado')
    list_filter = ('estado', TipoDeArticuloFilter, 'categoria', 'fecha')
    list_select_related = ('categoria',)
    filter_horizontal = ('etiquetas',)
    search_fields = sin_tildes('titulo', 'resumen', 'contenido', 'fuente')
    date_hierarchy = 'fecha'
    ordering = ('-fecha', '-creado')
    readonly_fields = ('creado', 'actualizado')
    actions = ('publicar', 'pasar_a_borrador')
    fieldsets = (
        (None, {
            'fields': ('titulo', 'slug', 'resumen', 'categoria', 'etiquetas', 'imagen', 'autor', 'fecha', 'estado'),
            'description': "Solo los artículos en estado «Publicado» se ven en la web.",
        }),
        ("Artículo propio", {
            'fields': ('contenido',),
            'description': "Rellena esto si el artículo se lee dentro de Deporteca.",
        }),
        ("Enlace externo", {
            'fields': ('url_externa', 'fuente'),
            'description': "O esto, si el artículo está en otra web. Solo uno de los dos. "
                           "El resumen, con tus palabras: no copies el texto original.",
        }),
        ("Fechas", {
            'fields': ('creado', 'actualizado'),
            'classes': ('collapse',),
        }),
    )

    def get_changeform_initial_data(self, request):
        # Solo el nombre y los apellidos: el nombre de usuario no debe salir en la web.
        return {'autor': request.user.get_full_name(), **super().get_changeform_initial_data(request)}

    @admin.display(description="Tipo")
    def tipo(self, obj):
        return "Enlace externo" if obj.es_externo else "Propio"

    @admin.action(description="Publicar los artículos seleccionados")
    def publicar(self, request, queryset):
        cambiados = queryset.exclude(estado='publicado').update(estado='publicado')
        self.message_user(request, f"{cambiados} artículo(s) publicado(s).", messages.SUCCESS)

    @admin.action(description="Pasar a borrador (dejan de verse en la web)")
    def pasar_a_borrador(self, request, queryset):
        cambiados = queryset.exclude(estado='borrador').update(estado='borrador')
        self.message_user(request, f"{cambiados} artículo(s) pasado(s) a borrador.", messages.SUCCESS)


@admin.register(Contacto)
class ContactoAdmin(SinBorrarDesdeLaCasilla, admin.ModelAdmin):
    list_display = (
        'created_at',
        'tipo',
        'entidad',
        'name',
        'email',
        'tipo_lugar',
        'estado_solicitud',
        'lugar_vinculado',
        'presentacion_resumen',
    )
    list_filter = ('tipo', 'created_at', 'tipo_lugar', 'estado_solicitud', 'comunidad_autonoma', 'provincia')
    search_fields = sin_tildes('entidad', 'name', 'email', 'presentacion', 'subject', 'message', 'direccion', 'cif')
    readonly_fields = ('created_at', 'lugar_vinculado', 'estado_solicitud')
    actions = ('crear_lugar_pendiente', 'activar_lugar_vinculado')

    fieldsets = (
        ('Solicitud', {
            'fields': (
                'created_at',
                'tipo',
                'estado_solicitud',
                'lugar_vinculado',
                'entidad',
                'name',
                'email',
                'cif',
                'telefono',
                'presentacion',
                'subject',
                'message',
            )
        }),
        ('Tipo y ubicación', {
            'fields': (
                'tipo_lugar',
                'comunidad_autonoma',
                'provincia',
                'direccion',
                'latitud',
                'longitud',
            )
        }),
        ('Web y redes', {
            'fields': ('web', 'instagram_link', 'x_link')
        }),
    )

    def presentacion_resumen(self, obj):
        if not obj.presentacion:
            return '-'
        return obj.presentacion[:80] + ('...' if len(obj.presentacion) > 80 else '')

    presentacion_resumen.short_description = 'Presentación'

    @admin.action(description='Crear un lugar pendiente con cada solicitud seleccionada')
    def crear_lugar_pendiente(self, request, queryset):
        creados = 0
        omitidos = 0
        mensajes = 0

        for contacto in queryset:
            # Un mensaje de la página de contacto no es una entidad (#25).
            if contacto.tipo != 'alta':
                mensajes += 1
                continue
            if contacto.lugar_vinculado_id:
                omitidos += 1
                continue

            nombre_lugar = (contacto.entidad or '').strip() or f"Entidad {contacto.name}"
            lugar = Lugar.objects.create(
                nombre=nombre_lugar,
                cif=contacto.cif,
                estado_aprobacion='pending',
                suscripcion_activa=False,
                descripcion=contacto.presentacion or contacto.message,
                direccion=contacto.direccion,
                comunidad_autonoma=contacto.comunidad_autonoma,
                provincia=contacto.provincia,
                latitud=contacto.latitud,
                longitud=contacto.longitud,
                telefono=contacto.telefono,
                email=contacto.email,
                web=contacto.web,
                instagram_link=contacto.instagram_link,
                x_link=contacto.x_link,
                tipo=contacto.tipo_lugar or 'otro',
            )

            contacto.lugar_vinculado = lugar
            contacto.estado_solicitud = 'converted'
            contacto.save(update_fields=['lugar_vinculado', 'estado_solicitud'])
            creados += 1

        if creados:
            self.message_user(request, f"{creados} solicitud(es) convertidas en lugar pendiente.", level=messages.SUCCESS)
        if omitidos:
            self.message_user(request, f"{omitidos} solicitud(es) ya estaban vinculadas a un lugar.", level=messages.WARNING)
        if mensajes:
            self.message_user(request, f"{mensajes} omitido(s): son mensajes de contacto, no solicitudes de alta.", level=messages.WARNING)

    @admin.action(description='Aprobar el lugar de cada solicitud seleccionada')
    def activar_lugar_vinculado(self, request, queryset):
        activados = 0
        sin_lugar = 0
        ocultos = []

        for contacto in queryset:
            if not contacto.lugar_vinculado_id:
                sin_lugar += 1
                continue

            lugar = contacto.lugar_vinculado
            lugar.estado_aprobacion = 'approved'
            lugar.save(update_fields=['estado_aprobacion'])
            contacto.estado_solicitud = 'activated'
            contacto.save(update_fields=['estado_solicitud'])
            activados += 1
            if lugar.motivos_no_visible:
                ocultos.append(lugar)

        visibles = activados - len(ocultos)
        if visibles:
            self.message_user(request, f"{visibles} lugar(es) aprobado(s): ya salen en la web.", level=messages.SUCCESS)
        for lugar in ocultos:
            avisar_no_visible(self, request, lugar, prefijo="aprobado")
        if sin_lugar:
            self.message_user(request, f"{sin_lugar} solicitud(es) todavía no tienen un lugar creado.", level=messages.WARNING)


@admin.register(Sugerencia)
class SugerenciaAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'name', 'address')
    list_filter = ('created_at',)
    search_fields = sin_tildes('name', 'address', 'description')


class LugarTipoAdmin(LugarAdmin):
    tipo_fijo = None

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if self.tipo_fijo:
            qs = qs.filter(tipo=self.tipo_fijo)
        return qs

    # El tipo lo pone la sección: no se ofrece una casilla que al guardar se desharía en silencio.
    # Para cambiarlo está «Lugares deportivos».
    def get_fieldsets(self, request, obj=None):
        grupos = super().get_fieldsets(request, obj)
        if obj is not None:
            return grupos
        return [(nombre, {**grupo, 'fields': tuple(c for c in grupo['fields'] if c != 'tipo')})
                for nombre, grupo in grupos]

    def get_readonly_fields(self, request, obj=None):
        return (*super().get_readonly_fields(request, obj), 'tipo')

    def save_model(self, request, obj, form, change):
        if self.tipo_fijo:
            obj.tipo = self.tipo_fijo
        super().save_model(request, obj, form, change)


@admin.register(LugarClubAsociacion)
class LugarClubAsociacionAdmin(LugarTipoAdmin):
    tipo_fijo = 'club_asociacion'


@admin.register(LugarGimnasio)
class LugarGimnasioAdmin(LugarTipoAdmin):
    tipo_fijo = 'gimnasio'


@admin.register(LugarPiscina)
class LugarPiscinaAdmin(LugarTipoAdmin):
    tipo_fijo = 'piscina'


@admin.register(LugarCentroDeportivo)
class LugarCentroDeportivoAdmin(LugarTipoAdmin):
    tipo_fijo = 'centro'


@admin.register(LugarOtro)
class LugarOtroAdmin(LugarTipoAdmin):
    tipo_fijo = 'otro'


class LugarCreadoFilter(admin.SimpleListFilter):
    title = "lugar creado"
    parameter_name = 'lugar_creado'

    def lookups(self, request, model_admin):
        return [('si', "Sí"), ('no', "Todavía no")]

    def queryset(self, request, queryset):
        if self.value() in ('si', 'no'):
            return queryset.filter(lugar_vinculado__isnull=self.value() == 'no')
        return queryset


@admin.register(ContactoPendiente)
class ContactoPendienteAdmin(ContactoAdmin):
    list_filter = (LugarCreadoFilter, *ContactoAdmin.list_filter)

    def get_queryset(self, request):
        return super().get_queryset(request).filter(tipo='alta', estado_solicitud='pending')

    def changelist_view(self, request, extra_context=None):
        total = self.get_queryset(request).count()
        if total:
            self.message_user(request, f"Tienes {total} solicitud(es) pendiente(s) de revisar.", level=messages.WARNING)
        return super().changelist_view(request, extra_context=extra_context)


_original_index = admin.site.index


def _portada_con_tareas(request, extra_context=None):
    """La portada empieza por lo que hay que hacer hoy (templates/admin/index.html)."""
    return _original_index(request, {**tareas_de_hoy(request), **(extra_context or {})})


admin.site.index = _portada_con_tareas


# --- Nombre del panel y orden del menú: primero el trabajo de cada día ---
admin.site.site_header = "Administración de Deporteca"
admin.site.site_title = "Deporteca"
admin.site.index_title = "Inicio"

# Modelos de otras apps cuyo nombre está en inglés o no se entiende en el menú.
NOMBRES_EN_EL_MENU = {
    'auth.Group': "Grupos de permisos",
    'account.EmailAddress': "Correos de las cuentas",
    'mfa.Authenticator': "Doble factor (2FA)",
}
GRUPOS_DEL_MENU = [
    ("Día a día", [
        'lugares.ContactoPendiente', 'lugares.Lugar', 'lugares.Contacto', 'lugares.Sugerencia',
        # Los mismos lugares, separados por tipo.
        'lugares.LugarClubAsociacion', 'lugares.LugarGimnasio', 'lugares.LugarPiscina',
        'lugares.LugarCentroDeportivo', 'lugares.LugarOtro',
    ]),
    ("Contenido de la web", [
        'lugares.Articulo', 'lugares.CategoriaArticulo', 'lugares.EtiquetaArticulo', 'lugares.Evento',
    ]),
    ("Cuentas y acceso", ['auth.User', 'account.EmailAddress', 'mfa.Authenticator', 'auth.Group']),
    ("Catálogos", [
        'lugares.Deporte', 'lugares.Sexo', 'lugares.CategoriaEdad', 'lugares.TipoCompeticion',
        'lugares.TipoServicioOferta', 'lugares.Servicio', 'lugares.TipoEvento',
        'lugares.ComunidadAutonoma', 'lugares.Provincia',
    ]),
    ("Registros", ['lugares.InteraccionLugar', 'lugares.SearchLog']),
]

_original_get_app_list = admin.site.get_app_list


def _menu_por_grupos(request, app_label=None):
    """El menú y la portada, agrupados por tarea. Parte de la lista de Django, que ya respeta los permisos.

    Un modelo que no esté en GRUPOS_DEL_MENU sigue saliendo, al final y con el nombre de su app.
    """
    apps = _original_get_app_list(request, app_label)
    if app_label:
        return apps  # página de una sola app (/admin/lugares/)

    modelos = {modelo['model']._meta.label: modelo for app in apps for modelo in app['models']}
    for etiqueta, nombre in NOMBRES_EN_EL_MENU.items():
        if etiqueta in modelos:
            modelos[etiqueta]['name'] = nombre

    grupos = []
    for numero, (nombre, etiquetas) in enumerate(GRUPOS_DEL_MENU, start=1):
        del_grupo = [modelos.pop(etiqueta) for etiqueta in etiquetas if etiqueta in modelos]
        if del_grupo:
            # Sin app_url: un grupo no tiene página propia (ver templates/admin/app_list.html).
            grupos.append({'name': nombre, 'app_label': f'grupo-{numero}', 'app_url': '',
                           'has_module_perms': True, 'models': del_grupo})
    for app in apps:
        resto = [modelo for modelo in app['models'] if modelo['model']._meta.label in modelos]
        if resto:
            grupos.append({**app, 'models': resto})
    return grupos


admin.site.get_app_list = _menu_por_grupos