import React, { useState } from 'react';
import appLogo from '../assets/logo.png';

/**
 * Portada: buscador inicial (tipo de lugar, deporte, ubicación) y acceso al alta de entidades.
 * onBuscar recibe { tipoLugar, deporte, ubicacion, modoMapa }.
 */
function Portada({ tiposLugar = [], deportes = [], onBuscar, onRegistrarse }) {
    const [tipoLugar, setTipoLugar] = useState('');
    const [deporte, setDeporte] = useState('');
    const [ubicacion, setUbicacion] = useState('');

    const buscar = (modoMapa) => onBuscar({ tipoLugar, deporte, ubicacion, modoMapa });

    return (
        <div className="min-h-[calc(100vh-4.5rem)] bg-gray-100 flex flex-col items-center justify-center font-sans p-4">
            <div className="bg-white rounded-2xl shadow-xl p-6 sm:p-8 w-full max-w-md flex flex-col gap-6">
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
                        value={tipoLugar}
                        onChange={e => setTipoLugar(e.target.value)}
                        className="border rounded-xl px-4 py-2"
                    >
                        <option value="">Selecciona tipo de lugar</option>
                        {tiposLugar.map(opt => (
                            <option key={opt.id} value={opt.id}>{opt.nombre}</option>
                        ))}
                    </select>
                    <label className="text-gray-700 font-medium">¿Qué deporte?</label>
                    <select
                        value={deporte}
                        onChange={e => setDeporte(e.target.value)}
                        className="border rounded-xl px-4 py-2"
                    >
                        <option value="">Selecciona deporte</option>
                        {deportes.map(dep => (
                            <option key={dep.id} value={dep.id}>{dep.nombre}</option>
                        ))}
                    </select>
                    <label className="text-gray-700 font-medium">¿Dónde?</label>
                    <input
                        type="text"
                        value={ubicacion}
                        onChange={e => setUbicacion(e.target.value)}
                        placeholder="Introduce una ubicación (opcional)"
                        className="border rounded-xl px-4 py-2"
                    />
                    <div className="flex flex-col gap-2 mt-2">
                        <button
                            className="bg-blue-600 text-white font-bold py-2 px-4 rounded-xl hover:bg-blue-700 transition-colors"
                            onClick={() => buscar(false)}
                        >
                            Buscar
                        </button>
                        <button
                            className="bg-gray-300 text-gray-900 font-bold py-2 px-4 rounded-xl hover:bg-gray-400 transition-colors"
                            onClick={() => buscar(true)}
                        >
                            Navegar por el mapa
                        </button>
                        <button
                            className="bg-emerald-600 text-white font-bold py-2 px-4 rounded-xl hover:bg-emerald-700 transition-colors"
                            onClick={onRegistrarse}
                        >
                            Soy una entidad: quiero registrarme
                        </button>
                    </div>
                </div>
            </div>
        </div>
    );
}

export default Portada;
