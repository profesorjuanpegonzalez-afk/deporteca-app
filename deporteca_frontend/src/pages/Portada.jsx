import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import appLogo from '../assets/logo.png';
import { claseEnlaceSuelto } from '../cuenta/ui';

/**
 * Portada: buscador inicial (tipo de lugar, deporte, ubicación) y acceso al alta de entidades.
 * onBuscar recibe { tipoLugar, deporte, ubicacion, modoMapa }.
 */
function Portada({ tiposLugar = [], deportes = [], falloCatalogos = false, onBuscar }) {
    const [tipoLugar, setTipoLugar] = useState('');
    const [deporte, setDeporte] = useState('');
    const [ubicacion, setUbicacion] = useState('');

    const buscar = (modoMapa) => onBuscar({ tipoLugar, deporte, ubicacion, modoMapa });

    return (
        <main className="min-h-[calc(100vh-4.5rem)] bg-gray-100 flex flex-col items-center justify-center font-sans p-4">
            <div className="bg-white rounded-2xl shadow-xl p-6 sm:p-8 w-full max-w-md flex flex-col gap-5">
                <div className="flex flex-col items-center">
                    <img src={appLogo} alt="" className="h-20 mb-2" />
                    <span className="text-[2.5rem] font-exo font-light text-[#222e3a] tracking-wide" style={{ fontFamily: "'Exo', sans-serif", letterSpacing: '0.04em' }}>
                        DEPORTECA
                    </span>
                    <span className="text-sm font-exo text-[#4f5b7a]" style={{ fontFamily: "'Exo', sans-serif", fontWeight: 400, letterSpacing: '0.03em', marginTop: '2px' }}>
                        tu deporte, tu lugar
                    </span>
                </div>
                <div className="text-center">
                    <h1 className="text-lg font-bold text-blue-900">Encuentra dónde hacer deporte</h1>
                    <p className="text-sm text-gray-700">Clubes, gimnasios, piscinas y más. Rellena solo lo que quieras.</p>
                </div>
                <form className="flex flex-col gap-4" onSubmit={(e) => { e.preventDefault(); buscar(false); }}>
                    {falloCatalogos && (
                        <p role="alert" className="rounded-lg p-3 text-sm bg-red-50 text-red-800">
                            No se han podido cargar los tipos de lugar ni los deportes. Recarga la página, o busca solo por ubicación.
                        </p>
                    )}
                    <label className="flex flex-col gap-2 text-gray-700 font-medium">
                        ¿Qué tipo de lugar buscas?
                        <select
                            value={tipoLugar}
                            onChange={e => setTipoLugar(e.target.value)}
                            className="border rounded-xl px-4 py-2 font-normal"
                        >
                            <option value="">Cualquier tipo de lugar</option>
                            {tiposLugar.map(opt => (
                                <option key={opt.id} value={opt.id}>{opt.nombre}</option>
                            ))}
                        </select>
                    </label>
                    <label className="flex flex-col gap-2 text-gray-700 font-medium">
                        ¿Qué deporte?
                        <select
                            value={deporte}
                            onChange={e => setDeporte(e.target.value)}
                            className="border rounded-xl px-4 py-2 font-normal"
                        >
                            <option value="">Cualquier deporte</option>
                            {deportes.map(dep => (
                                <option key={dep.id} value={dep.id}>{dep.nombre}</option>
                            ))}
                        </select>
                    </label>
                    <label className="flex flex-col gap-2 text-gray-700 font-medium">
                        ¿Dónde?
                        <input
                            type="text"
                            value={ubicacion}
                            onChange={e => setUbicacion(e.target.value)}
                            placeholder="Ciudad, barrio o dirección"
                            className="border rounded-xl px-4 py-2 font-normal placeholder:text-gray-500"
                        />
                    </label>
                    <div className="flex flex-col gap-2">
                        <button
                            type="submit"
                            className="bg-blue-600 text-white font-bold py-2 px-4 rounded-xl hover:bg-blue-700 transition-colors"
                        >
                            Buscar
                        </button>
                        <button
                            type="button"
                            className="bg-gray-300 text-gray-900 font-bold py-2 px-4 rounded-xl hover:bg-gray-400 transition-colors"
                            onClick={() => buscar(true)}
                        >
                            Ver en el mapa
                        </button>
                        <Link to="/como-funciona" className={`${claseEnlaceSuelto} text-center`}>Cómo funciona Deporteca</Link>
                    </div>
                </form>
                <div className="border-t border-gray-200 pt-4 flex flex-col gap-2 text-center">
                    <p className="text-sm text-gray-700">¿Gestionas un club, un gimnasio o una piscina?</p>
                    <Link
                        to="/cuenta/alta"
                        className="bg-emerald-700 text-white font-bold py-2 px-4 rounded-xl hover:bg-emerald-800 transition-colors"
                    >
                        Registrar entidad
                    </Link>
                </div>
            </div>
        </main>
    );
}

export default Portada;
