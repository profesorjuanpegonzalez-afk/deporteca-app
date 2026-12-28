import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';

// Piezas comunes de las pantallas de «Mi espacio» (#73), con el estilo del resto de la web.

export const claseCampo = 'w-full rounded-lg border border-gray-300 px-3 py-2 placeholder:text-gray-500 disabled:bg-gray-100';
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

/** Asterisco de los campos obligatorios. Los lectores de pantalla ya lo saben por `required`. */
export function Asterisco() {
    return <span aria-hidden="true" className="text-red-700"> *</span>;
}

export function NotaObligatorios() {
    return <p className="text-sm text-gray-600">Los campos con <span className="text-red-700">*</span> son obligatorios.</p>;
}

/** Enlace a un texto legal desde un formulario: en otra pestaña, para no perder lo escrito. */
function EnlaceLegal({ to, children }) {
    return <Link to={to} target="_blank" rel="noopener" className={`${claseEnlace} underline`}>{children}</Link>;
}

/** Aviso junto al botón de los formularios que recogen datos personales (#63). */
export function NotaPrivacidad({ cuenta = false }) {
    return (
        <p className="text-sm text-gray-600">
            {cuenta
                ? <>Al crear la cuenta aceptas los <EnlaceLegal to="/terminos">términos de uso</EnlaceLegal>. Usamos tus datos para gestionarla, </>
                : 'Usamos tus datos solo para responderte, '}
            como explica la <EnlaceLegal to="/privacidad">política de privacidad</EnlaceLegal>.
        </p>
    );
}

/** Qué le falta a un campo que el navegador no da por bueno. */
function textoInvalido(campo) {
    const { validity, tagName, type, minLength } = campo;
    if (validity.valueMissing) return tagName === 'SELECT' ? 'Elige una opción.' : 'Rellena este campo.';
    if (validity.typeMismatch && type === 'email') return 'Escribe un correo completo, como nombre@ejemplo.es.';
    if (validity.typeMismatch && type === 'url') return 'Escribe la dirección completa, empezando por https://';
    if (validity.tooShort) return `Escribe al menos ${minLength} caracteres.`;
    return campo.validationMessage;
}

/**
 * Campo con etiqueta, ayuda y error. `requerido` solo pinta el asterisco: el input lleva su propio
 * `required`. Si al enviar falta algo, lo dice aquí (en español y en todos los campos a la vez),
 * en lugar del globo del navegador, y deja el cursor en el primero.
 */
export function Campo({ etiqueta, ayuda, error, requerido = false, children }) {
    const [invalido, setInvalido] = useState(null);
    const mensaje = error || invalido;

    const alFallar = (e) => {
        e.preventDefault();
        const campo = e.target;
        setInvalido(textoInvalido(campo));
        campo.setAttribute('aria-invalid', 'true');
        if (campo.form?.querySelector('input:invalid, select:invalid, textarea:invalid') === campo) {
            campo.scrollIntoView({ block: 'center' }); // centrado: arriba lo taparía el menú fijo
            campo.focus({ preventScroll: true });
        }
    };

    const alCambiar = (e) => {
        if (!invalido) return;
        setInvalido(null);
        e.target.removeAttribute('aria-invalid');
    };

    return (
        <label
            className={`flex flex-col gap-1 ${mensaje ? '[&_:is(input,select,textarea)]:border-red-600' : ''}`}
            onInvalidCapture={alFallar}
            onChange={alCambiar}
        >
            <span className="font-semibold text-gray-700">{etiqueta}{requerido && <Asterisco />}</span>
            {children}
            {ayuda && <span className="text-sm text-gray-500">{ayuda}</span>}
            {mensaje && <span className="text-sm text-red-700">{mensaje}</span>}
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
