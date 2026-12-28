# your_app/serializers.py (ej. deporteca_api/serializers.py)

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers # type: ignore
from geopy.distance import geodesic # type: ignore
from geopy.point import Point # type: ignore

from .geocodificacion import punto_de_la_peticion
from .models import (
    Lugar, Deporte, Sexo, CategoriaEdad,
    ComunidadAutonoma, Provincia, OfertaDeportiva,
    TipoEvento, Evento, # Modelos de eventos
    Servicio, Contacto, Sugerencia,
    TipoCompeticion, TipoServicioOferta, TIPO_LUGAR_CHOICES,
    Articulo, CategoriaArticulo, EtiquetaArticulo,
)


class CategoriaArticuloSerializer(serializers.ModelSerializer):
    class Meta:
        model = CategoriaArticulo
        fields = ['slug', 'nombre']


class EtiquetaArticuloSerializer(serializers.ModelSerializer):
    class Meta:
        model = EtiquetaArticulo
        fields = ['slug', 'nombre']


class ArticuloListaSerializer(serializers.ModelSerializer):
    """Artículo en el listado público (#27): sin el texto completo."""
    tipo = serializers.SerializerMethodField()
    categoria = CategoriaArticuloSerializer(read_only=True)
    etiquetas = EtiquetaArticuloSerializer(many=True, read_only=True)

    class Meta:
        model = Articulo
        fields = [
            'id', 'slug', 'titulo', 'resumen', 'imagen', 'fecha', 'tipo', 'url_externa', 'fuente', 'autor',
            'categoria', 'etiquetas',
        ]
        read_only_fields = fields

    def get_tipo(self, obj):
        return 'externo' if obj.es_externo else 'propio'


class ArticuloSerializer(ArticuloListaSerializer):
    """Artículo completo (#27): añade el contenido de los artículos propios."""

    class Meta(ArticuloListaSerializer.Meta):
        fields = ArticuloListaSerializer.Meta.fields + ['contenido']
        read_only_fields = fields

# Serializadores para los modelos de apoyo
class DeporteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Deporte
        fields = ['id', 'nombre', 'icon_image', 'icon_url']

class SexoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sexo
        fields = ['id', 'opcion']

class CategoriaEdadSerializer(serializers.ModelSerializer):
    class Meta:
        model = CategoriaEdad
        fields = ['id', 'nombre']

class TipoCompeticionSerializer(serializers.ModelSerializer):
    class Meta:
        model = TipoCompeticion
        fields = ['id', 'nombre']

class TipoServicioOfertaSerializer(serializers.ModelSerializer):
    class Meta:
        model = TipoServicioOferta
        fields = ['id', 'nombre']

class ComunidadAutonomaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ComunidadAutonoma
        fields = ['id', 'nombre']

class ProvinciaSerializer(serializers.ModelSerializer):
    comunidad_autonoma = ComunidadAutonomaSerializer(read_only=True)
    class Meta:
        model = Provincia
        fields = ['id', 'nombre', 'comunidad_autonoma']

class OfertaDeportivaSerializer(serializers.ModelSerializer):
    deporte = DeporteSerializer(read_only=True)
    categoria_edad = CategoriaEdadSerializer(read_only=True)
    sexo_permitido = SexoSerializer(read_only=True)
    tipo_competicion = TipoCompeticionSerializer(read_only=True)
    tipo_servicio = TipoServicioOfertaSerializer(read_only=True)

    class Meta:
        model = OfertaDeportiva
        fields = [
            'id', 'deporte', 'categoria_edad', 'sexo_permitido',
            'tipo_competicion', 'tipo_servicio', 'activa'
        ]

# --- SERIALIZADORES PARA EVENTOS ---
class TipoEventoSerializer(serializers.ModelSerializer):
    class Meta:
        model = TipoEvento
        fields = ['id', 'nombre']

class EventoSerializer(serializers.ModelSerializer):
    tipo_evento = TipoEventoSerializer(read_only=True) # Incluir los detalles del tipo de evento

    class Meta:
        model = Evento
        fields = [
            'id', 'titulo', 'link_noticia', 'descripcion',
            'fecha_inicio', 'fecha_fin', 'tipo_evento', 'precio', 'es_gratuito'
        ]
# --- FIN SERIALIZADORES DE EVENTOS ---


# --- ¡NUEVOS SERIALIZADORES PARA LA APLICACIÓN REACT! ---

class ServicioSerializer(serializers.ModelSerializer):
    """
    Serializador para el modelo Servicio.
    """
    class Meta:
        model = Servicio
        fields = ['id', 'nombre', 'descripcion']

class ContactoSerializer(serializers.ModelSerializer):
    """
    Serializador para el modelo Contacto.
    """
    class Meta:
        model = Contacto
        fields = [
            'id',
            'tipo',
            'name',
            'email',
            'entidad',
            'cif',
            'telefono',
            'web',
            'instagram_link',
            'x_link',
            'tipo_lugar',
            'comunidad_autonoma',
            'provincia',
            'direccion',
            'latitud',
            'longitud',
            'presentacion',
            'subject',
            'message',
            'estado_solicitud',
            'lugar_vinculado',
            'created_at',
        ]
        read_only_fields = ['created_at', 'estado_solicitud', 'lugar_vinculado']

class SugerenciaSerializer(serializers.ModelSerializer):
    """
    Serializador para el modelo Sugerencia.
    """
    class Meta:
        model = Sugerencia
        fields = ['id', 'name', 'address', 'description', 'created_at']
        read_only_fields = ['created_at'] # El campo created_at se genera automáticamente

# --- FIN NUEVOS SERIALIZADORES ---


# Serializador principal para Lugar (MODIFICADO para incluir eventos y servicios)
class LugarSerializer(serializers.ModelSerializer):
    comunidad_autonoma = ComunidadAutonomaSerializer(read_only=True)
    provincia = ProvinciaSerializer(read_only=True)
    ofertas_deportivas = serializers.SerializerMethodField()
    distance_from_query_point = serializers.SerializerMethodField()

    # Incluir eventos relacionados
    eventos = serializers.SerializerMethodField()

    # ¡NUEVO CAMPO! Incluir servicios relacionados
    # Usamos ServicioSerializer para mostrar los detalles completos de cada servicio
    servicios = ServicioSerializer(many=True, read_only=True)
    puede_publicar_contenido = serializers.SerializerMethodField()
    avisos_publicacion = serializers.SerializerMethodField()
    # Cuota pagada y sin vencer (#36): la web lo usa para el borde verde y el contacto directo.
    verificado = serializers.BooleanField(read_only=True)

    class Meta:
        model = Lugar
        fields = [
            'id', 'nombre', 'cif', 'estado_aprobacion', 'descripcion', 'direccion',
            'comunidad_autonoma', 'provincia',
            'latitud', 'longitud',
            'telefono', 'web', 'instagram_link', 'x_link',
            'email',
            'logo',
            'logo_url',
            'ofertas_deportivas',
            'distance_from_query_point',
            'eventos',
            'servicios', # Añadir el nuevo campo aquí
            'tipo',       # Añadir el campo 'tipo'
            'accesible',   # Añadir el campo 'accesible'
            'verificado',
            'suscripcion_activa',
            'suscripcion_hasta',
            'requiere_documentacion',
            'motivo_documentacion',
            'puede_publicar_contenido',
            'avisos_publicacion',
        ]

    def get_puede_publicar_contenido(self, obj):
        return obj.puede_publicar_contenido

    def get_avisos_publicacion(self, obj):
        return obj.avisos_publicacion

    def get_ofertas_deportivas(self, obj):
        if not obj.puede_publicar_contenido:
            return []
        queryset = obj.ofertas_deportivas.filter(activa=True)
        return OfertaDeportivaSerializer(queryset, many=True, context=self.context).data

    def get_eventos(self, obj):
        if not obj.puede_publicar_contenido:
            return []
        queryset = obj.eventos.vigentes()
        return EventoSerializer(queryset, many=True, context=self.context).data

    def get_distance_from_query_point(self, obj):
        # busqueda-avanzada ya la calcula para ordenar por cercanía (#42).
        if hasattr(obj, 'distancia_km'):
            return round(obj.distancia_km, 2) if obj.distancia_km is not None else None
        request = self.context.get('request')
        if not request:
            return None

        user_lat_param = request.query_params.get('latitud')
        user_lon_param = request.query_params.get('longitud')
        address_query_param = request.query_params.get('address_query')

        user_point = None

        if address_query_param:
            user_point = punto_de_la_peticion(request, address_query_param)
        elif user_lat_param and user_lon_param:
            try:
                user_point = Point(float(user_lat_param), float(user_lon_param))
            except (ValueError, TypeError):
                return None

        if user_point and obj.latitud is not None and obj.longitud is not None:
            lugar_point = Point(obj.latitud, obj.longitud)
            distance = geodesic(user_point, lugar_point).km
            return round(distance, 2)

        return None


# Campos que solo ve el personal: estado interno de aprobación, cuota y documentación.
CAMPOS_INTERNOS_LUGAR = {
    'cif', 'estado_aprobacion', 'suscripcion_activa', 'suscripcion_hasta', 'requiere_documentacion',
    'motivo_documentacion', 'puede_publicar_contenido', 'avisos_publicacion',
}


# Contacto directo: solo se publica en lugares verificados (#38).
CAMPOS_CONTACTO_DIRECTO = ('telefono', 'email', 'web')


class LugarPublicoSerializer(LugarSerializer):
    """Lo que ve cualquier visitante: la ficha del lugar sin los datos internos.

    Teléfono, correo y web solo salen si el lugar está verificado (cuota al día). Con
    DEPORTECA_MOSTRAR_NO_VERIFICADOS=False todos los lugares públicos lo están; con True,
    los no verificados salen con la ficha básica, sin esos datos.
    """

    class Meta(LugarSerializer.Meta):
        fields = [campo for campo in LugarSerializer.Meta.fields if campo not in CAMPOS_INTERNOS_LUGAR]

    def to_representation(self, instance):
        datos = super().to_representation(instance)
        if not datos.get('verificado'):
            for campo in CAMPOS_CONTACTO_DIRECTO:
                datos[campo] = None
        return datos


# --- «Mi espacio»: lo que el gestor ve y edita de sus lugares (#72) ---

# Tamaño máximo del logo que sube un gestor.
LOGO_MAX_BYTES = 2 * 1024 * 1024


def _como_error_de_api(error):
    """El modelo valida con full_clean(); sus errores llegan al cliente como 400, no como 500."""
    return serializers.ValidationError(error.message_dict if hasattr(error, 'error_dict') else error.messages)


class MiLugarSerializer(serializers.ModelSerializer):
    """Ficha del lugar para su gestor: datos de contacto, logo y servicios editables; el resto, solo lectura.

    El gestor no cambia el estado, la cuota, la documentación, el CIF ni la ubicación: eso es del personal.
    Los cambios se publican al momento, sin nueva revisión.
    """
    comunidad_autonoma = ComunidadAutonomaSerializer(read_only=True)
    provincia = ProvinciaSerializer(read_only=True)
    servicios = serializers.PrimaryKeyRelatedField(many=True, queryset=Servicio.objects.all(), required=False)
    logo = serializers.ImageField(required=False, allow_null=True)
    puede_publicar_contenido = serializers.BooleanField(read_only=True)
    avisos_publicacion = serializers.ListField(child=serializers.CharField(), read_only=True)
    verificado = serializers.BooleanField(read_only=True)
    # Para la lista «Completa tu ficha» de la web.
    tiene_logo = serializers.SerializerMethodField()
    ofertas_activas = serializers.SerializerMethodField()

    class Meta:
        model = Lugar
        fields = [
            'id',
            # Editables
            'descripcion', 'telefono', 'web', 'instagram_link', 'x_link', 'email', 'logo',
            'servicios', 'accesible',
            # Solo lectura
            'nombre', 'cif', 'tipo', 'direccion', 'provincia', 'comunidad_autonoma', 'latitud', 'longitud',
            'estado_aprobacion', 'suscripcion_activa', 'suscripcion_hasta', 'verificado',
            'requiere_documentacion', 'motivo_documentacion',
            'puede_publicar_contenido', 'avisos_publicacion', 'tiene_logo', 'ofertas_activas',
        ]
        read_only_fields = [
            'nombre', 'cif', 'tipo', 'direccion', 'latitud', 'longitud',
            'estado_aprobacion', 'suscripcion_activa', 'suscripcion_hasta', 'requiere_documentacion',
            'motivo_documentacion',
        ]

    def get_tiene_logo(self, obj) -> bool:
        """Cuenta también el logo puesto por el personal como dirección (`logo_url`, que aquí no se envía)."""
        return bool(obj.logo or obj.logo_url)

    def get_ofertas_activas(self, obj) -> int:
        return sum(oferta.activa for oferta in obj.ofertas_deportivas.all())

    def validate_logo(self, logo):
        if logo and logo.size > LOGO_MAX_BYTES:
            raise serializers.ValidationError('El logo no puede pasar de 2 MB.')
        return logo

    def update(self, instance, validated_data):
        # Un logo subido sustituye a la URL externa (en el admin solo puede haber uno de los dos).
        if validated_data.get('logo'):
            instance.logo_url = None
        return super().update(instance, validated_data)


class MiOfertaSerializer(serializers.ModelSerializer):
    """Oferta deportiva de un lugar del gestor. El lugar lo pone el servidor, nunca el cliente."""
    deporte_nombre = serializers.CharField(source='deporte.nombre', read_only=True)
    sexo_permitido_nombre = serializers.CharField(source='sexo_permitido.opcion', read_only=True, allow_null=True)
    categoria_edad_nombre = serializers.CharField(source='categoria_edad.nombre', read_only=True, allow_null=True)
    tipo_competicion_nombre = serializers.CharField(source='tipo_competicion.nombre', read_only=True, allow_null=True)
    tipo_servicio_nombre = serializers.CharField(source='tipo_servicio.nombre', read_only=True, allow_null=True)

    class Meta:
        model = OfertaDeportiva
        fields = [
            'id', 'deporte', 'sexo_permitido', 'categoria_edad', 'tipo_competicion', 'tipo_servicio', 'activa',
            'deporte_nombre', 'sexo_permitido_nombre', 'categoria_edad_nombre',
            'tipo_competicion_nombre', 'tipo_servicio_nombre',
        ]

    def create(self, validated_data):
        try:
            return super().create(validated_data)
        except DjangoValidationError as error:
            raise _como_error_de_api(error)

    def update(self, instance, validated_data):
        try:
            return super().update(instance, validated_data)
        except DjangoValidationError as error:
            raise _como_error_de_api(error)


class AltaLugarSerializer(serializers.Serializer):
    """Alta de un lugar por su gestor, ya con la cuenta confirmada (#33).

    Crea el lugar pendiente de revisión con ese gestor, sus ofertas (un deporte cada una) y la
    solicitud de alta que el personal ve en el admin. El lugar no sale en el mapa hasta que el
    personal lo active.
    """
    nombre_contacto = serializers.CharField(max_length=100)
    entidad = serializers.CharField(max_length=200)
    cif = serializers.CharField(max_length=20)
    tipo = serializers.ChoiceField(choices=TIPO_LUGAR_CHOICES, default='otro')
    descripcion = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    telefono = serializers.CharField(max_length=20, required=False, allow_blank=True)
    web = serializers.URLField(max_length=200, required=False, allow_blank=True)
    instagram_link = serializers.URLField(max_length=200, required=False, allow_blank=True)
    x_link = serializers.URLField(max_length=200, required=False, allow_blank=True)
    direccion = serializers.CharField(max_length=255, required=False, allow_blank=True)
    comunidad_autonoma = serializers.PrimaryKeyRelatedField(
        queryset=ComunidadAutonoma.objects.all(), required=False, allow_null=True)
    provincia = serializers.PrimaryKeyRelatedField(queryset=Provincia.objects.all(), required=False, allow_null=True)
    latitud = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True,
                                       min_value=-90, max_value=90)
    longitud = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True,
                                        min_value=-180, max_value=180)
    deportes = serializers.PrimaryKeyRelatedField(
        queryset=Deporte.objects.all(), many=True, required=False)

    def validate_deportes(self, deportes):
        if len(deportes) > 30:
            raise serializers.ValidationError('Como mucho 30 deportes en el alta.')
        return deportes

    def validate_cif(self, cif):
        cif = cif.strip().upper()
        if not cif:
            raise serializers.ValidationError('El CIF / NIF es obligatorio.')
        return cif

    def validate(self, datos):
        provincia = datos.get('provincia')
        comunidad = datos.get('comunidad_autonoma')
        if provincia:
            if comunidad and provincia.comunidad_autonoma_id != comunidad.id:
                raise serializers.ValidationError({'provincia': 'La provincia no es de esa comunidad autónoma.'})
            datos['comunidad_autonoma'] = provincia.comunidad_autonoma
        if (datos.get('latitud') is None) != (datos.get('longitud') is None):
            raise serializers.ValidationError({'latitud': 'Hacen falta latitud y longitud, o ninguna.'})
        return datos

    def create(self, datos):
        from django.db import transaction
        usuario = self.context['request'].user
        deportes = datos.pop('deportes', [])
        nombre_contacto = datos.pop('nombre_contacto')

        def texto(campo):
            return (datos.get(campo) or '').strip() or None

        with transaction.atomic():
            lugar = Lugar.objects.create(
                nombre=datos['entidad'].strip(),
                cif=datos['cif'],
                tipo=datos['tipo'],
                estado_aprobacion='pending',
                suscripcion_activa=False,
                gestor=usuario,
                email=usuario.email,
                descripcion=texto('descripcion'),
                telefono=texto('telefono'),
                web=texto('web'),
                instagram_link=texto('instagram_link'),
                x_link=texto('x_link'),
                direccion=texto('direccion'),
                comunidad_autonoma=datos.get('comunidad_autonoma'),
                provincia=datos.get('provincia'),
                latitud=datos.get('latitud'),
                longitud=datos.get('longitud'),
            )
            for deporte in dict.fromkeys(deportes):
                OfertaDeportiva.objects.create(lugar=lugar, deporte=deporte)
            # La solicitud de siempre: aviso en el admin y correo al personal (#34).
            Contacto.objects.create(
                tipo='alta',
                name=nombre_contacto,
                email=usuario.email,
                entidad=lugar.nombre,
                cif=lugar.cif,
                telefono=lugar.telefono,
                web=lugar.web,
                instagram_link=lugar.instagram_link,
                x_link=lugar.x_link,
                tipo_lugar=lugar.tipo,
                comunidad_autonoma=lugar.comunidad_autonoma,
                provincia=lugar.provincia,
                direccion=lugar.direccion,
                latitud=lugar.latitud,
                longitud=lugar.longitud,
                presentacion=(lugar.descripcion or '')[:200] or None,
                subject=f'Alta de entidad: {lugar.nombre}'[:200],
                message='Alta desde la web con cuenta de gestor. El lugar ya está creado y pendiente de revisión.',
                lugar_vinculado=lugar,
            )
        return lugar
