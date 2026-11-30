import React, { useState, useEffect, useMemo, useCallback, useRef } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';

import MainContent from './MainContent.jsx';
import PlaceDetailModal from './PlaceDetailModal.jsx';
import EntityRegistrationModal from './EntityRegistrationModal.jsx';
import Header from './Header.jsx';
import Proximamente from './pages/Proximamente.jsx';

import appLogo from './assets/logo.png';

const backendApiBase = process.env.REACT_APP_BACKEND_API_BASE ?? 'http://127.0.0.1:8000';

const toIdString = (value) => {
    if (value === null || value === undefined || value === '') return '';
    return String(value);
};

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
        ofertas,
    };
};

function App() {
    const [filteredLugares, setFilteredLugares] = useState([]);
    // Paginación de resultados de backend
    const [currentSearchPage, setCurrentSearchPage] = useState(1);
    const [searchPageSize] = useState(20);
    const [, setSearchTotalCount] = useState(0);
    const [hasMoreLugares, setHasMoreLugares] = useState(false);
    const [deportes, setDeportes] = useState([]);
    const [provincias, setProvincias] = useState([]);
    const [comunidadesAutonomas, setComunidadesAutonomas] = useState([]);
    const [sexoOptions, setSexoOptions] = useState([]);
    const [edadOptions, setEdadOptions] = useState([]);
    const [tipoEventoOptions, setTipoEventoOptions] = useState([]);
    const [tipoCompeticionOptions, setTipoCompeticionOptions] = useState([]);
    const [tiposLugar, setTiposLugar] = useState([]);
    const [tiposServicio, setTiposServicio] = useState([]);
    const [error, setError] = useState(null);
    const [submissionMessage, setSubmissionMessage] = useState({ text: '', type: '' });
    const [activeView, setActiveView] = useState('list');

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

    const [userLocation, setUserLocation] = useState(null);
    const [locationCoordinates, setLocationCoordinates] = useState(null);
    const [selectedDistance, setSelectedDistance] = useState('');
    const [selectedLocation, setSelectedLocation] = useState('');

    const [showSuggestPlaceModal, setShowSuggestPlaceModal] = useState(false);
    const [showPlaceDetailModal, setShowPlaceDetailModal] = useState(false);
    const [showContactModal, setShowContactModal] = useState(false);
    const [selectedPlace, setSelectedPlace] = useState(null);
    const [showEntityRegistrationModal, setShowEntityRegistrationModal] = useState(false);

    const [suggestedPlaceName, setSuggestedPlaceName] = useState('');
    const [suggestedPlaceLocation, setSuggestedPlaceLocation] = useState('');
    const [suggestedPlaceSports, setSuggestedPlaceSports] = useState([]);
    const [suggestedPlaceComments, setSuggestedPlaceComments] = useState('');
    const [suggestedPlaceContact, setSuggestedPlaceContact] = useState('');
    const [suggestedPlacePhone, setSuggestedPlacePhone] = useState('');
    const [suggestedPlaceWeb, setSuggestedPlaceWeb] = useState('');
    const [suggestedPlaceInstagram, setSuggestedPlaceInstagram] = useState('');
    const [suggestedPlaceTwitter, setSuggestedPlaceTwitter] = useState('');

    useEffect(() => {
        const fetchCatalogosBackend = async () => {
            try {
                const endpoints = [
                    'deportes',
                    'provincias',
                    'comunidades-autonomas',
                    'sexos',
                    'categorias-edad',
                    'tipos-evento',
                    'tipos-competicion',
                    'tipos-servicio-oferta',
                    'lugares/tipos-lugar',
                ];

                const responses = await Promise.all(
                    endpoints.map(ep => fetch(`${backendApiBase}/api/${ep}/`))
                );

                const failed = responses.find(r => !r.ok);
                if (failed) {
                    throw new Error(`Error cargando catalogos (HTTP ${failed.status})`);
                }

                const [
                    deportesData,
                    provinciasData,
                    comunidadesData,
                    sexosData,
                    categoriasData,
                    tiposEventoData,
                    tiposCompeticionData,
                    tiposServicioData,
                    tiposLugarData,
                ] = await Promise.all(responses.map(r => r.json()));

                setDeportes(deportesData || []);
                setProvincias((provinciasData || []).map(p => ({
                    id: p.id,
                    nombre: p.nombre,
                    comunidad_autonoma_id: p.comunidad_autonoma?.id ?? '',
                })));
                setComunidadesAutonomas(comunidadesData || []);
                setSexoOptions((sexosData || []).map(s => ({ id: s.id, nombre: s.opcion || s.nombre || '' })));
                setEdadOptions(categoriasData || []);
                setTipoEventoOptions(tiposEventoData || []);
                setTipoCompeticionOptions(tiposCompeticionData || []);
                setTiposServicio(tiposServicioData || []);
                setTiposLugar(tiposLugarData || []);
            } catch (e) {
                console.error('Error cargando catálogos backend:', e);
            }
        };

        fetchCatalogosBackend();
    }, []);

    const deporteIdToNameMap = useMemo(() => Object.fromEntries(deportes.map(d => [d.id, d.nombre])), [deportes]);
    const provinciaIdToNameMap = useMemo(() => Object.fromEntries(provincias.map(p => [p.id, p.nombre])), [provincias]);
    const comunidadAutonomaIdToNameMap = useMemo(() => Object.fromEntries(comunidadesAutonomas.map(c => [c.id, c.nombre])), [comunidadesAutonomas]);
    const sexoIdToNameMap = useMemo(() => Object.fromEntries(sexoOptions.map(s => [s.id, s.nombre])), [sexoOptions]);
    const edadIdToNameMap = useMemo(() => Object.fromEntries(edadOptions.map(e => [e.id, e.nombre])), [edadOptions]);
    
    const genderOptions = sexoOptions.map(s => s.nombre);
    const ageOptions = useMemo(() => [...new Set(edadOptions.map(e => e.nombre))].sort(), [edadOptions]);
    const uniqueComunidadesAutonomas = useMemo(() => [...new Set(comunidadesAutonomas.map(c => c.nombre))].sort(), [comunidadesAutonomas]);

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
        selectedTipoServicio
    ]);

    // Nueva función para cargar lugares filtrados desde backend Django
    const fetchFilteredLugares = useCallback(async (reset = false) => {
        const page = reset ? 1 : currentSearchPage + 1;

        try {
            const params = new URLSearchParams();
            params.set('page', String(page));
            params.set('page_size', String(searchPageSize));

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
            if (selectedDistance && locationCoordinates) {
                params.set('radio_km', String(selectedDistance));
                params.set('latitud', String(locationCoordinates.latitude));
                params.set('longitud', String(locationCoordinates.longitude));
            }

            const response = await fetch(`${backendApiBase}/api/lugares/busqueda-avanzada/?${params.toString()}`);
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            const payload = await response.json();
            const rawResults = Array.isArray(payload.results) ? payload.results : [];
            const results = rawResults.map(normalizeLugarFromBackend);
            const total = Number.isFinite(payload.count) ? payload.count : results.length;

            setFilteredLugares(prev => reset ? results : [...prev, ...results]);
            setCurrentSearchPage(page);
            setSearchTotalCount(total);
            setHasMoreLugares(page * searchPageSize < total);
        } catch (e) {
            console.error('Fallo en búsqueda avanzada backend:', e);
            setFilteredLugares([]);
            setCurrentSearchPage(1);
            setSearchTotalCount(0);
            setHasMoreLugares(false);
            setError(
                'No se ha podido conectar con el backend de búsqueda. ' +
                'Comprueba que Django está en ejecución en http://127.0.0.1:8000.'
            );
        }
    }, [
        currentSearchPage,
        searchPageSize,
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

    const resetFilters = useCallback(() => {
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
        setSelectedDistance('');
        setSelectedLocation('');
        setUserLocation(null);
        setLocationCoordinates(null);
        setCurrentSearchPage(1);
        setSearchTotalCount(0);
    }, []);

    const closeModals = useCallback(() => {
        setShowPlaceDetailModal(false);
        setShowContactModal(false);
        setShowSuggestPlaceModal(false);
        setSubmissionMessage({ text: '', type: '' });
        setSelectedPlace(null);
    }, []);

    const handlePlaceClick = useCallback((place) => {
        setSelectedPlace(place);
        setShowPlaceDetailModal(true);
    }, []);

    const handleGetLocation = useCallback(() => {
        if (navigator.geolocation) {
            navigator.geolocation.getCurrentPosition(
                (position) => {
                    const userCoords = {
                        latitude: position.coords.latitude,
                        longitude: position.coords.longitude,
                    };
                    setUserLocation(userCoords);
                    setLocationCoordinates(userCoords);
                    setSubmissionMessage({ text: 'Ubicación actual obtenida.', type: 'success' });
                },
                (err) => {
                    setSubmissionMessage({ text: 'Error al obtener la ubicación.', type: 'error' });
                }
            );
        } else {
            setSubmissionMessage({ text: 'Geolocalización no es compatible con este navegador.', type: 'error' });
        }
    }, []);

    const handleSuggestPlace = async (e) => {
        e.preventDefault();
        closeModals();
        setSubmissionMessage({ text: 'Enviando sugerencia...', type: 'info' });

        try {
            const suggestionData = {
                name: suggestedPlaceName,
                address: suggestedPlaceLocation,
                description: [
                    suggestedPlaceComments,
                    suggestedPlaceSports.length ? `Deportes: ${suggestedPlaceSports.join(', ')}` : '',
                    suggestedPlaceContact ? `Contacto: ${suggestedPlaceContact}` : '',
                ].filter(Boolean).join(' | '),
            };

            const response = await fetch(`${backendApiBase}/api/sugerencias/`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(suggestionData),
            });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);

            setSubmissionMessage({ text: '¡Sugerencia enviada con éxito! Gracias por tu colaboración.', type: 'success' });
            setSuggestedPlaceName('');
            setSuggestedPlaceLocation('');
            setSuggestedPlaceSports([]);
            setSuggestedPlaceComments('');
        } catch (e) {
            setSubmissionMessage({ text: `Error al enviar la sugerencia: ${e.message}`, type: 'error' });
        }
    };

    const handleContactSubmit = async (email, message) => {
        setSubmissionMessage({ text: 'Enviando mensaje...', type: 'info' });
        try {
            const contactData = {
                name: 'Usuario Deporteca',
                email,
                subject: 'Contacto desde frontend',
                message,
            };

            const response = await fetch(`${backendApiBase}/api/contactos/`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(contactData),
            });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);

            setSubmissionMessage({ text: '¡Mensaje enviado! Gracias por contactarnos.', type: 'success' });
            setTimeout(() => setShowContactModal(false), 2000);
        } catch (e) {
            setSubmissionMessage({ text: `Error al enviar el mensaje: ${e.message}`, type: 'error' });
        }
    };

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
            default:
                break;
        }
    }, [
        setSelectedDeportes,
        setSelectedProvincia,
        setSelectedComunidad,
        setSelectedSexo,
        setSelectedAge,
        setSelectedEventos,
        setSelectedTipoEvento,
        setSelectedTipoCompeticion,
        setSelectedTipoLugar,
        setSelectedTipoServicio
    ]);

    const commonProps = {
        deportes,
        provincias,
        comunidadesAutonomas,
        sexoOptions,
        edadOptions,
        filteredLugares,
        closeModals,
        handlePlaceClick,
        searchTerm,
        setSearchTerm,
        selectedDeportes,
        setSelectedDeportes,
        selectedComunidad,
        setSelectedComunidad,
        selectedProvincia,
        setSelectedProvincia,
        selectedSexo,
        setSelectedSexo,
        selectedAge,
        setSelectedAge,
        selectedEventos,
        setSelectedEventos,
        selectedTipoEvento,
        setSelectedTipoEvento,
        selectedTipoCompeticion,
        setSelectedTipoCompeticion,
        selectedTipoServicio,
        setSelectedTipoServicio,
        userLocation,
        handleGetLocation,
        selectedDistance,
        setSelectedDistance,
        selectedLocation,
        setSelectedLocation,
        suggestedPlaceContact,
        setSuggestedPlaceContact,
        suggestedPlacePhone,
        setSuggestedPlacePhone,
        locationCoordinates,
        setLocationCoordinates,
        resetFilters,
        activeView,
        setActiveView,
        deporteIdToNameMap,
        provinciaIdToNameMap,
        comunidadAutonomaIdToNameMap,
        sexoIdToNameMap,
        edadIdToNameMap,
        genderOptions,
        ageOptions,
        uniqueComunidadesAutonomas,
        tipoEventoOptions,
        tipoCompeticionOptions,
        filteredProvinciasByComunidad,
        getLogoSrc: (place) => place.logo_url && typeof place.logo_url === 'string' && place.logo_url.startsWith('http') ? place.logo_url : appLogo,
        showPlaceDetailModal,
        selectedPlace,
        showContactModal,
        setShowContactModal,
        handleContactSubmit,
        submissionMessage: submissionMessage.text || '',
        showSuggestPlaceModal,
        setShowSuggestPlaceModal,
        handleSuggestPlace,
        suggestedPlaceName,
        setSuggestedPlaceName,
        suggestedPlaceLocation,
        setSuggestedPlaceLocation,
        suggestedPlaceSports,
        setSuggestedPlaceSports,
        suggestedPlaceComments,
        setSuggestedPlaceComments,
        suggestedPlaceWeb,
        setSuggestedPlaceWeb,
        suggestedPlaceInstagram,
        setSuggestedPlaceInstagram,
        suggestedPlaceTwitter,
        setSuggestedPlaceTwitter,
        filters,
        handleFilterChange,
        tiposLugar,
        tiposServicio,
    };

    const [showLanding, setShowLanding] = useState(true);
    const [landingService, setLandingService] = useState('');
    const [landingSport, setLandingSport] = useState('');
    const [landingLocation, setLandingLocation] = useState('');

    // modoMapa llega como argumento: el estado de React no se actualiza a tiempo dentro del mismo clic.
    const handleLandingSearch = (modoMapa = false) => {
        setSelectedTipoLugar(landingService);
        setSelectedDeportes(landingSport ? [landingSport] : []);
        setSelectedLocation(landingLocation);
        setShowLanding(false);
        setActiveView(modoMapa ? 'map' : 'list');
        if (landingLocation) {
            fetch(`https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(landingLocation)}&limit=1`)
                .then(res => res.json())
                .then(data => {
                    if (data && data[0]) {
                        setLocationCoordinates({
                            latitude: parseFloat(data[0].lat),
                            longitude: parseFloat(data[0].lon)
                        });
                    }
                });
        }
    };

    // Página de inicio: buscador inicial, carga, error o resultados (#24: el menú va por encima de todas).
    let inicio;
    if (showLanding) {
        inicio = (
            <div className="min-h-[calc(100vh-4.5rem)] bg-gray-100 flex flex-col items-center justify-center font-sans p-4">
                <div className="bg-white rounded-2xl shadow-xl p-8 w-full max-w-md flex flex-col gap-6">
                    <div className="flex flex-col items-center mb-2">
                        <img src={appLogo} alt="Logo" className="h-20 mb-2" />
                        <span className="text-[2.5rem] font-exo font-light text-[#222e3a] tracking-wide" style={{ fontFamily: "'Exo', sans-serif", letterSpacing: '0.04em' }}>
                            DEPORTECA
                        </span>
                        <span className="text-sm font-exo text-[#4f5b7a]" style={{ fontFamily: "'Exo', sans-serif", fontWeight: 400, letterSpacing: '0.03em', marginTop: '2px' }}>
                            tu deporte, tu lugar
                        </span>
                    </div>
                    <div className="flex flex-col gap-4">
                        <label className="text-gray-700 font-medium">¿Qué tipo de lugar estás buscando?</label>
                        <select
                            value={landingService}
                            onChange={e => setLandingService(e.target.value)}
                            className="border rounded-xl px-4 py-2"
                        >
                            <option value="">Selecciona tipo de lugar</option>
                            {(tiposLugar || []).map(opt => (
                                <option key={opt.id} value={opt.id}>{opt.nombre}</option>
                            ))}
                        </select>
                        <label className="text-gray-700 font-medium">¿Qué deporte?</label>
                        <select
                            value={landingSport}
                            onChange={e => setLandingSport(e.target.value)}
                            className="border rounded-xl px-4 py-2"
                        >
                            <option value="">Selecciona deporte</option>
                            {(deportes || []).map(dep => (
                                <option key={dep.id} value={dep.id}>{dep.nombre}</option>
                            ))}
                        </select>
                        <label className="text-gray-700 font-medium">¿Dónde?</label>
                        <input
                            type="text"
                            value={landingLocation}
                            onChange={e => setLandingLocation(e.target.value)}
                            placeholder="Introduce una ubicación (opcional)"
                            className="border rounded-xl px-4 py-2"
                        />
                        <div className="flex flex-col gap-2 mt-2">
                            <button
                                className="bg-blue-600 text-white font-bold py-2 px-4 rounded-xl hover:bg-blue-700 transition-colors"
                                onClick={() => handleLandingSearch(false)}
                            >
                                Buscar
                            </button>
                            <button
                                className="bg-gray-300 text-gray-900 font-bold py-2 px-4 rounded-xl hover:bg-gray-400 transition-colors"
                                onClick={() => handleLandingSearch(true)}
                            >
                                Navegar por el mapa
                            </button>
                            <button
                                className="bg-emerald-600 text-white font-bold py-2 px-4 rounded-xl hover:bg-emerald-700 transition-colors"
                                onClick={() => setShowEntityRegistrationModal(true)}
                            >
                                Soy una entidad: quiero registrarme
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        );
    } else if (error) {
        inicio = (
            <div className="flex items-center justify-center min-h-screen bg-red-50 p-8">
                <div className="bg-white p-6 rounded-lg shadow-md text-center">
                    <p className="text-red-600 font-semibold mb-2">Ha ocurrido un error:</p>
                    <p className="text-gray-700">{error}</p>
                </div>
            </div>
        );
    } else {
        inicio = (
            <MainContent
                {...commonProps}
                filteredLugares={filteredLugares}
                onLoadMore={() => fetchFilteredLugares(false)}
                hasMoreLugares={hasMoreLugares}
                deportes={deportes}
                setShowPlaceDetailModal={setShowPlaceDetailModal}
                tiposLugar={tiposLugar}
                tiposServicio={commonProps.tiposServicio}
            />
        );
    }

    return (
        <>
            <Header
                onInicio={() => setShowLanding(true)}
                onShowEntityRegistration={() => setShowEntityRegistrationModal(true)}
            />
            <Routes>
                <Route path="/" element={inicio} />
                <Route path="/ranking" element={<Proximamente titulo="Ranking" />} />
                <Route path="/articulos" element={<Proximamente titulo="Artículos" />} />
                <Route path="/contacto" element={<Proximamente titulo="Contacto" />} />
                <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
            {/* Modal de detalle de lugar */}
            {showPlaceDetailModal && (
                <PlaceDetailModal
                    lugar={selectedPlace}
                    onClose={() => setShowPlaceDetailModal(false)}
                    deporteIdToNameMap={deporteIdToNameMap}
                />
            )}
            <EntityRegistrationModal
                isOpen={showEntityRegistrationModal}
                onClose={() => setShowEntityRegistrationModal(false)}
            />
        </>
    );
}

export default App;