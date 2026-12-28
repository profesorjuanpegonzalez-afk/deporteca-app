import datetime
from urllib.parse import urlsplit

from django.db import IntegrityError, models, transaction # pyright: ignore[reportMissingModuleSource]
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import Case, Count, F, Q, Sum, Value, When
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.text import slugify
from geopy.exc import GeocoderTimedOut, GeocoderServiceError # pyright: ignore[reportMissingImports]

from .geocodificacion import crear_geocodificador

TIPO_LUGAR_CHOICES = [
    ('gimnasio', 'Gimnasio'),
    ('piscina', 'Piscina'),
    ('centro', 'Centro deportivo'),
    ('club_asociacion', 'Club / asociación'),
    ('otro', 'Otro'),
]

class ComunidadAutonoma(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    def __str__(self): return self.nombre
    class Meta:
        verbose_name = "Comunidad autónoma"
        verbose_name_plural = "Comunidades autónomas"
        ordering = ['nombre']

class Provincia(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    comunidad_autonoma = models.ForeignKey(ComunidadAutonoma, on_delete=models.CASCADE, related_name='provincias',
                                           verbose_name="Comunidad autónoma")
    def __str__(self): return self.nombre
    class Meta:
        verbose_name = "Provincia"
        verbose_name_plural = "Provincias"
        ordering = ['nombre']
        unique_together = ('nombre', 'comunidad_autonoma')

class Deporte(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    icon_image = models.ImageField(
        upload_to='images/sport_icons/',
        blank=True,
        null=True,
        verbose_name="Icono (archivo)",
        help_text="Imagen que acompaña al deporte. Sube un archivo o pon una dirección, solo una de las dos."
    )
    icon_url = models.URLField(
        max_length=200,
        blank=True,
        null=True,
        verbose_name="Icono (dirección de una imagen en otra web)",
        help_text="Empieza por https://"
    )
    def __str__(self): return self.nombre
    class Meta:
        verbose_name = "Deporte"
        verbose_name_plural = "Deportes"
        ordering = ['nombre']

class Sexo(models.Model):
    opcion = models.CharField(max_length=50, unique=True, verbose_name="Opción")
    def __str__(self): return self.opcion
    class Meta:
        verbose_name = "Sexo"
        verbose_name_plural = "Sexos"
        ordering = ['opcion']

class CategoriaEdad(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    def __str__(self): return self.nombre
    class Meta:
        verbose_name = "Categoría de edad"
        verbose_name_plural = "Categorías de edad"
        ordering = ['nombre']

class TipoCompeticion(models.Model):
    nombre = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.nombre

    class Meta:
        verbose_name = "Tipo de competición"
        verbose_name_plural = "Tipos de competición"
        ordering = ['nombre']

class TipoServicioOferta(models.Model):
    nombre = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.nombre

    class Meta:
        verbose_name = "Tipo de servicio deportivo"
        verbose_name_plural = "Tipos de servicio deportivo"
        ordering = ['nombre']

class OfertaDeportiva(models.Model):
    lugar = models.ForeignKey('Lugar', on_delete=models.CASCADE, related_name='ofertas_deportivas')
    deporte = models.ForeignKey(Deporte, on_delete=models.CASCADE, related_name='ofertas_asociadas')
    sexo_permitido = models.ForeignKey(Sexo, on_delete=models.PROTECT, related_name='ofertas_por_sexo', null=True, blank=True,
                                       verbose_name="Sexo")
    categoria_edad = models.ForeignKey(CategoriaEdad, on_delete=models.PROTECT, related_name='ofertas_por_categoria', null=True, blank=True,
                                       verbose_name="Categoría de edad")
    tipo_competicion = models.ForeignKey(TipoCompeticion, on_delete=models.PROTECT, related_name='ofertas', null=True, blank=True,
                                         verbose_name="Tipo de competición")
    tipo_servicio = models.ForeignKey(TipoServicioOferta, on_delete=models.PROTECT, related_name='ofertas', null=True, blank=True,
                                      verbose_name="Tipo de servicio")
    activa = models.BooleanField(default=True, help_text="Desmárcala para dejar de mostrar la oferta sin borrarla.")

    def __str__(self):
        sexo = self.sexo_permitido.opcion if self.sexo_permitido else "Sin sexo"
        categoria = self.categoria_edad.nombre if self.categoria_edad else "Sin categoría"
        competicion = self.tipo_competicion.nombre if self.tipo_competicion else "Sin competición"
        servicio = self.tipo_servicio.nombre if self.tipo_servicio else "Sin servicio"
        return f"{self.lugar.nombre} - {self.deporte.nombre} - {sexo} - {categoria} - {competicion} - {servicio}"

    # Se pueden preparar ofertas aunque el lugar aún no sea publicable (#72):
    # la API pública solo las muestra cuando el lugar es publicable.
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = "Oferta deportiva"
        verbose_name_plural = "Ofertas deportivas"
        unique_together = (
            'lugar',
            'deporte',
            'sexo_permitido',
            'categoria_edad',
            'tipo_competicion',
            'tipo_servicio',
        )

class TipoEvento(models.Model):
    nombre = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.nombre

    class Meta:
        verbose_name = "Tipo de evento"
        verbose_name_plural = "Tipos de evento"
        ordering = ['nombre']

class EventoQuerySet(models.QuerySet):
    def vigentes(self):
        """Los que no han terminado: lo que ve el público.

        Sin fecha de fin, un evento dura hasta que acaba el día en que empieza (hora de España).
        Sin ninguna fecha, no termina nunca.
        """
        ahora = timezone.now()
        hoy = timezone.localtime(ahora).replace(hour=0, minute=0, second=0, microsecond=0)
        return self.filter(
            Q(fecha_fin__gte=ahora)
            | Q(fecha_fin__isnull=True, fecha_inicio__isnull=True)
            | Q(fecha_fin__isnull=True, fecha_inicio__gte=hoy)
        )


class Evento(models.Model):
    lugar = models.ForeignKey('Lugar', on_delete=models.CASCADE, related_name='eventos')
    tipo_evento = models.ForeignKey(TipoEvento, on_delete=models.SET_NULL, null=True, blank=True, related_name='eventos_por_tipo',
                                    verbose_name="Tipo de evento")
    titulo = models.CharField(max_length=200, verbose_name="Título")
    link_noticia = models.URLField(max_length=200, blank=True, null=True, verbose_name="Enlace a la noticia")
    descripcion = models.TextField(max_length=140, blank=True, null=True, verbose_name="Descripción",
                                   help_text="Máximo 140 caracteres.")

    # Campos de fecha y hora para los eventos
    fecha_inicio = models.DateTimeField(blank=True, null=True, verbose_name="Empieza")
    fecha_fin = models.DateTimeField(blank=True, null=True, verbose_name="Termina")
    precio = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Precio (€)")
    es_gratuito = models.BooleanField(default=True, verbose_name="Es gratuito")

    objects = EventoQuerySet.as_manager()

    def __str__(self):
        return f"{self.titulo} ({self.lugar.nombre})"

    # Igual que las ofertas: se pueden preparar antes de que el lugar sea publicable (#72).
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = "Evento"
        verbose_name_plural = "Eventos"
        ordering = ['-fecha_inicio', 'titulo']

class Servicio(models.Model):
    """
    Representa un servicio que puede ofrecer un lugar deportivo (ej. 'Vestuarios', 'Parking').
    """
    nombre = models.CharField(max_length=100, unique=True)
    descripcion = models.TextField(blank=True, null=True, verbose_name="Descripción")

    class Meta:
        verbose_name = "Servicio de la instalación"
        verbose_name_plural = "Servicios de la instalación"
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

class Contacto(models.Model):
    """
    Mensajes de los formularios públicos: solicitudes de alta de entidades y
    mensajes de la página de contacto. `tipo` los distingue (#25).
    """
    TIPO_CHOICES = [
        ('alta', 'Solicitud de alta'),
        ('consulta', 'Mensaje de contacto'),
    ]
    ESTADO_SOLICITUD_CHOICES = [
        ('pending', 'Pendiente'),
        ('converted', 'Convertida en lugar pendiente'),
        ('activated', 'Lugar activado'),
        ('rejected', 'Rechazada'),
    ]

    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES, default='alta')
    name = models.CharField(max_length=100, verbose_name="Nombre de quien escribe")
    email = models.EmailField(verbose_name="Correo")
    entidad = models.CharField(max_length=200, blank=True, null=True, verbose_name="Nombre del lugar")
    cif = models.CharField(max_length=20, blank=True, null=True, verbose_name="CIF / NIF")
    telefono = models.CharField(max_length=30, blank=True, null=True, verbose_name="Teléfono")
    web = models.URLField(max_length=200, blank=True, null=True, verbose_name="Página web")
    instagram_link = models.URLField(max_length=200, blank=True, null=True, verbose_name="Instagram")
    x_link = models.URLField(max_length=200, blank=True, null=True, verbose_name="X (Twitter)")
    tipo_lugar = models.CharField(max_length=50, choices=TIPO_LUGAR_CHOICES, default='otro', verbose_name="Tipo de lugar")
    comunidad_autonoma = models.ForeignKey(ComunidadAutonoma, on_delete=models.SET_NULL, null=True, blank=True,
                                           verbose_name="Comunidad autónoma")
    provincia = models.ForeignKey(Provincia, on_delete=models.SET_NULL, null=True, blank=True)
    direccion = models.CharField(max_length=300, blank=True, null=True, verbose_name="Dirección")
    latitud = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    longitud = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    presentacion = models.CharField(max_length=200, blank=True, null=True, verbose_name="Presentación")
    subject = models.CharField(max_length=200, verbose_name="Asunto")
    message = models.TextField(verbose_name="Mensaje")
    estado_solicitud = models.CharField(
        max_length=20, choices=ESTADO_SOLICITUD_CHOICES, default='pending', verbose_name="Estado de la solicitud",
        help_text="Solo cuenta en las solicitudes de alta. Cambia solo al aprobar o rechazar el lugar.",
    )
    lugar_vinculado = models.ForeignKey('Lugar', on_delete=models.SET_NULL, null=True, blank=True, related_name='solicitudes_contacto',
                                        verbose_name="Lugar de esta solicitud")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Recibido")

    class Meta:
        verbose_name = "Mensaje o solicitud"
        verbose_name_plural = "Mensajes y solicitudes"
        ordering = ['-created_at']

    def __str__(self):
        return f"Mensaje de {self.name} - {self.subject}"

class Sugerencia(models.Model):
    """
    Modelo para almacenar sugerencias de nuevos lugares deportivos.
    """
    name = models.CharField(max_length=200, verbose_name="Nombre del lugar")
    address = models.CharField(max_length=300, verbose_name="Dirección")
    description = models.TextField(blank=True, null=True, verbose_name="Descripción")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Recibida")

    class Meta:
        verbose_name = "Sugerencia de lugar"
        verbose_name_plural = "Sugerencias de lugares"
        ordering = ['-created_at']

    def __str__(self):
        return f"Sugerencia: {self.name} ({self.address})"

def mostrar_no_verificados():
    """Interruptor DEPORTECA_MOSTRAR_NO_VERIFICADOS (#36): ¿salen en el mapa los lugares sin cuota?"""
    return getattr(settings, 'DEPORTECA_MOSTRAR_NO_VERIFICADOS', False)


class LugarQuerySet(models.QuerySet):
    """Reglas de visibilidad como filtros de base de datos (las mismas que las propiedades de Lugar)."""

    def _q_verificado(self):
        return Q(suscripcion_activa=True) & (
            Q(suscripcion_hasta__isnull=True) | Q(suscripcion_hasta__gte=timezone.localdate())
        )

    def activos(self):
        return self.filter(estado_aprobacion='approved', requiere_documentacion=False)

    def verificados(self):
        return self.filter(self._q_verificado())

    def publicables(self):
        """Lo que ve el público. Misma regla que Lugar.puede_publicar_contenido."""
        qs = self.activos()
        if mostrar_no_verificados():
            return qs
        return qs.verificados().exclude(cif__isnull=True).exclude(cif='')

    # --- Lo que el personal tiene que mirar (portada del admin y filtro «situación») ---

    def aprobados_ocultos(self):
        """Aprobados que el público no ve. El porqué de cada uno está en Lugar.motivos_no_visible."""
        return self.filter(estado_aprobacion='approved').exclude(pk__in=Lugar.objects.publicables().values('pk'))

    def _en_marcha(self):
        # En un lugar rechazado o inactivo no hay nada que renovar ni que comprobar.
        return self.filter(estado_aprobacion__in=['pending', 'approved'])

    def cuota_por_renovar(self, dias=30):
        """Cuota marcada como pagada que ya venció o termina en los próximos `dias`."""
        limite = timezone.localdate() + datetime.timedelta(days=dias)
        return self._en_marcha().filter(suscripcion_activa=True, suscripcion_hasta__lte=limite)

    def documentacion_por_revisar(self):
        return self._en_marcha().filter(requiere_documentacion=True)

    def con_verificado(self):
        """Añade `es_verificado` (1/0) para ordenar: los verificados primero (#39)."""
        return self.annotate(es_verificado=Case(
            When(self._q_verificado(), then=Value(1)),
            default=Value(0),
            output_field=models.IntegerField(),
        ))


class Lugar(models.Model):
    ESTADO_APROBACION_CHOICES = [
        ('pending', 'Pendiente de revisión'),
        ('approved', 'Aprobado'),
        ('rejected', 'Rechazado'),
        ('inactive', 'Inactivo'),
    ]

    nombre = models.CharField(max_length=200)
    # Se mantiene nullable para no romper datos históricos; el flujo de alta lo exige obligatoriamente.
    cif = models.CharField(max_length=20, blank=True, null=True, db_index=True, verbose_name="CIF / NIF")
    estado_aprobacion = models.CharField(
        max_length=20, choices=ESTADO_APROBACION_CHOICES, default='pending', verbose_name="Aprobación",
        help_text="Solo los lugares aprobados pueden salir en la web. Aprobar un lugar no marca su cuota: son dos "
                  "pasos. «Inactivo» lo quita de la web sin borrarlo.",
    )
    suscripcion_activa = models.BooleanField(
        default=False, verbose_name="Cuota pagada",
        help_text="Márcala cuando llegue el pago. Con la cuota al día, el lugar sale como «Verificado» y enseña su "
                  "teléfono, correo y web.",
    )
    # Estos dos se calculan en save(); a mano solo se marca documentacion_revisada.
    requiere_documentacion = models.BooleanField(
        default=False, verbose_name="Falta revisar documentación",
        help_text="Se marca sola si otro lugar tiene el mismo nombre o CIF. Mientras siga así, este no sale en la web.",
    )
    motivo_documentacion = models.CharField(max_length=255, blank=True, null=True, verbose_name="Motivo")
    documentacion_revisada = models.BooleanField(
        default=False,
        verbose_name="Documentación revisada",
        help_text="Márcala cuando hayas visto los documentos de la entidad: aunque otra tenga el mismo nombre "
                  "o CIF, este lugar deja de estar bloqueado. Se desmarca sola si cambian el nombre o el CIF.",
    )
    descripcion = models.TextField(blank=True, null=True, verbose_name="Descripción")
    direccion = models.CharField(
        max_length=255, blank=True, null=True, verbose_name="Dirección",
        help_text="Al guardar, si la latitud y la longitud están vacías, se buscan solas con esta dirección. "
                  "Si cambias la dirección, bórralas para que se busquen de nuevo.",
    )

    comunidad_autonoma = models.ForeignKey(
        ComunidadAutonoma,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lugares_por_comunidad',
        verbose_name="Comunidad autónoma",
    )
    provincia = models.ForeignKey(
        Provincia,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lugares_por_provincia'
    )
    latitud = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    longitud = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)

    telefono = models.CharField(max_length=20, blank=True, null=True, verbose_name="Teléfono")
    web = models.URLField(max_length=200, blank=True, null=True, verbose_name="Página web")
    instagram_link = models.URLField(max_length=200, blank=True, null=True, verbose_name="Enlace a Instagram")
    x_link = models.URLField(max_length=200, blank=True, null=True, verbose_name="Enlace a X (Twitter)")

    email = models.EmailField(blank=True, null=True, verbose_name="Correo")
    logo = models.ImageField(upload_to='images/logos/', blank=True, null=True, verbose_name="Logo (archivo)")
    logo_url = models.URLField(max_length=200, blank=True, null=True,
                               verbose_name="Logo (dirección de una imagen en otra web)")

    servicios = models.ManyToManyField(Servicio, related_name='lugares', blank=True)

    TIPO_CHOICES = TIPO_LUGAR_CHOICES
    tipo = models.CharField(max_length=50, choices=TIPO_LUGAR_CHOICES, default='otro', verbose_name="Tipo de lugar")
    accesible = models.BooleanField(default=False, verbose_name="Instalaciones accesibles")

    # Cuenta que mantiene la ficha desde «Mi espacio» (#72). Un gestor puede tener varios lugares.
    gestor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lugares_gestionados',
        help_text="Cuenta que puede editar la ficha y las ofertas desde «Mi espacio», en la web. "
                  "Se busca por su correo.",
    )

    suscripcion_hasta = models.DateField(
        null=True,
        blank=True,
        verbose_name="Cuota pagada hasta",
        help_text="Último día cubierto por la cuota. Vacío = sin fecha de fin. "
                  "Pasada la fecha, el lugar deja de estar verificado aunque «Cuota pagada» siga marcada.",
    )

    # Lo pone signals.py al enviar el correo; impide que se envíe dos veces.
    aviso_publicacion_enviado = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
        verbose_name="Aviso de publicación enviado",
        help_text="Cuándo se avisó por correo al gestor de que el lugar ya sale en la web. Se envía una sola vez. "
                  "En los lugares que ya eran visibles al añadir este aviso, es la fecha de ese cambio.",
    )

    objects = LugarQuerySet.as_manager()

    @property
    def activo(self):
        """Aprobado por administración y sin documentación pendiente (#36)."""
        return self.estado_aprobacion == 'approved' and not self.requiere_documentacion

    @property
    def cuota_vencida(self):
        return self.suscripcion_hasta is not None and self.suscripcion_hasta < timezone.localdate()

    @property
    def verificado(self):
        """Cuota pagada y sin vencer (#37): borde verde, contacto directo y primero en los resultados."""
        return self.suscripcion_activa and not self.cuota_vencida

    @property
    def puede_publicar_contenido(self):
        """Sale en el mapa y la búsqueda. Misma regla que LugarQuerySet.publicables()."""
        if mostrar_no_verificados():
            return self.activo
        return self.activo and bool(self.cif) and self.verificado

    def _motivo_cuota(self):
        if not self.suscripcion_activa:
            return "falta la cuota"
        if self.cuota_vencida:
            return f"la cuota venció el {self.suscripcion_hasta:%d/%m/%Y}"
        return None

    @property
    def motivos_no_visible(self):
        """Lo que falta para que el lugar salga en el mapa y la búsqueda (texto para el admin).

        Lista vacía = visible. Misma regla que puede_publicar_contenido.
        """
        motivos = []
        if self.estado_aprobacion != 'approved':
            motivos.append({
                'rejected': "está rechazado",
                'inactive': "está inactivo",
            }.get(self.estado_aprobacion, "falta aprobarlo"))
        if not mostrar_no_verificados():
            if not self.cif:
                motivos.append("falta el CIF / NIF")
            motivo_cuota = self._motivo_cuota()
            if motivo_cuota:
                motivos.append(motivo_cuota)
        if self.requiere_documentacion:
            motivos.append(f"documentación pendiente ({self.motivo_documentacion or 'sin motivo'})")
        return motivos

    @property
    def avisos_publicacion(self):
        """Lo mismo, contado al gestor: qué falta y quién lo hace (casi todo lo hace el equipo)."""
        avisos = []
        if self.estado_aprobacion == 'pending':
            avisos.append("El equipo de Deporteca está revisando tu lugar. No tienes que hacer nada.")
        elif self.estado_aprobacion == 'rejected':
            avisos.append("El equipo de Deporteca no ha aprobado tu lugar. Escríbenos desde Contacto para saber por qué.")
        elif self.estado_aprobacion == 'inactive':
            avisos.append("Tu lugar está inactivo. Si quieres que vuelva a salir, escríbenos desde Contacto.")
        if not mostrar_no_verificados():
            if not self.cif:
                avisos.append("Falta el CIF o NIF. Lo añade el equipo de Deporteca: envíanoslo desde Contacto.")
            if not self.suscripcion_activa:
                avisos.append("Falta la cuota. La marca el equipo de Deporteca cuando recibe el pago: te diremos cómo pagarla.")
            elif self.cuota_vencida:
                avisos.append(f"Tu cuota venció el {self.suscripcion_hasta:%d/%m/%Y}. Para renovarla, escríbenos desde Contacto.")
        if self.requiere_documentacion:
            avisos.append("Otro lugar tiene el mismo nombre o CIF que el tuyo y tenemos que comprobarlo. "
                          "Escríbenos desde Contacto y te diremos qué documento enviar.")
        return avisos

    def _calcular_motivos_documentacion(self, nombre, cif):
        motivos = []
        if nombre and Lugar.objects.filter(nombre__iexact=nombre).exclude(pk=self.pk).exists():
            motivos.append("Existe otra entidad con el mismo nombre. Se requiere documento acreditativo.")
        if cif and Lugar.objects.filter(cif__iexact=cif).exclude(pk=self.pk).exists():
            motivos.append("Existe otra entidad con el mismo CIF. Se requiere documento acreditativo.")
        return motivos

    def _actualizar_documentacion(self, update_fields=None):
        """Recalcula si hace falta documentación, con los datos que quedarán en la base de datos.

        Con `update_fields`, los campos que no se guardan cuentan con su valor guardado, no con el
        que tenga este objeto en memoria, que puede ser antiguo.
        """
        campos = ('nombre', 'cif', 'documentacion_revisada')
        guardado = Lugar.objects.filter(pk=self.pk).values(
            *campos, 'aviso_publicacion_enviado').first() if self.pk else None
        if guardado and guardado['aviso_publicacion_enviado']:
            # El aviso se anota aparte, después de guardar: este objeto puede no saberlo y lo borraría.
            self.aviso_publicacion_enviado = guardado['aviso_publicacion_enviado']
        datos = {
            campo: guardado[campo] if guardado and update_fields is not None and campo not in update_fields
            else getattr(self, campo)
            for campo in campos
        }

        # La revisión valía para el nombre y el CIF que vio el personal. Si se marca en el mismo
        # guardado que los cambia, es una revisión de los datos nuevos y se respeta.
        if guardado and guardado['documentacion_revisada'] and any(
            (guardado[campo] or '').lower() != (datos[campo] or '').lower() for campo in ('nombre', 'cif')
        ):
            datos['documentacion_revisada'] = False

        motivos = [] if datos['documentacion_revisada'] else self._calcular_motivos_documentacion(
            datos['nombre'], datos['cif'])
        self.documentacion_revisada = datos['documentacion_revisada']
        self.requiere_documentacion = bool(motivos)
        self.motivo_documentacion = " | ".join(motivos)

    def save(self, *args, geocodificar=True, **kwargs):
        # geocodificar=False: la carga de una lista busca las direcciones después, por tandas (#64).
        update_fields = kwargs.get('update_fields')
        if update_fields is not None and not update_fields:
            return super().save(*args, **kwargs)  # lista vacía: Django no guarda nada

        if geocodificar and self.direccion and (self.latitud is None or self.longitud is None):
            geolocator = crear_geocodificador()
            try:
                location = geolocator.geocode(self.direccion, timeout=5)
                if location:
                    self.latitud = round(location.latitude, 6)
                    self.longitud = round(location.longitude, 6)
                    if update_fields is not None:
                        update_fields = {*update_fields, 'latitud', 'longitud'}
            except (GeocoderTimedOut, GeocoderServiceError, ValueError, TypeError):
                # Si falla la geocodificación no se bloquea el guardado.
                pass

        self._actualizar_documentacion(update_fields)
        if update_fields is not None:
            # Lo calculado aquí se guarda siempre, aunque quien llama solo pida otros campos.
            kwargs['update_fields'] = {
                *update_fields, 'documentacion_revisada', 'requiere_documentacion', 'motivo_documentacion'}
        super().save(*args, **kwargs)
        self._cerrar_solicitudes_de_alta()

    def _cerrar_solicitudes_de_alta(self):
        """Al aprobar o rechazar el lugar, su solicitud de alta deja de contar como pendiente (#33).

        Así «Solicitudes pendientes», en el admin, no se queda con altas ya revisadas,
        se apruebe el lugar desde su ficha o desde la acción de las solicitudes.
        """
        nuevo_estado = {'approved': 'activated', 'rejected': 'rejected'}.get(self.estado_aprobacion)
        if nuevo_estado:
            self.solicitudes_contacto.filter(
                tipo='alta', estado_solicitud__in=['pending', 'converted'],
            ).update(estado_solicitud=nuevo_estado)

    def __str__(self):
        return self.nombre

    class Meta:
        verbose_name = "Lugar deportivo"
        verbose_name_plural = "Lugares deportivos"
        ordering = ['nombre']


class SearchLogQuerySet(models.QuerySet):
    """Consultas agregadas sobre las búsquedas guardadas (#60), para las estadísticas y el ranking (#55).

    `DIMENSIONES` son los filtros por los que se puede filtrar y agrupar: nombre público → campo
    del modelo y, para las claves foráneas, el campo con el nombre legible del catálogo.
    """
    DIMENSIONES = {
        'provincia': ('provincia', 'nombre'),
        'comunidad_autonoma': ('comunidad_autonoma', 'nombre'),
        'deporte': ('deporte', 'nombre'),
        'tipo_lugar': ('tipo_lugar', None),
        'tipo_servicio': ('tipo_servicio_oferta', 'nombre'),
        'genero': ('sexo', 'opcion'),
        'categoria_edad': ('categoria_edad', 'nombre'),
        'tipo_competicion': ('tipo_competicion', 'nombre'),
    }

    def filtrar(self, desde=None, hasta=None, **valores):
        """Filtra por cualquier combinación de dimensiones (id del catálogo o clave del tipo de lugar)
        y por un intervalo de fechas (ambos extremos incluidos). Las dimensiones a None no recortan."""
        qs = self
        for dimension, valor in valores.items():
            if dimension not in self.DIMENSIONES:
                raise ValueError(f'Dimensión desconocida: {dimension}')
            if valor in (None, ''):
                continue
            campo, nombre = self.DIMENSIONES[dimension]
            qs = qs.filter(**{f'{campo}_id' if nombre else campo: valor})
        if desde:
            qs = qs.filter(created_at__date__gte=desde)
        if hasta:
            qs = qs.filter(created_at__date__lte=hasta)
        return qs

    def agrupar(self, *dimensiones):
        """Número de búsquedas por cada combinación de valores de `dimensiones` (y `dia`), de más
        a menos. Cada fila trae `<dimension>` (id o clave), `<dimension>_nombre` y `total`.
        Las búsquedas sin ese filtro cuentan con valor None («cualquiera»)."""
        qs = self
        columnas = []
        for dimension in dimensiones:
            if dimension == 'dia':
                qs = qs.annotate(dia=TruncDate('created_at'))
                columnas.append('dia')
                continue
            if dimension not in self.DIMENSIONES:
                raise ValueError(f'Dimensión desconocida: {dimension}')
            campo, nombre = self.DIMENSIONES[dimension]
            columnas += [f'{campo}_id', f'{campo}__{nombre}'] if nombre else [campo]
        filas = qs.values(*columnas).annotate(total=Count('id')).order_by('-total', *columnas)

        etiquetas_tipo = dict(TIPO_LUGAR_CHOICES)
        resultado = []
        for fila in filas:
            salida = {}
            for dimension in dimensiones:
                if dimension == 'dia':
                    salida['dia'] = fila['dia'].isoformat() if fila['dia'] else None
                    continue
                campo, nombre = self.DIMENSIONES[dimension]
                if nombre:
                    salida[dimension] = fila[f'{campo}_id']
                    salida[f'{dimension}_nombre'] = fila[f'{campo}__{nombre}']
                else:
                    valor = fila[campo] or None
                    salida[dimension] = valor
                    salida[f'{dimension}_nombre'] = etiquetas_tipo.get(valor) if valor else None
            salida['total'] = fila['total']
            resultado.append(salida)
        return resultado


class SearchLog(models.Model):
    """Una búsqueda del buscador (#60): los filtros elegidos, el número de resultados y la fecha.

    Sin datos personales: no se guarda quién busca (ni usuario, ni IP, ni navegador).
    Se guarda una fila por búsqueda (la primera página), no por cada «Cargar más».
    """
    query = models.CharField(max_length=255, blank=True, null=True, verbose_name="Texto buscado")
    provincia = models.ForeignKey(Provincia, on_delete=models.SET_NULL, null=True, blank=True)
    comunidad_autonoma = models.ForeignKey(ComunidadAutonoma, on_delete=models.SET_NULL, null=True, blank=True,
                                           verbose_name="Comunidad autónoma")
    deporte = models.ForeignKey(Deporte, on_delete=models.SET_NULL, null=True, blank=True)
    sexo = models.ForeignKey(Sexo, on_delete=models.SET_NULL, null=True, blank=True)
    categoria_edad = models.ForeignKey(CategoriaEdad, on_delete=models.SET_NULL, null=True, blank=True,
                                       verbose_name="Categoría de edad")
    tipo_competicion = models.ForeignKey(TipoCompeticion, on_delete=models.SET_NULL, null=True, blank=True,
                                         verbose_name="Tipo de competición")
    tipo_servicio_oferta = models.ForeignKey(TipoServicioOferta, on_delete=models.SET_NULL, null=True, blank=True,
                                             verbose_name="Tipo de servicio")
    tipo_lugar = models.CharField(max_length=50, choices=TIPO_LUGAR_CHOICES, blank=True, default='',
                                  verbose_name='Tipo de lugar')
    result_count = models.PositiveIntegerField(default=0, verbose_name="Resultados")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True, verbose_name="Fecha")

    objects = SearchLogQuerySet.as_manager()

    class Meta:
        verbose_name = "Búsqueda en la web"
        verbose_name_plural = "Búsquedas en la web"
        ordering = ['-created_at']

    def __str__(self):
        return f"Búsqueda «{self.query or ''}» ({timezone.localtime(self.created_at):%d/%m/%Y %H:%M})"


TIPO_INTERACCION_CHOICES = [
    ('visita', 'Visita a la ficha'),
    ('telefono', 'Clic en el teléfono'),
    ('email', 'Clic en el correo'),
    ('web', 'Clic en la web'),
    ('instagram', 'Clic en Instagram'),
    ('x', 'Clic en X'),
    ('como_llegar', 'Clic en «Cómo llegar»'),
]
TIPOS_CLIC = [clave for clave, _ in TIPO_INTERACCION_CHOICES if clave != 'visita']


class InteraccionLugarQuerySet(models.QuerySet):
    def entre(self, desde=None, hasta=None):
        """Días entre `desde` y `hasta` (ambos incluidos); None no recorta."""
        qs = self
        if desde:
            qs = qs.filter(dia__gte=desde)
        if hasta:
            qs = qs.filter(dia__lte=hasta)
        return qs

    def por_lugar(self):
        """Totales por lugar, de más a menos visitas: filas `{lugar, visitas, clics}` (para #55)."""
        return (
            self.values('lugar')
            .annotate(
                visitas=Sum('total', filter=Q(tipo='visita'), default=0),
                clics=Sum('total', filter=Q(tipo__in=TIPOS_CLIC), default=0),
            )
            .order_by('-visitas', '-clics', 'lugar')
        )


class InteraccionLugar(models.Model):
    """Contador diario de visitas a la ficha y clics en los contactos de un lugar (#46).

    Sin datos personales: solo lugar, tipo, día y cuántas veces. No se guarda quién, ni IP,
    ni navegador, ni la hora exacta; una fila por lugar, tipo y día que se va sumando.
    """
    lugar = models.ForeignKey(Lugar, on_delete=models.CASCADE, related_name='interacciones')
    tipo = models.CharField(max_length=20, choices=TIPO_INTERACCION_CHOICES, verbose_name="Qué se ha contado")
    dia = models.DateField(db_index=True, verbose_name="Día")
    total = models.PositiveIntegerField(default=0, verbose_name="Veces")

    objects = InteraccionLugarQuerySet.as_manager()

    class Meta:
        verbose_name = "Visitas y clics"
        verbose_name_plural = "Visitas y clics"
        ordering = ['-dia', 'lugar__nombre', 'tipo']
        constraints = [
            models.UniqueConstraint(fields=['lugar', 'tipo', 'dia'], name='interaccion_una_fila_por_dia'),
        ]

    def __str__(self):
        return f"{self.lugar} · {self.get_tipo_display()} · {self.dia}: {self.total}"

    @classmethod
    def registrar(cls, lugar, tipo, dia=None):
        """Suma 1 al contador de hoy (o de `dia`). Seguro con peticiones a la vez."""
        dia = dia or timezone.localdate()
        filtro = cls.objects.filter(lugar=lugar, tipo=tipo, dia=dia)
        if filtro.update(total=F('total') + 1):
            return
        try:
            with transaction.atomic():
                cls.objects.create(lugar=lugar, tipo=tipo, dia=dia, total=1)
        except IntegrityError:
            # Otra petición creó la fila entre medias: se suma a esa.
            filtro.update(total=F('total') + 1)


class ClasificacionArticulo(models.Model):
    """Lo común de categorías y etiquetas: un nombre y su versión para las direcciones web.

    El slug sale del nombre al crearla y no cambia después, para no romper enlaces compartidos.
    """
    nombre = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True, editable=False)

    class Meta:
        abstract = True
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

    def clean(self):
        super().clean()
        self.nombre = ' '.join((self.nombre or '').split())
        if self.slug or not self.nombre:
            return
        slug = slugify(self.nombre)
        if not slug:
            raise ValidationError({'nombre': "Escribe un nombre con letras o números."})
        # «Fútbol» y «futbol» dan el mismo slug: es la misma etiqueta escrita de dos formas.
        if type(self).objects.filter(slug=slug).exists():
            raise ValidationError({'nombre': "Ya existe una con ese nombre, o casi igual."})
        self.slug = slug

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class CategoriaArticulo(ClasificacionArticulo):
    """Pocas y fijas: una por artículo. Son los botones de arriba del listado."""

    class Meta(ClasificacionArticulo.Meta):
        verbose_name = "Categoría de artículos"
        verbose_name_plural = "Categorías de artículos"


class EtiquetaArticulo(ClasificacionArticulo):
    """Muchas y libres: varias por artículo."""

    class Meta(ClasificacionArticulo.Meta):
        verbose_name = "Etiqueta de artículos"
        verbose_name_plural = "Etiquetas de artículos"


class ArticuloQuerySet(models.QuerySet):
    def publicados(self):
        """Lo que ve el público: solo los artículos publicados (#26)."""
        return self.filter(estado='publicado')


class Articulo(models.Model):
    """Artículo de la sección de noticias (#26, #27).

    Un solo modelo para los dos tipos: propio (con `contenido`, se lee dentro de la web)
    o enlace a un artículo externo (con `url_externa`, se abre en otra pestaña).
    Hay que rellenar exactamente uno de los dos.
    """
    ESTADO_CHOICES = [
        ('borrador', 'Borrador'),
        ('publicado', 'Publicado'),
    ]

    titulo = models.CharField(max_length=200, verbose_name="Título")
    slug = models.SlugField(
        max_length=220,
        unique=True,
        blank=True,
        verbose_name="Final de la dirección web",
        help_text="Lo que va detrás de /articulos/ en la dirección de la página. Déjalo vacío y sale solo del título.",
    )
    resumen = models.CharField(
        max_length=300,
        help_text="Texto corto que se ve en el listado (máximo 300 caracteres).",
    )
    imagen = models.ImageField(upload_to='images/articulos/', blank=True, null=True)
    fecha = models.DateField(default=timezone.localdate, help_text="Fecha que se muestra en el artículo.")
    contenido = models.TextField(
        blank=True,
        default='',
        help_text="Texto del artículo propio. Déjalo vacío si el artículo es un enlace externo.",
    )
    url_externa = models.URLField(
        max_length=500,
        blank=True,
        default='',
        verbose_name="Enlace externo",
        help_text="Dirección del artículo en la otra web. Déjalo vacío si el artículo es propio.",
    )
    fuente = models.CharField(
        max_length=100,
        blank=True,
        default='',
        verbose_name="Nombre de la fuente",
        help_text="Medio o web donde está el artículo externo, por ejemplo «Marca». Vacío = el dominio del enlace.",
    )
    autor = models.CharField(
        max_length=150,
        blank=True,
        default='',
        help_text="Se ve en la web. En un artículo externo, su autor original, si se sabe.",
    )
    categoria = models.ForeignKey(
        CategoriaArticulo,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='articulos',
        verbose_name="Categoría",
    )
    etiquetas = models.ManyToManyField(EtiquetaArticulo, blank=True, related_name='articulos')
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default='borrador')
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True, verbose_name="Último cambio")

    objects = ArticuloQuerySet.as_manager()

    @property
    def es_externo(self):
        return bool(self.url_externa)

    def clean(self):
        super().clean()
        # Un contenido de solo espacios cuenta como vacío (y así cumple la restricción de la base de datos).
        self.contenido = (self.contenido or '').strip()
        tiene_contenido = bool(self.contenido)
        tiene_url = bool(self.url_externa)
        if tiene_contenido and tiene_url:
            raise ValidationError(
                "Un artículo es propio («Contenido») o está en otra web («Enlace externo»), no las dos cosas."
            )
        if not tiene_contenido and not tiene_url:
            raise ValidationError("Escribe el contenido del artículo o pon el enlace externo.")
        # La fuente se enseña siempre en los externos; en los propios no tiene sentido.
        self.fuente = (self.fuente or '').strip()
        if not tiene_url:
            self.fuente = ''
        elif not self.fuente:
            self.fuente = (urlsplit(self.url_externa).hostname or '').removeprefix('www.')[:100]

    def _slug_libre(self):
        base = slugify(self.titulo)[:200] or 'articulo'
        slug, n = base, 2
        while Articulo.objects.filter(slug=slug).exclude(pk=self.pk).exists():
            slug = f"{base}-{n}"
            n += 1
        return slug

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = self._slug_libre()
        self.full_clean()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        """Dirección pública del artículo (#30): su página en la web o, si es externo, la otra web.

        El admin la usa para el botón «Ver en el sitio».
        """
        if self.es_externo:
            return self.url_externa
        return f"{settings.FRONTEND_URL}/articulos/{self.slug}"

    def __str__(self):
        return self.titulo

    class Meta:
        verbose_name = "Artículo"
        verbose_name_plural = "Artículos"
        ordering = ['-fecha', '-creado']
        constraints = [
            # La misma regla que clean(), también en la base de datos: contenido XOR url_externa.
            models.CheckConstraint(
                condition=(
                    (~Q(contenido='') & Q(url_externa=''))
                    | (Q(contenido='') & ~Q(url_externa=''))
                ),
                name='articulo_propio_o_externo',
            ),
        ]


class LugarClubAsociacion(Lugar):
    class Meta:
        proxy = True
        verbose_name = "Club / asociación"
        verbose_name_plural = "Lugares: clubes y asociaciones"


class LugarGimnasio(Lugar):
    class Meta:
        proxy = True
        verbose_name = "Gimnasio"
        verbose_name_plural = "Lugares: gimnasios"


class LugarPiscina(Lugar):
    class Meta:
        proxy = True
        verbose_name = "Piscina"
        verbose_name_plural = "Lugares: piscinas"


class LugarCentroDeportivo(Lugar):
    class Meta:
        proxy = True
        verbose_name = "Centro deportivo"
        verbose_name_plural = "Lugares: centros deportivos"


class LugarOtro(Lugar):
    class Meta:
        proxy = True
        verbose_name = "Otro lugar"
        verbose_name_plural = "Lugares: otros"


class ContactoPendiente(Contacto):
    class Meta:
        proxy = True
        verbose_name = "Solicitud pendiente"
        verbose_name_plural = "Solicitudes pendientes"
