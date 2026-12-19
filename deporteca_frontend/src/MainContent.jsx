import React, { useEffect, useMemo, useRef, useState } from 'react';
import LugarCard from './LugarCard';
import MapComponent from './MapComponent';
import OrigenBusqueda from './OrigenBusqueda';
import SinResultados from './SinResultados';
import { Mensaje, claseBoton } from './cuenta/ui';

const VISTAS = [
    { id: 'list', texto: 'Lista' },
    { id: 'map', texto: 'Mapa' },
];

function MainContent(props) {
    const {
        filteredLugares = [],
        handleFilterChange = null,
        searchTerm = '',
        setSearchTerm = () => {},
        selectedDeportes = [],
        setSelectedDeportes = () => {},
        deportes = [],
        comunidadesAutonomas = [],
        selectedComunidad = '',
        setSelectedComunidad = () => {},
        provincias = [],
        filteredProvinciasByComunidad = [],
        selectedProvincia = '',
        setSelectedProvincia = () => {},
        tiposLugar = [],
        selectedTipoLugar = '',
        setSelectedTipoLugar = () => {},
        tiposServicio = [],
        selectedTipoServicio = '',
        setSelectedTipoServicio = () => {},
        sexoOptions = [],
        selectedSexo = '',
        setSelectedSexo = () => {},
        edadOptions = [],
        selectedAge = '',
        setSelectedAge = () => {},
        selectedEventos = '',
        setSelectedEventos = () => {},
        tipoEventoOptions = [],
        selectedTipoEvento = '',
        setSelectedTipoEvento = () => {},
        tipoCompeticionOptions = [],
        selectedTipoCompeticion = '',
        setSelectedTipoCompeticion = () => {},
        serviciosLugar = [],
        selectedServicioLugar = '',
        setSelectedServicioLugar = () => {},
        soloAccesibles = false,
        setSoloAccesibles = () => {},
        selectedLocation = '',
        locationCoordinates = null,
        origenEsMiUbicacion = false,
        setOrigen = () => {},
        selectedDistance = '',
        setSelectedDistance = () => {},
        resetFilters = () => {},
        activeView = 'list',
        setActiveView = () => {},
        handlePlaceClick = () => {},
        hasMoreLugares = false,
        onLoadMore = () => {},
        totalLugares = 0,
        buscando = false,
        error = null,
        reintentar = () => {},
        avisoUbicacion = '',
        falloCatalogos = false,
    } = props;

    // Mismo array mientras no cambien los resultados: así el mapa no se reencuadra
    // cada vez que se escribe en un filtro.
    const lugaresMapa = useMemo(() => filteredLugares.map(lugar => ({
        ...lugar,
        latitud: lugar.latitud ?? (lugar.coordenadas && lugar.coordenadas.latitude),
        longitud: lugar.longitud ?? (lugar.coordenadas && lugar.coordenadas.longitude)
    })), [filteredLugares]);

    // En móvil y tableta los filtros van plegados (#53): abiertos ocupan más de una pantalla y
    // los resultados quedaban debajo. El botón dice cuántos hay puestos, para que no se olviden.
    const [filtrosAbiertos, setFiltrosAbiertos] = useState(false);
    const filtrosPuestos = [
        selectedDeportes[0], selectedComunidad, selectedProvincia, selectedTipoLugar, selectedTipoServicio,
        selectedSexo, selectedAge, selectedTipoCompeticion, selectedServicioLugar, soloAccesibles,
        selectedEventos, selectedTipoEvento, locationCoordinates,
    ].filter(Boolean).length;

    // Filtros que recortan la búsqueda, con su texto y cómo quitarlos, para «sin resultados». El punto
    // de partida solo ordena: recorta la distancia máxima, y solo si hay punto de partida.
    const tituloRef = useRef(null);
    const trasQuitar = (accion) => () => {
        accion();
        tituloRef.current?.focus(); // el botón pulsado desaparece: el foco no se pierde
    };
    const nombreDe = (opciones, id) => opciones.find(o => String(o.id) === String(id))?.nombre;
    const hayRadio = Boolean(locationCoordinates && selectedDistance);
    const filtrosQueRecortan = [
        searchTerm.trim() && { id: 'texto', texto: `Texto: «${searchTerm.trim()}»`, quitar: () => setSearchTerm('') },
        selectedDeportes[0] && { id: 'deporte', texto: `Deporte: ${nombreDe(deportes, selectedDeportes[0]) || 'elegido'}`, quitar: () => setSelectedDeportes([]) },
        selectedComunidad && { id: 'comunidad', texto: `Comunidad: ${selectedComunidad}`, quitar: () => setSelectedComunidad('') },
        selectedProvincia && { id: 'provincia', texto: `Provincia: ${nombreDe(provincias, selectedProvincia) || 'elegida'}`, quitar: () => setSelectedProvincia('') },
        selectedTipoLugar && { id: 'tipoLugar', texto: `Tipo de lugar: ${nombreDe(tiposLugar, selectedTipoLugar) || 'elegido'}`, quitar: () => setSelectedTipoLugar('') },
        selectedTipoServicio && { id: 'tipoServicio', texto: `Servicio: ${nombreDe(tiposServicio, selectedTipoServicio) || 'elegido'}`, quitar: () => setSelectedTipoServicio('') },
        selectedSexo && { id: 'sexo', texto: `Sexo: ${nombreDe(sexoOptions, selectedSexo) || 'elegido'}`, quitar: () => setSelectedSexo('') },
        selectedAge && { id: 'edad', texto: `Edad: ${nombreDe(edadOptions, selectedAge) || 'elegida'}`, quitar: () => setSelectedAge('') },
        selectedTipoCompeticion && { id: 'competicion', texto: `Competición: ${nombreDe(tipoCompeticionOptions, selectedTipoCompeticion) || 'elegida'}`, quitar: () => setSelectedTipoCompeticion('') },
        selectedServicioLugar && { id: 'servicioLugar', texto: `Instalación: ${nombreDe(serviciosLugar, selectedServicioLugar) || 'elegida'}`, quitar: () => setSelectedServicioLugar('') },
        soloAccesibles && { id: 'accesible', texto: 'Solo lugares accesibles', quitar: () => setSoloAccesibles(false) },
        selectedEventos && { id: 'eventos', texto: selectedEventos === 'con' ? 'Solo con eventos' : 'Solo sin eventos', quitar: () => setSelectedEventos('') },
        selectedTipoEvento && { id: 'tipoEvento', texto: `Evento: ${nombreDe(tipoEventoOptions, selectedTipoEvento) || 'elegido'}`, quitar: () => setSelectedTipoEvento('') },
        hayRadio && { id: 'radio', texto: `Hasta ${selectedDistance} km de ${origenEsMiUbicacion ? 'tu ubicación' : selectedLocation}`, quitar: () => setSelectedDistance('') },
    ].filter(Boolean).map(f => ({ ...f, quitar: trasQuitar(f.quitar) }));

    const sinLugares = filteredLugares.length === 0;
    let resumen = `${totalLugares} ${totalLugares === 1 ? 'lugar' : 'lugares'}`;
    if (buscando) resumen = 'Buscando…';
    else if (error) resumen = '';

    const resultadosRef = useRef(null);
    const irAResultados = useRef(false);
    // Botón flotante del móvil: cambia de vista y lleva a los resultados (tras pintar la vista nueva).
    const cambiarVistaMovil = () => {
        irAResultados.current = true;
        setActiveView(activeView === 'map' ? 'list' : 'map');
    };
    useEffect(() => {
        if (!irAResultados.current) return;
        irAResultados.current = false;
        if (resultadosRef.current && resultadosRef.current.scrollIntoView) {
            resultadosRef.current.scrollIntoView({ block: 'start' });
        }
    }, [activeView]);

    return (
        <>
            <div className="min-h-screen bg-gray-100 font-sans text-gray-900">
                <main className="container mx-auto p-4 pb-24 lg:pb-4 flex flex-col lg:flex-row gap-8">
                    <aside className="lg:w-1/4 bg-white p-4 sm:p-6 rounded-3xl shadow-xl h-fit lg:sticky lg:top-20">
                        <div className="mb-4">
                            <input
                                type="text"
                                placeholder="Buscar por nombre, deporte o dirección..."
                                aria-label="Buscar por nombre, deporte o dirección"
                                value={searchTerm}
                                name="searchTerm"
                                onChange={handleFilterChange ? handleFilterChange : e => setSearchTerm(e.target.value)}
                                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                            />
                        </div>
                        <button
                            type="button"
                            className="lg:hidden w-full px-4 py-2 rounded-xl border border-blue-600 text-blue-700 font-semibold hover:bg-blue-50"
                            aria-expanded={filtrosAbiertos}
                            aria-controls="filtros-busqueda"
                            onClick={() => setFiltrosAbiertos(!filtrosAbiertos)}
                        >
                            {filtrosAbiertos ? 'Ocultar filtros' : 'Mostrar filtros'}
                            {filtrosPuestos > 0 && ` (${filtrosPuestos})`}
                        </button>
                        <div id="filtros-busqueda" className={`${filtrosAbiertos ? 'mt-4' : 'hidden'} lg:block lg:mt-0`}>
                        {falloCatalogos && (
                            <p role="alert" className="mb-4 rounded-lg p-3 text-sm bg-red-50 text-red-800">
                                No se han podido cargar las opciones de los filtros. Recarga la página.
                            </p>
                        )}
                        <div className="mb-4">
                            <select
                                aria-label="Deporte"
                                value={selectedDeportes[0] || ''}
                                name="deporte"
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedDeportes(e.target.value ? [e.target.value] : [])}
                                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                            >
                                <option value="">Todos los deportes</option>
                                {deportes.map(d => (
                                    <option key={d.id} value={d.id}>{d.nombre}</option>
                                ))}
                            </select>
                        </div>
                        <div className="mb-4">
                            <select
                                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                                value={selectedComunidad}
                                name="comunidad"
                                aria-label="Comunidad autónoma"
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedComunidad(e.target.value)}
                            >
                                <option value="">Todas las comunidades</option>
                                {comunidadesAutonomas.map(c => (
                                    <option key={c.id} value={c.nombre}>{c.nombre}</option>
                                ))}
                            </select>
                        </div>
                        <div className="mb-4">
                            <select
                                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                                value={selectedProvincia}
                                name="provincia"
                                aria-label="Provincia"
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedProvincia(e.target.value)}
                            >
                                <option value="">Todas las provincias</option>
                                {(filteredProvinciasByComunidad.length > 0 || !selectedComunidad ? filteredProvinciasByComunidad : provincias).map(p => (
                                    <option key={p.id} value={p.id}>{p.nombre}</option>
                                ))}
                            </select>
                        </div>
                        <div className="mb-4">
                            <select
                                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                                value={selectedTipoLugar}
                                name="tipoLugar"
                                aria-label="Tipo de lugar"
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedTipoLugar(e.target.value)}
                            >
                                <option value="">Todos los tipos de lugar</option>
                                {tiposLugar.map(t => (
                                    <option key={t.id} value={t.id}>{t.nombre}</option>
                                ))}
                            </select>
                        </div>
                        <div className="mb-4">
                            <select
                                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                                value={selectedTipoServicio}
                                name="tipoServicio"
                                aria-label="Tipo de servicio"
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedTipoServicio(e.target.value)}
                            >
                                <option value="">Todos los tipos de servicio</option>
                                {tiposServicio.map(s => (
                                    <option key={s.id} value={s.id}>{s.nombre}</option>
                                ))}
                            </select>
                        </div>
                        <div className="mb-4">
                            <select
                                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                                value={selectedSexo}
                                name="sexo"
                                aria-label="Sexo"
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedSexo(e.target.value)}
                            >
                                <option value="">Sexo: todos</option>
                                {sexoOptions.map(s => (
                                    <option key={s.id} value={s.id}>{s.nombre}</option>
                                ))}
                            </select>
                        </div>
                        <div className="mb-4">
                            <select
                                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                                value={selectedAge}
                                name="edad"
                                aria-label="Categoría de edad"
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedAge(e.target.value)}
                            >
                                <option value="">Todas las edades</option>
                                {edadOptions.map(e => (
                                    <option key={e.id} value={e.id}>{e.nombre}</option>
                                ))}
                            </select>
                        </div>
                        <div className="mb-4">
                            <select
                                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                                value={selectedTipoCompeticion}
                                name="tipoCompeticion"
                                aria-label="Tipo de competición"
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedTipoCompeticion(e.target.value)}
                            >
                                <option value="">Todas las competiciones</option>
                                {tipoCompeticionOptions.map(tc => (
                                    <option key={tc.id} value={tc.id}>{tc.nombre}</option>
                                ))}
                            </select>
                            {/* #43: el backend exige que una misma oferta cumpla todos estos filtros */}
                            <p className="mt-1 text-xs text-gray-500">
                                Si eliges deporte, edad, sexo, servicio o competición, verás lugares con una actividad que lo cumpla todo a la vez.
                            </p>
                        </div>
                        {serviciosLugar.length > 0 && (
                            <div className="mb-4">
                                <select
                                    className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                                    value={selectedServicioLugar}
                                    name="servicioLugar"
                                    aria-label="Servicios de la instalación"
                                    onChange={handleFilterChange ? handleFilterChange : e => setSelectedServicioLugar(e.target.value)}
                                >
                                    <option value="">Servicios de la instalación: todos</option>
                                    {serviciosLugar.map(s => (
                                        <option key={s.id} value={s.id}>{s.nombre}</option>
                                    ))}
                                </select>
                            </div>
                        )}
                        <div className="mb-4">
                            <label className="flex items-center gap-2 py-2 text-gray-700 cursor-pointer">
                                <input
                                    type="checkbox"
                                    name="accesible"
                                    checked={soloAccesibles}
                                    onChange={handleFilterChange ? handleFilterChange : e => setSoloAccesibles(e.target.checked)}
                                    className="h-5 w-5"
                                />
                                Solo lugares accesibles
                            </label>
                        </div>
                        <div className="mb-4">
                            <select
                                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                                value={selectedEventos}
                                name="eventos"
                                aria-label="Eventos"
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedEventos(e.target.value)}
                            >
                                <option value="">Eventos: todos</option>
                                <option value="con">Solo con eventos</option>
                                <option value="sin">Solo sin eventos</option>
                            </select>
                        </div>
                        <div className="mb-4">
                            <select
                                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                                value={selectedTipoEvento}
                                name="tipoEvento"
                                aria-label="Tipo de evento"
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedTipoEvento(e.target.value)}
                            >
                                <option value="">Todos los tipos de evento</option>
                                {tipoEventoOptions.map(te => (
                                    <option key={te.id} value={te.id}>{te.nombre}</option>
                                ))}
                            </select>
                        </div>
                        <OrigenBusqueda
                            selectedLocation={selectedLocation}
                            locationCoordinates={locationCoordinates}
                            origenEsMiUbicacion={origenEsMiUbicacion}
                            setOrigen={setOrigen}
                            selectedDistance={selectedDistance}
                            setSelectedDistance={setSelectedDistance}
                        />
                        <div className="mb-4 flex justify-center">
                            <button onClick={resetFilters} className="bg-gray-200 text-gray-800 px-4 py-2 rounded-xl hover:bg-gray-300 transition-colors">Limpiar filtros</button>
                        </div>
                        </div>
                    </aside>
                    <section ref={resultadosRef} className="lg:w-3/4 lg:flex lg:flex-col scroll-mt-20">
                        <div className="flex justify-between items-center gap-2 mb-4">
                            <div>
                                <h1 ref={tituloRef} tabIndex={-1} className="text-xl font-bold text-blue-900 uppercase focus:outline-none">Lugares</h1>
                                <p role="status" className="text-sm text-gray-700 min-h-5">{resumen}</p>
                            </div>
                            {/* #44: cambiar de vista no toca la búsqueda ni los filtros (viven en App/useBusquedaLugares) */}
                            <div role="group" aria-label="Vista de resultados" className="flex shrink-0 rounded-xl border border-blue-600 overflow-hidden">
                                {VISTAS.map(v => (
                                    <button
                                        key={v.id}
                                        type="button"
                                        aria-pressed={activeView === v.id}
                                        onClick={() => setActiveView(v.id)}
                                        className={`px-4 py-2 font-bold transition-colors ${activeView === v.id ? 'bg-blue-600 text-white' : 'bg-white text-blue-700 hover:bg-blue-50'}`}
                                    >
                                        {v.texto}
                                    </button>
                                ))}
                            </div>
                        </div>
                        {(avisoUbicacion || error || (sinLugares && !buscando)) && (
                            <div className="mb-4 flex flex-col gap-4">
                                {avisoUbicacion && <Mensaje mensaje={{ tipo: 'info', texto: avisoUbicacion }} />}
                                {error && (
                                    <div className="bg-white rounded-3xl shadow-xl p-6 flex flex-col gap-3 items-start">
                                        <p role="alert" className="text-red-800">{error}</p>
                                        <button type="button" onClick={reintentar} className={claseBoton}>Reintentar</button>
                                    </div>
                                )}
                                {sinLugares && !buscando && !error && (
                                    <SinResultados
                                        filtros={filtrosQueRecortan}
                                        radioKm={hayRadio ? selectedDistance : ''}
                                        ampliarA={(km) => trasQuitar(() => setSelectedDistance(km))()}
                                        quitarTodo={trasQuitar(resetFilters)}
                                    />
                                )}
                            </div>
                        )}
                        {activeView === 'list' ? (
                            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                                {filteredLugares.map(lugar => (
                                    <LugarCard
                                        key={lugar.id}
                                        lugar={lugar}
                                        onPlaceClick={() => handlePlaceClick(lugar)}
                                    />
                                ))}
                            </div>
                        ) : (
                            <MapComponent
                                lugares={lugaresMapa}
                                openPlaceDetail={handlePlaceClick}
                                origen={locationCoordinates}
                                origenEsMiUbicacion={origenEsMiUbicacion}
                                origenTexto={selectedLocation}
                                radioKm={selectedDistance}
                            />
                        )}
                        {/* La búsqueda trae los lugares de 20 en 20 (lista y mapa) */}
                        {hasMoreLugares && (
                            <div className="mt-6 flex justify-center">
                                <button
                                    type="button"
                                    onClick={onLoadMore}
                                    className="bg-blue-600 text-white font-bold py-2 px-6 rounded-xl hover:bg-blue-700 transition-colors"
                                >
                                    Cargar más lugares
                                </button>
                            </div>
                        )}
                    </section>
                </main>
                {/* En móvil los filtros ocupan varias pantallas: botón flotante para cambiar
                    de vista sin bajar hasta los resultados (como en los portales inmobiliarios). */}
                <div className="lg:hidden fixed bottom-4 inset-x-0 flex justify-center z-30 pointer-events-none">
                    <button
                        type="button"
                        onClick={cambiarVistaMovil}
                        className="pointer-events-auto bg-blue-900 text-white font-bold py-3 px-6 rounded-full shadow-xl hover:bg-blue-800 transition-colors"
                    >
                        {activeView === 'map' ? '☰\uFE0E Ver lista' : '🗺\uFE0E Ver mapa'}
                    </button>
                </div>
            </div>
        </>
    );
}

export default MainContent;
