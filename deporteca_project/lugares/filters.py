import logging

import django_filters
from django.db.models import Exists, OuterRef, Q
from geopy.distance import geodesic
from geopy.point import Point

from .geocodificacion import punto_de_la_peticion
from .models import Articulo, EtiquetaArticulo, Lugar, OfertaDeportiva, Deporte, Sexo, CategoriaEdad, Provincia, ComunidadAutonoma, TipoEvento, Evento # Importar Evento y TipoEvento

logger = logging.getLogger(__name__)


class ArticuloFilter(django_filters.FilterSet):
    """Filtros del listado de artículos; se pueden combinar."""
    categoria = django_filters.CharFilter(field_name='categoria__slug')
    etiqueta = django_filters.CharFilter(field_name='etiquetas__slug')
    tipo = django_filters.ChoiceFilter(choices=[('propio', 'Propio'), ('externo', 'Externo')], method='filtrar_tipo')
    q = django_filters.CharFilter(method='buscar')
    orden = django_filters.ChoiceFilter(
        choices=[('recientes', 'Más recientes'), ('antiguos', 'Más antiguos')], method='ordenar')

    class Meta:
        model = Articulo
        fields = ['categoria', 'etiqueta', 'tipo', 'q', 'orden']

    def filtrar_tipo(self, queryset, name, value):
        return queryset.filter(url_externa='') if value == 'propio' else queryset.exclude(url_externa='')

    def buscar(self, queryset, name, value):
        """En el título, el resumen, el texto, la fuente y las etiquetas, sin distinguir tildes."""
        con_etiqueta = EtiquetaArticulo.objects.filter(articulos=OuterRef('pk'), nombre__unaccent__icontains=value)
        return queryset.filter(
            Q(titulo__unaccent__icontains=value) | Q(resumen__unaccent__icontains=value)
            | Q(contenido__unaccent__icontains=value) | Q(fuente__unaccent__icontains=value)
            | Exists(con_etiqueta)
        )

    def ordenar(self, queryset, name, value):
        return queryset.order_by('fecha', 'creado') if value == 'antiguos' else queryset


class LugarFilter(django_filters.FilterSet):
    # Filtros de búsqueda directa, sin distinguir tildes (#155)
    provincia = django_filters.CharFilter(
        field_name='provincia__nombre',
        lookup_expr='unaccent__icontains',
        help_text="Filtra lugares por el nombre de la provincia. Ej: /api/lugares/?provincia=madrid"
    )
    provincia_id = django_filters.NumberFilter(
        field_name='provincia__id',
        help_text="Filtra lugares por el ID de la provincia. Ej: /api/lugares/?provincia_id=28"
    )
    comunidad_autonoma = django_filters.CharFilter(
        field_name='comunidad_autonoma__nombre',
        lookup_expr='unaccent__icontains',
        help_text="Filtra lugares por el nombre de la comunidad autónoma. Ej: /api/lugares/?comunidad_autonoma=andalucia"
    )
    comunidad_autonoma_id = django_filters.NumberFilter(
        field_name='comunidad_autonoma__id',
        help_text="Filtra lugares por el ID de la comunidad autónoma. Ej: /api/lugares/?comunidad_autonoma_id=13"
    )
    nombre = django_filters.CharFilter(
        field_name='nombre',
        lookup_expr='unaccent__icontains',
        help_text="Filtra lugares por el nombre del lugar (búsqueda parcial). Ej: /api/lugares/?nombre=polideportivo"
    )

    # Filtros para oferta deportiva: solo cuentan las ofertas activas (ver filtrar_por_oferta)
    deporte_id = django_filters.NumberFilter(
        field_name='ofertas_deportivas__deporte__id',
        method='filtrar_por_oferta',
        help_text="Filtra lugares por el ID del deporte ofrecido. Ej: /api/lugares/?deporte_id=1 (Baloncesto)"
    )
    sexo_id = django_filters.NumberFilter(
        field_name='ofertas_deportivas__sexo_permitido__id',
        method='filtrar_por_oferta',
        help_text="Filtra lugares por el ID del sexo permitido en la oferta. Ej: /api/lugares/?sexo_id=1 (Masculino)"
    )
    categoria_edad_id = django_filters.NumberFilter(
        field_name='ofertas_deportivas__categoria_edad__id',
        method='filtrar_por_oferta',
        help_text="Filtra lugares por el ID de la categoría de edad en la oferta. Ej: /api/lugares/?categoria_edad_id=11 (Sénior)"
    )
    tipo_competicion_id = django_filters.NumberFilter(
        field_name='ofertas_deportivas__tipo_competicion__id',
        method='filtrar_por_oferta',
        help_text="Filtra lugares por el ID del tipo de competición. Ej: /api/lugares/?tipo_competicion_id=1"
    )
    tipo_servicio_oferta_id = django_filters.NumberFilter(
        field_name='ofertas_deportivas__tipo_servicio__id',
        method='filtrar_por_oferta',
        help_text="Filtra lugares por el ID del tipo de servicio deportivo. Ej: /api/lugares/?tipo_servicio_oferta_id=1"
    )

    # Perfil del lugar (#43)
    accesible = django_filters.BooleanFilter(
        field_name='accesible',
        help_text="Solo lugares accesibles. Ej: /api/lugares/?accesible=true"
    )
    servicio_id = django_filters.NumberFilter(
        field_name='servicios__id',
        distinct=True,
        help_text="Filtra lugares por el ID de un servicio de la instalación (vestuarios, parking…). Ej: /api/lugares/?servicio_id=1"
    )

    # Filtros para la ubicación (sin cambios)
    latitud = django_filters.NumberFilter(
        method='filter_by_radius',
        help_text="Latitud del punto central para el filtro de radio."
    )
    longitud = django_filters.NumberFilter(
        method='filter_by_radius',
        help_text="Longitud del punto central para el filtro de radio."
    )
    radio_km = django_filters.NumberFilter(
        method='filter_by_radius',
        help_text="Radio en kilómetros para el filtro de proximidad."
    )
    address_query = django_filters.CharFilter(
        method='filter_by_radius',
        help_text="Dirección de texto para geocodificar y usar como punto central del filtro de radio."
    )

    # --- NUEVO FILTRO PARA TIPO DE EVENTO ---
    tipo_evento_id = django_filters.NumberFilter(
        method='filter_by_tipo_evento',
        help_text="Filtra lugares por el ID del tipo de evento asociado (sin contar los terminados). Ej: /api/lugares/?tipo_evento_id=1"
    )
    # --- FIN NUEVO FILTRO ---

    class Meta:
        model = Lugar
        fields = [
            'nombre', 'provincia', 'provincia_id', 'comunidad_autonoma', 'comunidad_autonoma_id',
            'deporte_id', 'sexo_id', 'categoria_edad_id', 'tipo_competicion_id', 'tipo_servicio_oferta_id',
            'accesible', 'servicio_id',
            'latitud', 'longitud', 'radio_km', 'address_query',
            'tipo_evento_id', # Añadir el nuevo filtro aquí
        ]

    def filtrar_por_oferta(self, queryset, name, value):
        """Lugares con una oferta activa que cumple el filtro; las pausadas no se ven en la ficha."""
        return queryset.filter(**{name: value, 'ofertas_deportivas__activa': True}).distinct()

    def filter_by_tipo_evento(self, queryset, name, value):
        vigentes = Evento.objects.vigentes().filter(lugar=OuterRef('pk'), tipo_evento_id=value)
        return queryset.filter(Exists(vigentes))

    def filter_by_radius(self, queryset, name, value):
        user_lat = self.data.get('latitud')
        user_lon = self.data.get('longitud')
        radius_km = self.data.get('radio_km')
        address_query = self.data.get('address_query')

        user_point = None
        current_radius_km = None

        if address_query and radius_km:
            try:
                current_radius_km = float(radius_km)
            except (ValueError, TypeError):
                logger.warning("Radio no válido; no se aplica el filtro de radio.")
                return queryset
            user_point = punto_de_la_peticion(self.request, address_query)
            if user_point is None:
                return queryset  # sin resultado o con error (ya está en el log): no se filtra
        elif user_lat and user_lon and radius_km:
            try:
                user_point = Point(float(user_lat), float(user_lon))
                current_radius_km = float(radius_km)
            except (ValueError, TypeError):
                logger.warning("Latitud, longitud o radio no válidos; no se aplica el filtro de radio.")
                return queryset
        else:
            return queryset

        filtered_lugares_ids = []
        for lugar in queryset: 
            if lugar.latitud is not None and lugar.longitud is not None:
                lugar_point = Point(lugar.latitud, lugar.longitud)
                distance = geodesic(user_point, lugar_point).km
                if distance <= current_radius_km:
                    filtered_lugares_ids.append(lugar.id)
        
        return queryset.filter(id__in=filtered_lugares_ids).distinct()