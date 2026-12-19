import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { backendApiBase, backendApiBaseVisible } from '../config';
import { geocodificarDireccion } from '../distancia';
const TAMANO_PAGINA = 20;

const toIdString = (value) => {
    if (value === null || value === undefined || value === '') return '';
    return String(value);
};

// Adapta un lugar de /api/lugares/busqueda-avanzada/ a lo que esperan las tarjetas y el mapa.
const normalizeLugarFromBackend = (rawLugar = {}) => {
    const provinciaObj = rawLugar.provincia && typeof rawLugar.provincia === 'object' ? rawLugar.provincia : null;
    const comunidadObj = rawLugar.comunidad_autonoma && typeof rawLugar.comunidad_autonoma === 'object' ? rawLugar.comunidad_autonoma : null;
    const ofertasBackend = Array.isArray(rawLugar.ofertas_deportivas) ? rawLugar.ofertas_deportivas : [];

    const ofertas = ofertasBackend.map((oferta) => ({
        deporte: toIdString(oferta?.deporte?.id),
        tipo_servicio: toIdString(oferta?.tipo_servicio?.id),
        tipo_competicion: toIdString(oferta?.tipo_competicion?.id),
        sexos: oferta?.sexo_permitido?.id ? [toIdString(oferta.sexo_permitido.id)] : [],
        edades: oferta?.categoria_edad?.id ? [toIdString(oferta.categoria_edad.id)] : [],
        deporte_nombre: oferta?.deporte?.nombre || '',
        tipo_servicio_nombre: oferta?.tipo_servicio?.nombre || '',
        tipo_competicion_nombre: oferta?.tipo_competicion?.nombre || '',
        sexos_nombres: oferta?.sexo_permitido?.opcion ? [oferta.sexo_permitido.opcion] : [],
        edades_nombres: oferta?.categoria_edad?.nombre ? [oferta.categoria_edad.nombre] : [],
    }));

    return {
        ...rawLugar,
        tipoLugar: rawLugar.tipo || '',
        provincia: provinciaObj?.nombre || rawLugar.provincia || '',
        provincia_id: toIdString(provinciaObj?.id || rawLugar.provincia_id),
        comunidad_autonoma_id: toIdString(comunidadObj?.id || rawLugar.comunidad_autonoma_id),
        coordenadas: (rawLugar.latitud !== null && rawLugar.latitud !== undefined && rawLugar.longitud !== null && rawLugar.longitud !== undefined)
            ? { latitude: Number(rawLugar.latitud), longitude: Number(rawLugar.longitud) }
            : null,
        instagram: rawLugar.instagram_link || rawLugar.instagram || '',
        twitter: rawLugar.x_link || rawLugar.twitter || '',
        mail: rawLugar.email || rawLugar.mail || '',
        // Kilómetros desde el punto de partida (#42); null sin punto de partida.
        distancia_km: rawLugar.distance_from_query_point ?? null,
        ofertas,
    };
};

/**
 * Filtros de búsqueda y resultados de /api/lugares/busqueda-avanzada/ (de 20 en 20).
 * Cada cambio de filtro, texto, origen o distancia relanza la búsqueda desde la primera página.
 */
export default function useBusquedaLugares({ comunidadesAutonomas, provincias }) {
    const [filteredLugares, setFilteredLugares] = useState([]);
    const [currentSearchPage, setCurrentSearchPage] = useState(1);
    const [hasMoreLugares, setHasMoreLugares] = useState(false);
    const [error, setError] = useState(null);
    const [totalLugares, setTotalLugares] = useState(0);
    const [buscando, setBuscando] = useState(true);
    // La ubicación escrita en la portada se busca a la vez que los lugares: hasta que acaban las dos,
    // la pantalla dice «Buscando…» y no «sin resultados».
    const [buscandoUbicacion, setBuscandoUbicacion] = useState(false);
    // Qué ha pasado con esa ubicación: no encontrada o fallo.
    const [avisoUbicacion, setAvisoUbicacion] = useState('');

    const [searchTerm, setSearchTerm] = useState('');
    const [selectedDeportes, setSelectedDeportes] = useState([]);
    const [selectedComunidad, setSelectedComunidad] = useState('');
    const [selectedProvincia, setSelectedProvincia] = useState('');
    const [selectedSexo, setSelectedSexo] = useState('');
    const [selectedAge, setSelectedAge] = useState('');
    const [selectedEventos, setSelectedEventos] = useState('');
    const [selectedTipoEvento, setSelectedTipoEvento] = useState('');
    const [selectedTipoCompeticion, setSelectedTipoCompeticion] = useState('');
    const [selectedTipoLugar, setSelectedTipoLugar] = useState('');
    const [selectedTipoServicio, setSelectedTipoServicio] = useState('');
    // Perfil del lugar (#43): servicio de la instalación y «solo accesibles».
    const [selectedServicioLugar, setSelectedServicioLugar] = useState('');
    const [soloAccesibles, setSoloAccesibles] = useState(false);

    // Punto de partida (#42): coordenadas, texto de la dirección y si es la ubicación del navegador.
    const [locationCoordinates, setLocationCoordinates] = useState(null);
    const [selectedDistance, setSelectedDistance] = useState('');
    const [selectedLocation, setSelectedLocation] = useState('');
    const [origenEsMiUbicacion, setOrigenEsMiUbicacion] = useState(false);

    const filteredProvinciasByComunidad = useMemo(() => {
        if (!selectedComunidad) {
            return provincias;
        }
        const comunidadId = comunidadesAutonomas.find(c => c.nombre === selectedComunidad)?.id;
        if (!comunidadId) {
            return provincias;
        }
        return provincias.filter(p => p.comunidad_autonoma_id === comunidadId);
    }, [selectedComunidad, comunidadesAutonomas, provincias]);

    const filters = useMemo(() => ({
        deporte: selectedDeportes[0] || '',
        provincia: selectedProvincia || '',
        comunidad: selectedComunidad || '',
        sexo: selectedSexo || '',
        edad: selectedAge || '',
        eventos: selectedEventos || '',
        tipoEvento: selectedTipoEvento || '',
        tipoCompeticion: selectedTipoCompeticion || '',
        tipoLugar: selectedTipoLugar || '',
        tipoServicio: selectedTipoServicio || '',
        servicioLugar: selectedServicioLugar || '',
        accesible: soloAccesibles,
    }), [
        selectedDeportes,
        selectedProvincia,
        selectedComunidad,
        selectedSexo,
        selectedAge,
        selectedEventos,
        selectedTipoEvento,
        selectedTipoCompeticion,
        selectedTipoLugar,
        selectedTipoServicio,
        selectedServicioLugar,
        soloAccesibles,
    ]);

    // Número de la última búsqueda lanzada. Cada tecla lanza una, y una respuesta antigua puede llegar
    // después de la nueva: se descarta, para que los resultados sean siempre los del filtro actual.
    const ultimaBusquedaRef = useRef(0);

    // reset = true: primera página (filtros nuevos); false: siguiente página («Cargar más lugares»).
    const fetchFilteredLugares = useCallback(async (reset = false) => {
        const page = reset ? 1 : currentSearchPage + 1;
        ultimaBusquedaRef.current += 1;
        const busqueda = ultimaBusquedaRef.current;
        setBuscando(true);

        try {
            const params = new URLSearchParams();
            params.set('page', String(page));
            params.set('page_size', String(TAMANO_PAGINA));

            if (searchTerm) params.set('q', searchTerm);
            if (filters.provincia) params.set('provincia_id', String(filters.provincia));
            if (filters.comunidad) {
                const comunidadId = comunidadesAutonomas.find(c => c.nombre === filters.comunidad)?.id;
                if (comunidadId) params.set('comunidad_autonoma_id', String(comunidadId));
            }
            if (filters.deporte) params.set('deporte_id', String(filters.deporte));
            if (filters.sexo) params.set('sexo_id', String(filters.sexo));
            if (filters.edad) params.set('categoria_edad_id', String(filters.edad));
            if (filters.eventos === 'con') params.set('con_eventos', 'true');
            if (filters.eventos === 'sin') params.set('sin_eventos', 'true');
            if (filters.tipoEvento) params.set('tipo_evento_id', String(filters.tipoEvento));
            if (filters.tipoCompeticion) params.set('tipo_competicion_id', String(filters.tipoCompeticion));
            if (filters.tipoServicio) params.set('tipo_servicio_oferta_id', String(filters.tipoServicio));
            if (filters.tipoLugar) params.set('tipo_lugar', String(filters.tipoLugar));
            if (filters.servicioLugar) params.set('servicio_id', String(filters.servicioLugar));
            if (filters.accesible) params.set('accesible', 'true');
            // Con punto de partida, el backend ordena por distancia; el radio, si lo hay, recorta.
            if (locationCoordinates) {
                params.set('latitud', String(locationCoordinates.latitude));
                params.set('longitud', String(locationCoordinates.longitude));
                if (selectedDistance) params.set('radio_km', String(selectedDistance));
            }

            const response = await fetch(`${backendApiBase}/api/lugares/busqueda-avanzada/?${params.toString()}`);
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            const payload = await response.json();
            if (busqueda !== ultimaBusquedaRef.current) return;
            const rawResults = Array.isArray(payload.results) ? payload.results : [];
            const results = rawResults.map(normalizeLugarFromBackend);
            const total = Number.isFinite(payload.count) ? payload.count : results.length;

            setError(null);
            setFilteredLugares(prev => reset ? results : [...prev, ...results]);
            setCurrentSearchPage(page);
            setTotalLugares(total);
            setHasMoreLugares(page * TAMANO_PAGINA < total);
            setBuscando(false);
        } catch (e) {
            if (busqueda !== ultimaBusquedaRef.current) return;
            console.error('Fallo en búsqueda avanzada backend:', e);
            setFilteredLugares([]);
            setCurrentSearchPage(1);
            setTotalLugares(0);
            setHasMoreLugares(false);
            setBuscando(false);
            let mensaje = navigator.onLine
                ? 'No se ha podido hacer la búsqueda. Comprueba tu conexión e inténtalo de nuevo en unos minutos.'
                : 'No hay conexión a internet. La búsqueda se repetirá sola cuando vuelva.';
            if (import.meta.env.DEV) {
                mensaje += ` (Desarrollo: comprueba que Django está en ejecución en ${backendApiBaseVisible}.)`;
            }
            setError(mensaje);
        }
    }, [
        currentSearchPage,
        filters,
        searchTerm,
        comunidadesAutonomas,
        selectedDistance,
        locationCoordinates,
    ]);

    // Siempre la última versión de fetchFilteredLugares, sin que el efecto de abajo dependa de ella:
    // cambia con cada página cargada, y si el efecto la tuviera como dependencia, «cargar más»
    // volvería a la primera página.
    const fetchFilteredLugaresRef = useRef(fetchFilteredLugares);
    useEffect(() => {
        fetchFilteredLugaresRef.current = fetchFilteredLugares;
    }, [fetchFilteredLugares]);

    // Nueva búsqueda (desde la primera página) cuando cambian filtros, texto, origen o distancia
    useEffect(() => {
        fetchFilteredLugaresRef.current(true);
    }, [filters, searchTerm, selectedDistance, locationCoordinates]);

    // Si la búsqueda falló, se repite al volver la conexión (#54).
    useEffect(() => {
        if (!error) return undefined;
        const repetir = () => fetchFilteredLugaresRef.current(true);
        window.addEventListener('online', repetir);
        return () => window.removeEventListener('online', repetir);
    }, [error]);

    const onLoadMore = useCallback(() => fetchFilteredLugares(false), [fetchFilteredLugares]);
    const reintentar = useCallback(() => fetchFilteredLugaresRef.current(true), []);

    // Número de la última ubicación pedida en la portada: si mientras se busca se cambia el punto
    // de partida o se limpian los filtros, la respuesta ya no vale.
    const ultimaUbicacionRef = useRef(0);
    const olvidarUbicacionPedida = useCallback(() => {
        ultimaUbicacionRef.current += 1;
        setBuscandoUbicacion(false);
        setAvisoUbicacion('');
    }, []);

    const resetFilters = useCallback(() => {
        olvidarUbicacionPedida();
        setSearchTerm('');
        setSelectedDeportes([]);
        setSelectedComunidad('');
        setSelectedProvincia('');
        setSelectedSexo('');
        setSelectedAge('');
        setSelectedEventos('');
        setSelectedTipoEvento('');
        setSelectedTipoCompeticion('');
        setSelectedTipoLugar('');
        setSelectedTipoServicio('');
        setSelectedServicioLugar('');
        setSoloAccesibles(false);
        setSelectedDistance('');
        setSelectedLocation('');
        setLocationCoordinates(null);
        setOrigenEsMiUbicacion(false);
        setCurrentSearchPage(1);
    }, [olvidarUbicacionPedida]);

    // Fija (o quita, con coords = null) el punto de partida de la búsqueda.
    const setOrigen = useCallback(({ coords, texto = '', esMiUbicacion = false }) => {
        olvidarUbicacionPedida();
        setLocationCoordinates(coords || null);
        setSelectedLocation(texto);
        setOrigenEsMiUbicacion(Boolean(coords) && esMiUbicacion);
    }, [olvidarUbicacionPedida]);

    const handleFilterChange = useCallback((e) => {
        const { name, value } = e.target;
        switch (name) {
            case 'deporte':
                setSelectedDeportes(value ? [value] : []);
                break;
            case 'searchTerm':
                setSearchTerm(value);
                break;
            case 'provincia':
                setSelectedProvincia(value);
                break;
            case 'comunidad':
                setSelectedComunidad(value);
                setSelectedProvincia('');
                break;
            case 'sexo':
                setSelectedSexo(value);
                break;
            case 'edad':
                setSelectedAge(value);
                break;
            case 'eventos':
                setSelectedEventos(value);
                break;
            case 'tipoEvento':
                setSelectedTipoEvento(value);
                break;
            case 'tipoCompeticion':
                setSelectedTipoCompeticion(value);
                break;
            case 'tipoLugar':
                setSelectedTipoLugar(value);
                break;
            case 'tipoServicio':
                setSelectedTipoServicio(value);
                break;
            case 'servicioLugar':
                setSelectedServicioLugar(value);
                break;
            case 'accesible':
                setSoloAccesibles(e.target.checked);
                break;
            default:
                break;
        }
    }, []);

    // Búsqueda desde la portada: tipo de lugar, deporte y, si hay, ubicación (el backend la
    // geocodifica con Nominatim; los resultados salen ordenados por distancia). Empieza de cero: los
    // filtros de una búsqueda anterior no se ven en la portada.
    const buscarDesdePortada = useCallback(({ tipoLugar, deporte, ubicacion }) => {
        const lugar = ubicacion.trim();
        resetFilters();
        setSelectedTipoLugar(tipoLugar);
        setSelectedDeportes(deporte ? [deporte] : []);
        setSelectedLocation(lugar);
        if (!lugar) return;

        const pedida = ultimaUbicacionRef.current;
        setBuscandoUbicacion(true);
        geocodificarDireccion(lugar)
            .then(coords => {
                if (pedida !== ultimaUbicacionRef.current) return;
                setBuscandoUbicacion(false);
                if (coords) {
                    // El punto nuevo lanza otra búsqueda: sin hueco entre las dos, «sin resultados» no parpadea.
                    setBuscando(true);
                    setLocationCoordinates({ latitude: coords.latitude, longitude: coords.longitude });
                } else {
                    setAvisoUbicacion(`No encontramos «${lugar}», así que no hemos tenido en cuenta la ubicación. Prueba en «Cerca de» con la calle y la ciudad, o elige una provincia.`);
                }
            })
            .catch(e => {
                if (pedida !== ultimaUbicacionRef.current) return;
                setBuscandoUbicacion(false);
                console.error('No se ha podido geocodificar la ubicación de la portada:', e);
                setAvisoUbicacion(`No hemos podido buscar «${lugar}», así que no hemos tenido en cuenta la ubicación. Inténtalo de nuevo en «Cerca de» o elige una provincia.`);
            });
    }, [resetFilters]);

    return {
        filteredLugares,
        hasMoreLugares,
        onLoadMore,
        totalLugares,
        buscando: buscando || buscandoUbicacion,
        error,
        reintentar,
        avisoUbicacion,
        searchTerm, setSearchTerm,
        selectedDeportes, setSelectedDeportes,
        selectedComunidad, setSelectedComunidad,
        selectedProvincia, setSelectedProvincia,
        selectedSexo, setSelectedSexo,
        selectedAge, setSelectedAge,
        selectedEventos, setSelectedEventos,
        selectedTipoEvento, setSelectedTipoEvento,
        selectedTipoCompeticion, setSelectedTipoCompeticion,
        selectedTipoLugar, setSelectedTipoLugar,
        selectedTipoServicio, setSelectedTipoServicio,
        selectedServicioLugar, setSelectedServicioLugar,
        soloAccesibles, setSoloAccesibles,
        selectedDistance, setSelectedDistance,
        selectedLocation, setSelectedLocation,
        locationCoordinates, setLocationCoordinates,
        origenEsMiUbicacion, setOrigen,
        filteredProvinciasByComunidad,
        resetFilters,
        handleFilterChange,
        buscarDesdePortada,
    };
}
