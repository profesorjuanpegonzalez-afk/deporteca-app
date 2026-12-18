import React from 'react';
import appLogo from './assets/logo.png';
import { formatearDistancia } from './distancia';

/**
 * Tarjeta de un lugar en los resultados: logo y nombre. Al pulsarla se abre su ficha.
 * Los lugares verificados (cuota al día, #38) llevan borde verde y la etiqueta «Verificado».
 * @param {Object} props
 * @param {Object} props.lugar - El lugar (de /api/lugares/busqueda-avanzada/).
 * @param {Function} props.onPlaceClick - Al pulsar la tarjeta.
 */
const LugarCard = ({ lugar, onPlaceClick }) => {
    const logo = lugar.logo_url || lugar.logoUrl || lugar.logo || appLogo;
    const verificado = Boolean(lugar.verificado);
    const distancia = formatearDistancia(lugar.distancia_km);  // con punto de partida (#42)
    const abrir = () => onPlaceClick && onPlaceClick(lugar);

    return (
        <div
            className={`bg-white rounded-xl shadow-lg hover:shadow-xl transition-all duration-300 p-4 flex flex-col items-center cursor-pointer border-2 ${verificado ? 'border-green-600' : 'border-transparent'}`}
            onClick={abrir}
            tabIndex={0}
            onKeyDown={e => {
                if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    abrir();
                }
            }}
            role="button"
            aria-label={`Ver detalles de ${lugar.nombre}${verificado ? ' (verificado)' : ''}${distancia ? `, ${distancia}` : ''}`}
        >
            <div className="w-20 h-20 mb-3 rounded-full overflow-hidden border border-gray-200 flex items-center justify-center bg-white">
                <img
                    src={logo}
                    alt={`Logo de ${lugar.nombre}`}
                    className="w-full h-full object-cover"
                    onError={e => { e.target.onerror = null; e.target.src = appLogo; }}
                />
            </div>
            <h3 className="text-lg font-bold text-blue-900 text-center mb-2 max-w-full break-words">{lugar.nombre}</h3>
            {distancia && <p className="text-sm text-gray-700 mb-2">{distancia}</p>}
            {verificado && <SelloVerificado />}
        </div>
    );
};

/** Etiqueta «Verificado» (tarjeta y ficha). */
export function SelloVerificado() {
    return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full border border-green-600 text-green-700 text-xs font-semibold">
            <span aria-hidden="true">✓</span>Verificado
        </span>
    );
}

export default LugarCard;
