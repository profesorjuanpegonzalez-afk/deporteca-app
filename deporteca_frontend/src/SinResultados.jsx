import React from 'react';
import { Link } from 'react-router-dom';
import { claseBoton, claseBotonSecundario, claseEnlace } from './cuenta/ui';
import { RADIOS_KM } from './distancia';

/**
 * Búsqueda sin resultados: dice qué filtros hay puestos y cómo salir de ahí.
 * filtros: [{ id, texto, quitar }], solo los que recortan la búsqueda.
 * radioKm: distancia máxima en uso ('' si no hay); ampliarA(km) la cambia.
 */
function SinResultados({ filtros, radioKm, ampliarA, quitarTodo }) {
    if (filtros.length === 0) {
        return (
            <div className="bg-white rounded-3xl shadow-xl p-6 flex flex-col gap-3 text-gray-700">
                <h2 className="text-lg font-bold text-blue-900">Todavía no hay lugares publicados</h2>
                <p>
                    ¿Gestionas un club, un gimnasio o una piscina?{' '}
                    <Link to="/cuenta/alta" className={`${claseEnlace} underline`}>Registra tu lugar</Link>.
                </p>
            </div>
        );
    }

    // Al menos el doble: ampliar de 10 a 15 km casi nunca cambia nada.
    const radioMayor = radioKm ? RADIOS_KM.find((km) => km >= Number(radioKm) * 2) : undefined;

    return (
        <div className="bg-white rounded-3xl shadow-xl p-6 flex flex-col gap-4 text-gray-700">
            <h2 className="text-lg font-bold text-blue-900">
                {filtros.length === 1 ? 'No hay lugares con este filtro' : 'No hay lugares que cumplan todo esto a la vez'}
            </h2>
            <p>{filtros.length === 1 ? 'Púlsalo para quitarlo:' : 'Pulsa un filtro para quitarlo y ver más lugares:'}</p>
            <ul className="flex flex-wrap gap-2">
                {filtros.map(({ id, texto, quitar }) => (
                    <li key={id} className="max-w-full">
                        <button
                            type="button"
                            onClick={quitar}
                            aria-label={`Quitar filtro: ${texto}`}
                            className="max-w-full px-4 py-2 rounded-xl border border-blue-600 text-blue-700 font-semibold text-left hover:bg-blue-50 flex items-center gap-2"
                        >
                            <span className="min-w-0 break-words">{texto}</span>
                            <span aria-hidden="true">✕</span>
                        </button>
                    </li>
                ))}
            </ul>
            {(radioMayor || filtros.length > 1) && (
                <div className="flex flex-wrap gap-2">
                    {radioMayor && (
                        <button type="button" onClick={() => ampliarA(String(radioMayor))} className={claseBoton}>
                            Buscar hasta {radioMayor} km
                        </button>
                    )}
                    {filtros.length > 1 && (
                        <button type="button" onClick={quitarTodo} className={claseBotonSecundario}>
                            Quitar todo y ver todos los lugares
                        </button>
                    )}
                </div>
            )}
        </div>
    );
}

export default SinResultados;
