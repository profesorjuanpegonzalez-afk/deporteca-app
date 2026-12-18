import React, { useEffect } from 'react';

// Piezas comunes de las pantallas de «Mi espacio» (#73), con el estilo del resto de la web.

export const claseCampo = 'w-full rounded-lg border border-gray-300 px-3 py-2 disabled:bg-gray-100';
export const claseBoton = 'px-4 py-2 rounded-xl bg-blue-700 text-white font-semibold hover:bg-blue-800 transition-colors disabled:opacity-60';
// index.css pinta .bg-gray-200 de blanco: el secundario usa gray-100 con borde.
export const claseBotonSecundario = 'px-4 py-2 rounded-xl bg-gray-100 border border-gray-300 text-gray-800 font-semibold hover:bg-gray-200 transition-colors disabled:opacity-60';
export const claseEnlace = 'text-blue-700 font-semibold hover:underline';
// Enlace suelto (fuera de una frase): con alto suficiente para pulsarlo con el dedo (#53).
export const claseEnlaceSuelto = `${claseEnlace} inline-block py-2.5`;

export function useTitulo(titulo) {
    useEffect(() => {
        document.title = `${titulo} · Deporteca`;
        return () => { document.title = 'Deporteca'; };
    }, [titulo]);
}

/** Pantalla estrecha (entrar, registro, código…). */
export function TarjetaCuenta({ titulo, children }) {
    return (
        <main className="container mx-auto max-w-md p-4">
            <section className="bg-white rounded-3xl shadow-xl p-6 flex flex-col gap-4">
                <h1 className="text-2xl font-bold text-blue-900">{titulo}</h1>
                {children}
            </section>
        </main>
    );
}

export function Campo({ etiqueta, ayuda, error, children }) {
    return (
        <label className="flex flex-col gap-1">
            <span className="font-semibold text-gray-700">{etiqueta}</span>
            {children}
            {ayuda && <span className="text-sm text-gray-500">{ayuda}</span>}
            {error && <span className="text-sm text-red-700">{error}</span>}
        </label>
    );
}

/** Mensaje de estado: { tipo: 'ok' | 'error' | 'info', texto }. */
export function Mensaje({ mensaje }) {
    if (!mensaje) return null;
    const colores = {
        ok: 'bg-emerald-50 text-emerald-800', // .text-green-800 es verde chillón en index.css
        error: 'bg-red-50 text-red-800',
        info: 'bg-blue-50 text-blue-900',
    };
    return (
        <p role={mensaje.tipo === 'error' ? 'alert' : 'status'} className={`rounded-lg p-3 text-sm ${colores[mensaje.tipo] || colores.info}`}>
            {mensaje.texto}
        </p>
    );
}
