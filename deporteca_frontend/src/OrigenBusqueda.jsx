import React, { useState } from 'react';
import PlaceAutocomplete from './PlaceAutocomplete';
import { geocodificarDireccion, obtenerMiUbicacion } from './distancia';

const RADIOS_KM = [1, 2, 5, 10, 15, 20, 30, 50, 100];

/**
 * «Cerca de» en los filtros (#42): punto de partida (ubicación del navegador o una dirección)
 * y radio de búsqueda. Con punto de partida, los resultados salen ordenados por distancia.
 */
function OrigenBusqueda({
    selectedLocation = '',
    locationCoordinates = null,
    origenEsMiUbicacion = false,
    setOrigen = () => {},
    selectedDistance = '',
    setSelectedDistance = () => {},
}) {
    const [estado, setEstado] = useState({ cargando: false, error: '' });
    const hayOrigen = Boolean(locationCoordinates);
    const texto = origenEsMiUbicacion ? '' : selectedLocation;

    const usarMiUbicacion = async () => {
        setEstado({ cargando: true, error: '' });
        try {
            const coords = await obtenerMiUbicacion();
            setOrigen({ coords, texto: 'Mi ubicación', esMiUbicacion: true });
            setEstado({ cargando: false, error: '' });
        } catch (e) {
            setEstado({ cargando: false, error: e.message });
        }
    };

    const buscarDireccion = async (e) => {
        e.preventDefault();
        if (!texto.trim()) return;
        setEstado({ cargando: true, error: '' });
        try {
            const encontrada = await geocodificarDireccion(texto);
            if (encontrada) {
                setOrigen({ coords: { latitude: encontrada.latitude, longitude: encontrada.longitude }, texto });
                setEstado({ cargando: false, error: '' });
            } else {
                setEstado({ cargando: false, error: 'No encontramos esa dirección. Prueba con la calle y la ciudad.' });
            }
        } catch {
            setEstado({ cargando: false, error: 'No se ha podido buscar la dirección. Inténtalo de nuevo.' });
        }
    };

    return (
        <fieldset className="mb-4 border border-gray-300 rounded-xl p-3">
            <legend className="px-1 text-sm font-semibold text-blue-900">Cerca de</legend>
            <button
                type="button"
                onClick={usarMiUbicacion}
                disabled={estado.cargando}
                className="w-full mb-2 px-3 py-2 rounded-xl border border-blue-600 text-blue-700 font-semibold hover:bg-blue-50 disabled:opacity-60"
            >
                <span aria-hidden="true">📍 </span>Usar mi ubicación
            </button>
            <form onSubmit={buscarDireccion} className="flex gap-2 items-start">
                <div className="flex-1 min-w-0">
                    <PlaceAutocomplete
                        value={texto}
                        placeholder="o escribe una dirección"
                        onChange={(address, coords) => {
                            setEstado({ cargando: false, error: '' });
                            setOrigen({ coords: coords || null, texto: address || '' });
                        }}
                    />
                </div>
                {texto.trim() && !hayOrigen && (
                    <button
                        type="submit"
                        disabled={estado.cargando}
                        className="px-3 py-2 rounded-xl bg-blue-600 text-white font-semibold hover:bg-blue-700 disabled:opacity-60"
                    >
                        Buscar
                    </button>
                )}
            </form>
            {estado.cargando && <p className="text-xs text-gray-600 mt-2" role="status">Buscando…</p>}
            {estado.error && <p className="text-xs text-red-700 mt-2" role="alert">{estado.error}</p>}
            {hayOrigen && (
                <p className="text-xs text-gray-700 mt-2">
                    Desde: <strong>{origenEsMiUbicacion ? 'tu ubicación' : selectedLocation}</strong>.{' '}
                    Ordenado por distancia.{' '}
                    <button
                        type="button"
                        className="underline text-blue-700 text-sm px-2 py-3 -my-3"
                        onClick={() => {
                            setEstado({ cargando: false, error: '' });
                            setOrigen({ coords: null, texto: '' });
                        }}
                    >
                        Quitar
                    </button>
                </p>
            )}
            <label className="block text-sm text-gray-700 mt-3" htmlFor="radio-busqueda">Radio</label>
            <select
                id="radio-busqueda"
                className="w-full px-4 py-2 border border-gray-300 rounded-xl"
                value={selectedDistance}
                onChange={e => setSelectedDistance(e.target.value)}
            >
                <option value="">Cualquier distancia</option>
                {RADIOS_KM.map(km => (
                    <option key={km} value={String(km)}>{`Hasta ${km} km`}</option>
                ))}
            </select>
            {selectedDistance && !hayOrigen && (
                <p className="text-xs text-gray-600 mt-1">Elige un punto de partida para usar el radio.</p>
            )}
        </fieldset>
    );
}

export default OrigenBusqueda;
