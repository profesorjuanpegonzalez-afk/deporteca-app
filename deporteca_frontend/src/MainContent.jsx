import React, { useMemo } from 'react';
import LugarCard from './LugarCard';
import MapComponent from './MapComponent';
import OrigenBusqueda from './OrigenBusqueda';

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
    } = props;

    // Mismo array mientras no cambien los resultados: así el mapa no se reencuadra
    // cada vez que se escribe en un filtro.
    const lugaresMapa = useMemo(() => filteredLugares.map(lugar => ({
        ...lugar,
        latitud: lugar.latitud ?? (lugar.coordenadas && lugar.coordenadas.latitude),
        longitud: lugar.longitud ?? (lugar.coordenadas && lugar.coordenadas.longitude)
    })), [filteredLugares]);

    return (
        <>
            <div className="min-h-screen bg-gray-100 font-sans text-gray-900">
                <main className="container mx-auto p-4 flex flex-col lg:flex-row gap-8">
                    <aside className="lg:w-1/4 bg-white p-6 rounded-3xl shadow-xl h-fit lg:sticky lg:top-20">
                        <div className="mb-4">
                            <input
                                type="text"
                                placeholder="Buscar por nombre, deporte o dirección..."
                                value={searchTerm}
                                name="searchTerm"
                                onChange={handleFilterChange ? handleFilterChange : e => setSearchTerm(e.target.value)}
                                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                            />
                        </div>
                        <div className="mb-4">
                            <select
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
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedComunidad(e.target.value)}
                            >
                                <option value="">Elige una comunidad autónoma</option>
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
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedProvincia(e.target.value)}
                            >
                                <option value="">Elige una provincia</option>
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
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedTipoLugar(e.target.value)}
                            >
                                <option value="">Elige tipo de lugar</option>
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
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedTipoServicio(e.target.value)}
                            >
                                <option value="">Elige tipo de servicio</option>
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
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedSexo(e.target.value)}
                            >
                                <option value="">Elige sexo</option>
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
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedAge(e.target.value)}
                            >
                                <option value="">Elige categoría de edad</option>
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
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedTipoCompeticion(e.target.value)}
                            >
                                <option value="">Elige tipo de competición</option>
                                {tipoCompeticionOptions.map(tc => (
                                    <option key={tc.id} value={tc.id}>{tc.nombre}</option>
                                ))}
                            </select>
                            {/* #43: el backend exige que una misma oferta cumpla todos estos filtros */}
                            <p className="mt-1 text-xs text-gray-500">
                                Deporte, servicio, sexo, edad y competición se buscan en una misma oferta.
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
                            <label className="flex items-center gap-2 text-gray-700 cursor-pointer">
                                <input
                                    type="checkbox"
                                    name="accesible"
                                    checked={soloAccesibles}
                                    onChange={handleFilterChange ? handleFilterChange : e => setSoloAccesibles(e.target.checked)}
                                    className="h-4 w-4"
                                />
                                Solo lugares accesibles
                            </label>
                        </div>
                        <div className="mb-4">
                            <select
                                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                                value={selectedEventos}
                                name="eventos"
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
                                onChange={handleFilterChange ? handleFilterChange : e => setSelectedTipoEvento(e.target.value)}
                            >
                                <option value="">Elige tipo de evento</option>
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
                    </aside>
                    <section className="lg:w-3/4">
                        <div className="flex justify-between items-center mb-4">
                            <h2 className="text-xl font-bold text-blue-900 uppercase">Lugares de Interés</h2>
                            <div className="flex space-x-2">
                                <button onClick={() => setActiveView('list')} className={`px-4 py-2 rounded-xl font-bold transition-colors ${activeView === 'list' ? 'bg-gray-300 text-gray-900' : 'bg-gray-200 text-gray-800'}`}>Lista</button>
                                <button onClick={() => setActiveView('map')} className={`px-4 py-2 rounded-xl font-bold transition-colors ${activeView === 'map' ? 'bg-gray-300 text-gray-900' : 'bg-gray-200 text-gray-800'}`}>Mapa</button>
                            </div>
                        </div>
                        {activeView === 'list' ? (
                            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                                {filteredLugares.length > 0 ? (
                                    filteredLugares.map(lugar => (
                                        <LugarCard
                                            key={lugar.id}
                                            lugar={lugar}
                                            onPlaceClick={() => handlePlaceClick(lugar)}
                                        />
                                    ))
                                ) : (
                                    <div className="col-span-3 text-center text-gray-500">No se encontraron lugares.</div>
                                )}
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
            </div>
        </>
    );
}

export default MainContent;
