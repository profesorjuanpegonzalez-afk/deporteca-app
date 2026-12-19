// Llamadas de «Mi espacio» (#73): cuentas de gestores (allauth en /api/auth/) y /api/mi-lugar/.
// Sesión con cookie y CSRF: la web y la API tienen que ir en el mismo dominio.
import { backendApiBase } from '../config';

export const AUTH_BASE = `${backendApiBase}/api/auth/browser/v1`;

export function leerCookie(nombre) {
    const prefijo = `${nombre}=`;
    const trozo = document.cookie.split(';').map((c) => c.trim()).find((c) => c.startsWith(prefijo));
    return trozo ? decodeURIComponent(trozo.slice(prefijo.length)) : '';
}

/**
 * fetch con la cookie de sesión y la cabecera X-CSRFToken.
 * body: objeto (se envía como JSON) o FormData (para subir el logo).
 * Devuelve { status, datos } sin lanzar error por códigos HTTP; solo lanza si no hay red.
 */
export async function peticion(url, { method = 'GET', body } = {}) {
    const headers = { Accept: 'application/json' };
    if (method !== 'GET') headers['X-CSRFToken'] = leerCookie('csrftoken');
    let cuerpo;
    if (body instanceof FormData) {
        cuerpo = body;
    } else if (body !== undefined) {
        headers['Content-Type'] = 'application/json';
        cuerpo = JSON.stringify(body);
    }
    const respuesta = await fetch(url, { method, headers, body: cuerpo, credentials: 'include' });
    let datos = null;
    if (respuesta.status !== 204) {
        try {
            datos = await respuesta.json();
        } catch (e) {
            datos = null;
        }
    }
    return { status: respuesta.status, datos };
}

export const auth = (ruta, opciones) => peticion(`${AUTH_BASE}${ruta}`, opciones);
export const api = (ruta, opciones) => peticion(`${backendApiBase}/api${ruta}`, opciones);

/** ¿Hay un paso pendiente (p. ej. 'verify_email') en la respuesta 401 de allauth? */
export function pasoPendiente(datos, id) {
    const flujos = datos?.data?.flows || [];
    return flujos.some((f) => f.id === id && f.is_pending);
}

/** Texto de error legible a partir de una respuesta de allauth o de DRF. */
export function textoError({ status, datos }, porDefecto = 'Algo ha fallado. Inténtalo de nuevo.') {
    // allauth contesta 400 con este código también si se piden dos correos muy seguidos, sin ningún fallo.
    const demasiados = Array.isArray(datos?.errors) && datos.errors.some((e) => e.code === 'too_many_login_attempts');
    if (status === 429 || demasiados) return 'Demasiados intentos seguidos. Espera unos minutos e inténtalo de nuevo.';
    if (datos && Array.isArray(datos.errors) && datos.errors.length) {
        return datos.errors.map((e) => e.message).join(' ');
    }
    if (datos && typeof datos === 'object') {
        if (typeof datos.detail === 'string') return datos.detail;
        const mensajes = Object.entries(datos)
            .flatMap(([, valor]) => (Array.isArray(valor) ? valor : [valor]))
            .filter((v) => typeof v === 'string');
        if (mensajes.length) return mensajes.join(' ');
    }
    return porDefecto;
}

/** Errores de DRF por campo: { campo: 'mensaje' }. */
export function erroresPorCampo(datos) {
    if (!datos || typeof datos !== 'object' || Array.isArray(datos)) return {};
    const errores = {};
    Object.entries(datos).forEach(([campo, valor]) => {
        if (Array.isArray(valor)) errores[campo] = valor.filter((v) => typeof v === 'string').join(' ');
        else if (typeof valor === 'string') errores[campo] = valor;
    });
    return errores;
}
