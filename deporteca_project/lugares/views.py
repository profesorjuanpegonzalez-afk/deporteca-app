import datetime
import logging

from rest_framework import mixins, viewsets, status # pyright: ignore[reportMissingImports]
from rest_framework.response import Response # pyright: ignore[reportMissingImports]
from rest_framework.decorators import action # pyright: ignore[reportMissingImports]
from rest_framework.pagination import PageNumberPagination
from rest_framework.views import APIView # pyright: ignore[reportMissingImports]
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q
from django.db.models import Case, When, Value, IntegerField, Count, Exists, OuterRef
from django_filters.rest_framework import DjangoFilterBackend
from geopy.distance import geodesic # pyright: ignore[reportMissingImports]
from geopy.exc import GeopyError # pyright: ignore[reportMissingImports]

from .geocodificacion import crear_geocodificador
from .models import (
    Lugar, Deporte, Sexo, CategoriaEdad,
    ComunidadAutonoma, Provincia,
    TipoEvento, Evento,
    Servicio, Contacto, Sugerencia,
    TipoCompeticion, TipoServicioOferta, SearchLog, SearchLogQuerySet, OfertaDeportiva,
    Articulo, CategoriaArticulo, EtiquetaArticulo, InteraccionLugar, TIPO_INTERACCION_CHOICES,
)
from .serializers import (
    LugarSerializer, LugarPublicoSerializer, DeporteSerializer, SexoSerializer, CategoriaEdadSerializer,
    ComunidadAutonomaSerializer, ProvinciaSerializer,
    TipoEventoSerializer, EventoSerializer,
    ServicioSerializer, ContactoSerializer, SugerenciaSerializer,
    TipoCompeticionSerializer, TipoServicioOfertaSerializer,
    MiLugarSerializer, MiOfertaSerializer, AltaLugarSerializer,
    ArticuloListaSerializer, ArticuloSerializer, CategoriaArticuloSerializer, EtiquetaArticuloSerializer,
)
from .filters import ArticuloFilter, LugarFilter

logger = logging.getLogger(__name__)


def _punto(latitud, longitud):
    """(lat, lon) si los dos valores son coordenadas válidas; si no, None."""
    try:
        lat, lon = float(latitud), float(longitud)
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):  # también descarta nan
        return None
    return lat, lon


def _numero_positivo(valor):
    """El número si es mayor que 0; si no (vacío, texto, 0, negativo, nan), None."""
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    return numero if numero > 0 else None


class LugarViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Lugares: lectura pública, acciones de administración solo para el personal.
    La API no crea, edita ni borra lugares: eso se hace en el admin de Django (/admin/).
    """
    queryset = Lugar.objects.all()
    serializer_class = LugarSerializer
    filterset_class = LugarFilter
    permission_classes = [AllowAny]
    throttle_scope = None  # sin límite propio; la acción «interaccion» pone el suyo (#46)

    def get_queryset(self):
        # El público solo ve lugares publicables (#10, regla en LugarQuerySet.publicables);
        # el personal los ve todos. Los verificados van primero (#39).
        qs = super().get_queryset().con_verificado().order_by('-es_verificado', 'nombre')
        if self.request.user and self.request.user.is_staff:
            return qs
        return qs.publicables()

    def get_serializer_class(self):
        # El público no ve CIF, estado de aprobación, cuota ni documentación; el personal sí.
        if self.request.user and self.request.user.is_staff:
            return LugarSerializer
        return LugarPublicoSerializer

    @action(detail=True, methods=['get'], url_path='estado-publicacion', permission_classes=[IsAdminUser])
    def estado_publicacion(self, request, pk=None):
        lugar = self.get_object()
        return Response({
            'id': lugar.id,
            'nombre': lugar.nombre,
            'estado_aprobacion': lugar.estado_aprobacion,
            'cif': lugar.cif,
            'suscripcion_activa': lugar.suscripcion_activa,
            'suscripcion_hasta': lugar.suscripcion_hasta,
            'activo': lugar.activo,
            'verificado': lugar.verificado,
            'requiere_documentacion': lugar.requiere_documentacion,
            'motivo_documentacion': lugar.motivo_documentacion,
            'puede_publicar_contenido': lugar.puede_publicar_contenido,
            'avisos_publicacion': lugar.avisos_publicacion,
        })

    @action(detail=False, methods=['get'], url_path='panel-estado', permission_classes=[IsAdminUser])
    def panel_estado(self, request):
        data = []
        for lugar in Lugar.objects.all().order_by('nombre'):
            data.append({
                'id': lugar.id,
                'nombre': lugar.nombre,
                'estado_aprobacion': lugar.estado_aprobacion,
                'cif': lugar.cif,
                'suscripcion_activa': lugar.suscripcion_activa,
                'suscripcion_hasta': lugar.suscripcion_hasta,
                'activo': lugar.activo,
                'verificado': lugar.verificado,
                'requiere_documentacion': lugar.requiere_documentacion,
                'motivo_documentacion': lugar.motivo_documentacion,
                'puede_publicar_contenido': lugar.puede_publicar_contenido,
                'avisos_publicacion': lugar.avisos_publicacion,
                'motivos_no_visible': lugar.motivos_no_visible,
            })
        return Response(data)

    @action(detail=False, methods=['get'], url_path='pendientes-aprobacion', permission_classes=[IsAdminUser])
    def pendientes_aprobacion(self, request):
        qs = Lugar.objects.filter(estado_aprobacion='pending').order_by('nombre')
        return Response(LugarSerializer(qs, many=True, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='aprobar', permission_classes=[IsAdminUser])
    def aprobar(self, request, pk=None):
        lugar = self.get_object()
        lugar.estado_aprobacion = 'approved'
        lugar.save(update_fields=['estado_aprobacion'])
        return Response({
            'ok': True,
            'estado_aprobacion': lugar.estado_aprobacion,
            'visible': lugar.puede_publicar_contenido,
            'motivos_no_visible': lugar.motivos_no_visible,
        })

    @action(detail=True, methods=['post'], url_path='rechazar', permission_classes=[IsAdminUser])
    def rechazar(self, request, pk=None):
        lugar = self.get_object()
        lugar.estado_aprobacion = 'rejected'
        lugar.save(update_fields=['estado_aprobacion'])
        return Response({'ok': True, 'estado_aprobacion': lugar.estado_aprobacion})

    @action(detail=True, methods=['post'], url_path='inactivar', permission_classes=[IsAdminUser])
    def inactivar(self, request, pk=None):
        lugar = self.get_object()
        lugar.estado_aprobacion = 'inactive'
        lugar.save(update_fields=['estado_aprobacion'])
        return Response({'ok': True, 'estado_aprobacion': lugar.estado_aprobacion})

    @action(detail=True, methods=['post'], url_path='interaccion', permission_classes=[AllowAny],
            throttle_scope='interacciones')
    def interaccion(self, request, pk=None):
        """Cuenta una visita a la ficha o un clic en un contacto (#46). Cuerpo: {"tipo": "visita"}.

        No guarda nada de quien la hace. No cuentan el personal ni el gestor del propio lugar,
        para que las pruebas y las revisiones no inflen el ranking. Responde 204 siempre que
        el tipo sea válido; un lugar no publicado da 404 (el público no lo ve).
        """
        tipo = request.data.get('tipo') if hasattr(request.data, 'get') else None
        if tipo not in dict(TIPO_INTERACCION_CHOICES):
            return Response(
                {'tipo': [f'Tipo no válido. Opciones: {", ".join(dict(TIPO_INTERACCION_CHOICES))}.']},
                status=status.HTTP_400_BAD_REQUEST,
            )
        lugar = self.get_object()
        usuario = request.user
        if not (usuario.is_authenticated and (usuario.is_staff or lugar.gestor_id == usuario.id)):
            InteraccionLugar.registrar(lugar, tipo)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=['get'], url_path='busqueda-avanzada')
    def busqueda_avanzada(self, request):
        """
        Endpoint principal de busqueda para frontend.
        Combina q (nombre, descripcion, direccion o deporte) con filtros exactos de oferta deportiva y ubicacion.
        """
        qs = Lugar.objects.all()

        def parse_int(value):
            try:
                return int(value) if value not in (None, '') else None
            except (TypeError, ValueError):
                return None

        q = request.query_params.get('q')
        provincia_id = parse_int(request.query_params.get('provincia_id'))
        comunidad_autonoma_id = parse_int(request.query_params.get('comunidad_autonoma_id'))
        deporte_id = parse_int(request.query_params.get('deporte_id'))
        sexo_id = parse_int(request.query_params.get('sexo_id'))
        categoria_edad_id = parse_int(request.query_params.get('categoria_edad_id'))
        tipo_evento_id = parse_int(request.query_params.get('tipo_evento_id'))
        tipo_competicion_id = parse_int(request.query_params.get('tipo_competicion_id'))
        tipo_servicio_oferta_id = parse_int(request.query_params.get('tipo_servicio_oferta_id'))
        con_eventos = request.query_params.get('con_eventos', 'false').lower() == 'true'
        sin_eventos = request.query_params.get('sin_eventos', 'false').lower() == 'true'
        tipo_lugar = request.query_params.get('tipo_lugar')
        servicio_id = parse_int(request.query_params.get('servicio_id'))
        accesible = request.query_params.get('accesible', 'false').lower() == 'true'
        latitud = request.query_params.get('latitud')
        longitud = request.query_params.get('longitud')
        radio_km = request.query_params.get('radio_km')

        page = max(parse_int(request.query_params.get('page')) or 1, 1)
        page_size = parse_int(request.query_params.get('page_size')) or 20
        page_size = max(min(page_size, 100), 1)

        include_not_publishable = request.query_params.get('include_not_publishable', 'false').lower() == 'true'

        filtros_oferta = {
            'deporte_id': deporte_id,
            'sexo_permitido_id': sexo_id,
            'categoria_edad_id': categoria_edad_id,
            'tipo_competicion_id': tipo_competicion_id,
            'tipo_servicio_id': tipo_servicio_oferta_id,
        }
        filtros_oferta = {campo: valor for campo, valor in filtros_oferta.items() if valor}

        if q:
            # El texto también encuentra el deporte de una oferta visible (las pausadas no cuentan).
            # Esa misma oferta tiene que cumplir los filtros de oferta (#43): «fútbol» + femenino no
            # devuelve un lugar con fútbol masculino y baloncesto femenino. Con Exists no se une la
            # tabla de ofertas, así que ningún lugar sale repetido.
            # `unaccent` quita las tildes de los dos lados: «fútbol» y «futbol» dan lo mismo (#155).
            oferta_con_el_deporte = OfertaDeportiva.objects.filter(
                lugar=OuterRef('pk'), activa=True, deporte__nombre__unaccent__icontains=q, **filtros_oferta,
            )
            qs = qs.annotate(
                relevance=Case(
                    When(nombre__unaccent__istartswith=q, then=Value(3)),
                    When(nombre__unaccent__icontains=q, then=Value(2)),
                    default=Value(1),
                    output_field=IntegerField(),
                )
            ).filter(
                Q(nombre__unaccent__icontains=q) | Q(descripcion__unaccent__icontains=q)
                | Q(direccion__unaccent__icontains=q) | Exists(oferta_con_el_deporte)
            )

        if provincia_id:
            qs = qs.filter(provincia_id=provincia_id)

        if comunidad_autonoma_id:
            qs = qs.filter(comunidad_autonoma_id=comunidad_autonoma_id)

        if tipo_lugar:
            qs = qs.filter(tipo=tipo_lugar)

        # Perfil del lugar (#43): accesible y servicios de la instalación (vestuarios, parking…).
        if accesible:
            qs = qs.filter(accesible=True)
        if servicio_id:
            qs = qs.filter(servicios__id=servicio_id)

        # Filtros de la oferta deportiva (#43): todos en un solo filter() para que los cumpla una
        # misma oferta. Con un filter() por campo, Django une la tabla una vez por filtro y un lugar
        # con «fútbol masculino» y «baloncesto femenino» salía al buscar «fútbol femenino».
        # Las ofertas en pausa no cuentan: el público no las ve en la ficha.
        if filtros_oferta:
            qs = qs.filter(
                ofertas_deportivas__activa=True,
                **{f'ofertas_deportivas__{campo}': valor for campo, valor in filtros_oferta.items()},
            )
        # Los eventos terminados no cuentan: tampoco salen en la ficha.
        eventos = Evento.objects.vigentes().filter(lugar=OuterRef('pk'))
        if tipo_evento_id:
            qs = qs.filter(Exists(eventos.filter(tipo_evento_id=tipo_evento_id)))
        if con_eventos:
            qs = qs.filter(Exists(eventos))
        if sin_eventos and not con_eventos:
            qs = qs.filter(~Exists(eventos))

        # Los verificados primero (#39); dentro de cada grupo, relevancia del texto y nombre.
        qs = qs.con_verificado().distinct()
        qs = qs.order_by('-es_verificado', '-relevance', 'nombre') if q else qs.order_by('-es_verificado', 'nombre')

        # Cercanía (#42): con un punto de partida (latitud + longitud) se calcula la distancia a
        # cada lugar y se ordena por ella (los verificados siguen primero, #39; los que no tienen
        # coordenadas, al final). Con radio_km, además, solo quedan los que están dentro.
        origen = _punto(latitud, longitud)
        if origen:
            max_km = _numero_positivo(radio_km)
            con_distancia = []
            for lugar in qs:
                lugar.distancia_km = None
                if lugar.latitud is not None and lugar.longitud is not None:
                    lugar.distancia_km = geodesic(origen, (float(lugar.latitud), float(lugar.longitud))).km
                if max_km is not None and (lugar.distancia_km is None or lugar.distancia_km > max_km):
                    continue
                con_distancia.append(lugar)
            qs = sorted(con_distancia, key=lambda lugar: (
                not lugar.es_verificado,
                lugar.distancia_km is None,
                lugar.distancia_km or 0,
            ))

        if not include_not_publishable:
            qs = [l for l in qs if l.puede_publicar_contenido]
        elif include_not_publishable and not (request.user and request.user.is_staff):
            # Seguridad: solo admin puede incluir no publicables.
            qs = [l for l in qs if l.puede_publicar_contenido]

        total_count = len(qs)
        start = (page - 1) * page_size
        end = start + page_size
        paged_qs = qs[start:end]
        if not origen:
            # Sin punto de partida válido no hay distancia (el serializador no vuelve a leer la URL).
            for lugar in paged_qs:
                lugar.distancia_km = None

        # Estadísticas (#60): una fila por búsqueda (solo la primera página; «Cargar más» no vuelve
        # a contar), sin datos de quién busca. Los ids que no existen en el catálogo se guardan
        # vacíos (no deben romper la búsqueda).
        if page == 1:
            def existente(modelo, pk):
                return modelo.objects.filter(pk=pk).first() if pk else None

            SearchLog.objects.create(
                query=q,
                provincia=existente(Provincia, provincia_id),
                comunidad_autonoma=existente(ComunidadAutonoma, comunidad_autonoma_id),
                deporte=existente(Deporte, deporte_id),
                sexo=existente(Sexo, sexo_id),
                categoria_edad=existente(CategoriaEdad, categoria_edad_id),
                tipo_competicion=existente(TipoCompeticion, tipo_competicion_id),
                tipo_servicio_oferta=existente(TipoServicioOferta, tipo_servicio_oferta_id),
                tipo_lugar=tipo_lugar if tipo_lugar in dict(Lugar.TIPO_CHOICES) else '',
                result_count=total_count,
            )

        serializer = self.get_serializer_class()(paged_qs, many=True, context={'request': request})
        return Response({
            'count': total_count,
            'page': page,
            'page_size': page_size,
            'results': serializer.data,
        })

    @action(detail=False, methods=['get'], url_path='estadisticas-busqueda', permission_classes=[IsAdminUser])
    def estadisticas_busqueda(self, request):
        if not (request.user and request.user.is_authenticated and request.user.is_staff):
            return Response({'detail': 'No tienes permisos para ver estas estadisticas.'}, status=status.HTTP_403_FORBIDDEN)

        # Filtros (#60): cualquier combinación de dimensiones (mismos nombres de parámetro que en
        # busqueda-avanzada) y un intervalo de fechas. Recortan todos los totales de la respuesta.
        parametros = {
            'provincia': 'provincia_id',
            'comunidad_autonoma': 'comunidad_autonoma_id',
            'deporte': 'deporte_id',
            'tipo_lugar': 'tipo_lugar',
            'tipo_servicio': 'tipo_servicio_oferta_id',
            'genero': 'sexo_id',
            'categoria_edad': 'categoria_edad_id',
            'tipo_competicion': 'tipo_competicion_id',
        }
        valores = {}
        for dimension, parametro in parametros.items():
            valor = request.query_params.get(parametro) or None
            if valor is not None and parametro != 'tipo_lugar' and not valor.isdigit():
                return Response({'detail': f'{parametro} debe ser un número.'}, status=status.HTTP_400_BAD_REQUEST)
            valores[dimension] = valor
        fechas = {}
        for parametro in ('desde', 'hasta'):
            valor = request.query_params.get(parametro)
            if valor:
                try:
                    fechas[parametro] = datetime.date.fromisoformat(valor)
                except ValueError:
                    return Response({'detail': f'{parametro} debe ser una fecha AAAA-MM-DD.'},
                                    status=status.HTTP_400_BAD_REQUEST)
        logs = SearchLog.objects.filtrar(**valores, **fechas)

        # Agrupación libre: ?agrupar_por=provincia,deporte → búsquedas por cada pareja.
        agrupar_por = [d.strip() for d in request.query_params.get('agrupar_por', '').split(',') if d.strip()]
        validas = set(SearchLogQuerySet.DIMENSIONES) | {'dia'}
        desconocidas = [d for d in agrupar_por if d not in validas]
        if desconocidas:
            return Response({'detail': f'agrupar_por no admite: {", ".join(desconocidas)}. '
                                       f'Valores posibles: {", ".join(sorted(validas))}.'},
                            status=status.HTTP_400_BAD_REQUEST)

        def top(dimension):
            filas = [f for f in logs.agrupar(dimension) if f[dimension] is not None]
            return filas[:10]

        top_queries = list(
            logs.exclude(query__isnull=True)
            .exclude(query__exact='')
            .values('query')
            .annotate(total=Count('id'))
            .order_by('-total')[:10]
        )
        serie_diaria = sorted(logs.agrupar('dia'), key=lambda f: f['dia'] or '')

        respuesta = {
            'total_busquedas': logs.count(),
            'top_provincias': top('provincia'),
            'top_deportes': top('deporte'),
            'top_tipos_lugar': top('tipo_lugar'),
            'top_tipos_servicio': top('tipo_servicio'),
            'top_categorias_edad': top('categoria_edad'),
            'top_generos': top('genero'),
            'top_queries': top_queries,
            'serie_diaria': serie_diaria,
        }
        if agrupar_por:
            respuesta['agrupado'] = logs.agrupar(*agrupar_por)
        return Response(respuesta)

    @action(detail=False, methods=['get'], url_path='tipos-lugar')
    def tipos_lugar(self, request):
        tipos = [{'id': value, 'nombre': label} for value, label in Lugar.TIPO_CHOICES]
        return Response(tipos)

class PaginasDeArticulos(PageNumberPagination):
    page_size = 12
    page_query_param = 'pagina'


class ArticuloViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Artículos (#27): solo lectura y solo los publicados, para todos (también el personal:
    los borradores se revisan en el admin). Se buscan por `slug`: /api/articulos/<slug>/.
    """
    queryset = Articulo.objects.publicados().select_related('categoria').prefetch_related('etiquetas')
    permission_classes = [AllowAny]
    lookup_field = 'slug'
    pagination_class = PaginasDeArticulos
    filter_backends = [DjangoFilterBackend]
    filterset_class = ArticuloFilter

    def get_serializer_class(self):
        if self.action == 'list':
            return ArticuloListaSerializer
        return ArticuloSerializer


class FiltrosArticulosView(APIView):
    """Categorías y etiquetas con algún artículo publicado, para los filtros del listado."""
    permission_classes = [AllowAny]

    def get(self, request):
        def con_articulos(modelo):
            return modelo.objects.filter(articulos__estado='publicado').distinct()
        return Response({
            'categorias': CategoriaArticuloSerializer(con_articulos(CategoriaArticulo), many=True).data,
            'etiquetas': EtiquetaArticuloSerializer(con_articulos(EtiquetaArticulo), many=True).data,
        })


class DeporteViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet para listar y recuperar detalles de Deportes.
    """
    queryset = Deporte.objects.all()
    serializer_class = DeporteSerializer
    permission_classes = [AllowAny]

class SexoViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet para listar y recuperar detalles de opciones de Sexo.
    """
    queryset = Sexo.objects.all()
    serializer_class = SexoSerializer
    permission_classes = [AllowAny]

class CategoriaEdadViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet para listar y recuperar detalles de Categorías de Edad.
    """
    queryset = CategoriaEdad.objects.all()
    serializer_class = CategoriaEdadSerializer
    permission_classes = [AllowAny]

class TipoCompeticionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = TipoCompeticion.objects.all()
    serializer_class = TipoCompeticionSerializer
    permission_classes = [AllowAny]

class TipoServicioOfertaViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = TipoServicioOferta.objects.all()
    serializer_class = TipoServicioOfertaSerializer
    permission_classes = [AllowAny]

class ComunidadAutonomaViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet para listar y recuperar detalles de Comunidades Autónomas.
    """
    queryset = ComunidadAutonoma.objects.all()
    serializer_class = ComunidadAutonomaSerializer
    permission_classes = [AllowAny]

class ProvinciaViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet para listar y recuperar detalles de Provincias.
    """
    queryset = Provincia.objects.all()
    serializer_class = ProvinciaSerializer
    permission_classes = [AllowAny]

class AddressSuggestionView(viewsets.ViewSet):
    """
    Vista para obtener sugerencias de dirección con el geocodificador configurado (#47).
    """
    permission_classes = [AllowAny]
    throttle_scope = 'direcciones'  # cada petición llama al proveedor

    @action(detail=False, methods=['get'])
    def search(self, request):
        query = request.query_params.get('query', '')
        if not query:
            return Response({"error": "Parámetro 'query' es requerido."}, status=status.HTTP_400_BAD_REQUEST)

        geolocator = crear_geocodificador()
        error_generico = Response(
            {"error": "No se pudieron obtener sugerencias de dirección. Inténtalo de nuevo más tarde."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
        try:
            # Limitar a 5 resultados para eficiencia y relevancia
            locations = geolocator.geocode(query, exactly_one=False, limit=5, timeout=5)

            if locations:
                suggestions = []
                for loc in locations:
                    suggestions.append({
                        "address": loc.address,
                        "latitude": loc.latitude,
                        "longitude": loc.longitude
                    })
                return Response(suggestions)
            else:
                return Response([]) # Devolver una lista vacía si no hay resultados
        except GeopyError as e:
            # Solo el tipo: el texto de geopy puede llevar la URL, con la dirección buscada y la clave.
            logger.error("Error del proveedor de direcciones (%s)", type(e).__name__)
            return error_generico
        except Exception:
            # El detalle va al log del servidor, nunca al cliente (#11).
            logger.exception("Error al obtener sugerencias de dirección")
            return error_generico

class TipoEventoViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet para listar y recuperar detalles de Tipos de Evento.
    """
    queryset = TipoEvento.objects.all()
    serializer_class = TipoEventoSerializer
    permission_classes = [AllowAny]

class EventoViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet para listar y recuperar detalles de Eventos.
    """
    queryset = Evento.objects.all()
    serializer_class = EventoSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        # El público solo ve eventos sin terminar de lugares publicables; el personal los ve todos (#72).
        qs = super().get_queryset()
        if self.request.user and self.request.user.is_staff:
            return qs
        return qs.vigentes().filter(lugar__in=Lugar.objects.publicables())

class ServicioViewSet(viewsets.ModelViewSet):
    """
    ViewSet para listar y recuperar detalles de Servicios.
    """
    queryset = Servicio.objects.all()
    serializer_class = ServicioSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [AllowAny()]
        return [IsAdminUser()]

class ContactoViewSet(viewsets.ModelViewSet):
    """
    ViewSet para crear y gestionar entradas de Contacto.
    Permite crear (POST), listar (GET), recuperar (GET por ID),
    actualizar (PUT/PATCH) y eliminar (DELETE) contactos.
    """
    queryset = Contacto.objects.all()
    serializer_class = ContactoSerializer
    http_method_names = ['post']
    permission_classes = [AllowAny]  # formulario público
    throttle_scope = 'formularios'

    def list(self, request, *args, **kwargs):
        return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def retrieve(self, request, *args, **kwargs):
        return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)


class SugerenciaViewSet(viewsets.ModelViewSet):
    """
    ViewSet para crear y gestionar entradas de Sugerencia.
    Permite crear (POST), listar (GET), recuperar (GET por ID),
    actualizar (PUT/PATCH) y eliminar (DELETE) sugerencias.
    """
    queryset = Sugerencia.objects.all()
    serializer_class = SugerenciaSerializer
    http_method_names = ['post']
    permission_classes = [AllowAny]  # formulario público
    throttle_scope = 'formularios'

    def list(self, request, *args, **kwargs):
        return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def retrieve(self, request, *args, **kwargs):
        return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)



class SaludView(APIView):
    """Comprobación de estado para el proxy o el orquestador: la API responde y ve la base de datos."""
    permission_classes = [AllowAny]
    throttle_classes = []

    def get(self, request):
        Lugar.objects.exists()
        return Response({'estado': 'ok'})


class RankingView(APIView):
    """Ranking público (#55): deportes y tipos de lugar más buscados y lugares más vistos.

    Filtros (mismos nombres que busqueda-avanzada, todos opcionales): provincia_id, deporte_id,
    tipo_lugar, tipo_servicio_oferta_id y sexo_id («género» = público del lugar, el `Sexo` de sus
    ofertas; nunca un dato de quien busca). `dias` = últimos N días (por defecto 30; `todo` = sin
    límite). Solo cuenta lugares publicables y no devuelve nada de quién busca o visita.
    """
    permission_classes = [AllowAny]
    LIMITE = 10
    DIAS_POR_DEFECTO = 30
    PARAMETROS = {
        # dimensión de SearchLog → parámetro de la URL
        'provincia': 'provincia_id',
        'deporte': 'deporte_id',
        'tipo_lugar': 'tipo_lugar',
        'tipo_servicio': 'tipo_servicio_oferta_id',
        'genero': 'sexo_id',
    }

    def get(self, request):
        valores = {}
        for dimension, parametro in self.PARAMETROS.items():
            valor = request.query_params.get(parametro) or None
            if valor is None:
                continue
            if parametro == 'tipo_lugar':
                if valor not in dict(Lugar.TIPO_CHOICES):
                    return Response({'detail': f'tipo_lugar no válido. Opciones: {", ".join(dict(Lugar.TIPO_CHOICES))}.'},
                                    status=status.HTTP_400_BAD_REQUEST)
            elif not valor.isdigit():
                return Response({'detail': f'{parametro} debe ser un número.'}, status=status.HTTP_400_BAD_REQUEST)
            valores[dimension] = valor

        dias = request.query_params.get('dias') or str(self.DIAS_POR_DEFECTO)
        if dias == 'todo':
            dias = None
        elif dias.isdigit() and 1 <= int(dias) <= 3660:
            dias = int(dias)
        else:
            return Response({'detail': 'dias debe ser un número entre 1 y 3660, o «todo».'},
                            status=status.HTTP_400_BAD_REQUEST)
        hasta = timezone.localdate()
        desde = hasta - datetime.timedelta(days=dias - 1) if dias else None

        # Lo que se busca: SearchLog (#60) con los mismos filtros.
        busquedas = SearchLog.objects.filtrar(desde=desde, hasta=hasta, **valores)

        def top(dimension):
            filas = [f for f in busquedas.agrupar(dimension) if f[dimension] is not None]
            return filas[:self.LIMITE]

        # Lo que se mira: visitas y clics (#46) de los lugares publicables que cumplen los filtros.
        # Los de la oferta, en un solo filter() para que los cumpla una misma oferta activa (como en #43).
        lugares = Lugar.objects.publicables()
        if 'provincia' in valores:
            lugares = lugares.filter(provincia_id=valores['provincia'])
        if 'tipo_lugar' in valores:
            lugares = lugares.filter(tipo=valores['tipo_lugar'])
        filtros_oferta = {
            'ofertas_deportivas__deporte_id': valores.get('deporte'),
            'ofertas_deportivas__tipo_servicio_id': valores.get('tipo_servicio'),
            'ofertas_deportivas__sexo_permitido_id': valores.get('genero'),
        }
        filtros_oferta = {campo: valor for campo, valor in filtros_oferta.items() if valor}
        if filtros_oferta:
            lugares = lugares.filter(ofertas_deportivas__activa=True, **filtros_oferta)

        filas = list(
            InteraccionLugar.objects.entre(desde, hasta)
            .filter(lugar__in=lugares.values('pk'))
            .por_lugar()[:self.LIMITE]
        )
        por_id = Lugar.objects.select_related('provincia').in_bulk([f['lugar'] for f in filas])
        etiquetas_tipo = dict(Lugar.TIPO_CHOICES)
        lugares_mas_vistos = []
        for posicion, fila in enumerate(filas, start=1):
            lugar = por_id[fila['lugar']]
            lugares_mas_vistos.append({
                'posicion': posicion,
                'id': lugar.id,
                'nombre': lugar.nombre,
                'tipo': lugar.tipo,
                'tipo_nombre': etiquetas_tipo.get(lugar.tipo, lugar.tipo),
                'provincia_nombre': lugar.provincia.nombre if lugar.provincia else None,
                'verificado': lugar.verificado,
                'visitas': fila['visitas'],
                'clics': fila['clics'],
            })

        return Response({
            'periodo': {
                'dias': dias,
                'desde': desde.isoformat() if desde else None,
                'hasta': hasta.isoformat(),
            },
            'total_busquedas': busquedas.count(),
            'deportes_mas_buscados': top('deporte'),
            'tipos_lugar_mas_buscados': top('tipo_lugar'),
            'lugares_mas_vistos': lugares_mas_vistos,
        })


class MiLugarViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                     viewsets.GenericViewSet):
    """«Mi espacio» (#72): el gestor con sesión ve y edita solo sus lugares.

    Un lugar de otra persona responde 404 (no se dice si existe); sin sesión, 403.
    """
    serializer_class = MiLugarSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ['get', 'patch', 'head', 'options']

    def get_queryset(self):
        return Lugar.objects.filter(gestor=self.request.user).prefetch_related('ofertas_deportivas').order_by('nombre')


class MiOfertaViewSet(viewsets.ModelViewSet):
    """Ofertas deportivas de un lugar del gestor: listar, crear, editar y borrar (#72)."""
    serializer_class = MiOfertaSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_lugar(self):
        return get_object_or_404(Lugar, pk=self.kwargs['lugar_pk'], gestor=self.request.user)

    def get_queryset(self):
        return OfertaDeportiva.objects.filter(lugar=self.get_lugar()).select_related(
            'deporte', 'sexo_permitido', 'categoria_edad', 'tipo_competicion', 'tipo_servicio'
        ).order_by('deporte__nombre', 'id')

    def perform_create(self, serializer):
        serializer.save(lugar=self.get_lugar())


class AltaLugarView(APIView):
    """Alta de un lugar nuevo por su gestor (#33). Ruta propia y limitada, no un POST en /api/lugares/.

    Hace falta la sesión de una cuenta con el correo confirmado (registro en /api/auth/). El lugar
    queda pendiente de revisión, oculto en el mapa y en la búsqueda, hasta que el personal lo active.
    """
    permission_classes = [IsAuthenticated]
    throttle_scope = 'formularios'

    def post(self, request):
        serializer = AltaLugarSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        lugar = serializer.save()
        return Response(MiLugarSerializer(lugar, context={'request': request}).data, status=status.HTTP_201_CREATED)
