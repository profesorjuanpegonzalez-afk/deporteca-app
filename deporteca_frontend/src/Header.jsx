import React, { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import appLogo from './assets/logo.png';
import AvisoConexion from './AvisoConexion.jsx';
import { useSesion } from './cuenta/sesion';

// Entradas del menú superior (#24). Las páginas se añaden en src/pages/ y en las rutas de App.jsx.
const ENTRADAS = [
    { to: '/', label: 'Inicio' },
    { to: '/ranking', label: 'Ranking' },
    { to: '/articulos', label: 'Artículos' },
    { to: '/ayuda', label: 'Ayuda' },
    { to: '/contacto', label: 'Contacto' },
];

function claseEntrada({ isActive }) {
    return [
        'block px-3 py-2 rounded-xl font-medium transition-colors',
        isActive ? 'text-blue-900 bg-blue-50' : 'text-gray-700 hover:text-blue-900 hover:bg-gray-100',
    ].join(' ');
}

function Header({ onInicio = () => {} }) {
    const [abierto, setAbierto] = useState(false);
    const { usuario } = useSesion();
    const cerrar = () => setAbierto(false);

    // Alta guiada en 3 pasos (#32).
    const botonAlta = (
        <Link
            to="/cuenta/alta"
            onClick={cerrar}
            className="text-center px-4 py-2 rounded-full bg-emerald-600 text-white font-semibold hover:bg-emerald-700 transition-colors"
        >
            Registrar entidad
        </Link>
    );

    // Acceso de los gestores a «Mi espacio» (#73).
    const enlaceCuenta = (
        <NavLink to={usuario ? '/cuenta' : '/cuenta/entrar'} className={claseEntrada} onClick={cerrar}>
            {usuario ? 'Mi espacio' : 'Entrar'}
        </NavLink>
    );

    const entradas = ENTRADAS.map(({ to, label }) => (
        <li key={to}>
            <NavLink
                to={to}
                end={to === '/'}
                className={claseEntrada}
                onClick={() => { cerrar(); if (to === '/') onInicio(); }}
            >
                {label}
            </NavLink>
        </li>
    ));

    return (
        <header className="shadow-sm sticky top-0 z-40 bg-white">
            <div className="container mx-auto flex items-center justify-between py-3 px-4">
                <Link to="/" onClick={() => { cerrar(); onInicio(); }} aria-label="Ir al inicio" className="flex items-center gap-3">
                    <img src={appLogo} alt="Deporteca" className="h-12 w-auto" />
                    <span className="text-2xl font-bold text-blue-900">DEPORTECA</span>
                </Link>

                {/* Escritorio. Desde lg: en una tableta (768 px) las entradas no caben y tapaban el logo (#53) */}
                <nav className="hidden lg:flex items-center gap-2 whitespace-nowrap" aria-label="Menú principal">
                    <ul className="flex items-center gap-1">{entradas}</ul>
                    {enlaceCuenta}
                    {botonAlta}
                </nav>

                {/* Móvil y tableta */}
                <button
                    type="button"
                    className="lg:hidden p-2 rounded-xl text-gray-700 hover:bg-gray-100"
                    aria-label={abierto ? 'Cerrar menú' : 'Abrir menú'}
                    aria-expanded={abierto}
                    aria-controls="menu-movil"
                    onClick={() => setAbierto(!abierto)}
                >
                    <svg className="h-7 w-7" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                        {abierto
                            ? <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                            : <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />}
                    </svg>
                </button>
            </div>

            {abierto && (
                <nav id="menu-movil" className="lg:hidden border-t border-gray-100 px-4 pb-4" aria-label="Menú principal">
                    <ul className="flex flex-col gap-1 py-2">{entradas}</ul>
                    <div className="flex flex-col gap-2">
                        {enlaceCuenta}
                        {botonAlta}
                    </div>
                </nav>
            )}
            <AvisoConexion />
        </header>
    );
}

export default Header;
