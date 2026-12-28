import React from 'react';
import { Link } from 'react-router-dom';

const ENLACES = [
    { to: '/aviso-legal', label: 'Aviso legal' },
    { to: '/privacidad', label: 'Privacidad' },
    { to: '/cookies', label: 'Cookies' },
    { to: '/terminos', label: 'Términos de uso' },
];

/** Pie de todas las páginas, con los textos legales (#63). */
function Pie() {
    return (
        <footer className="bg-white border-t border-gray-200">
            <nav aria-label="Textos legales" className="container mx-auto px-4 py-2">
                <ul className="flex flex-wrap justify-center gap-x-6 text-sm">
                    {ENLACES.map(({ to, label }) => (
                        <li key={to}><Link to={to} className="inline-block py-2.5 text-gray-700 hover:text-blue-900 hover:underline">{label}</Link></li>
                    ))}
                </ul>
            </nav>
        </footer>
    );
}

export default Pie;
