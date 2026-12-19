import { backendApiBase } from './config';

/** Distancias máximas que se pueden elegir en la búsqueda. */
export const RADIOS_KM = [1, 2, 5, 10, 15, 20, 30, 50, 100];

/**
 * Distancia legible en español: «a 850 m», «a 3,2 km», «a 45 km».
 * Devuelve '' si no hay distancia (sin punto de partida o lugar sin coordenadas).
 */
export function formatearDistancia(km) {
    if (km === null || km === undefined || Number.isNaN(Number(km))) return '';
    const valor = Number(km);
    if (valor < 1) {
        return `a ${Math.max(10, Math.round(valor * 100) * 10)} m`;
    }
    const decimales = valor < 10 ? 1 : 0;
    return `a ${valor.toLocaleString('es-ES', { maximumFractionDigits: decimales })} km`;
}

// El backend espera 5 s al proveedor; el margen es para conexiones lentas.
const ESPERA_MAXIMA_MS = 10000;

/**
 * Coordenadas de una dirección escrita, con el buscador de direcciones del backend (Nominatim).
 * Devuelve { latitude, longitude, address } o null si no se encuentra.
 * Falla si no hay respuesta en ESPERA_MAXIMA_MS, para no dejar la pantalla en «Buscando…».
 */
export async function geocodificarDireccion(texto) {
    const consulta = (texto || '').trim();
    if (!consulta) return null;
    // Sin AbortSignal.timeout(): falta en navegadores de la lista de vite.config.js.
    const control = new AbortController();
    const limite = setTimeout(() => control.abort(), ESPERA_MAXIMA_MS);
    let datos;
    try {
        const respuesta = await fetch(
            `${backendApiBase}/api/address-suggestions/search/?query=${encodeURIComponent(consulta)}`,
            { signal: control.signal }
        );
        if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
        datos = await respuesta.json();
    } finally {
        clearTimeout(limite);
    }
    const primero = Array.isArray(datos) ? datos[0] : null;
    if (!primero) return null;
    return {
        latitude: Number(primero.latitude),
        longitude: Number(primero.longitude),
        address: primero.address,
    };
}

/** Promesa con la ubicación del navegador ({ latitude, longitude }) o un error con mensaje en español. */
export function obtenerMiUbicacion() {
    return new Promise((resolve, reject) => {
        if (!navigator.geolocation || !window.isSecureContext) {
            reject(new Error('Tu navegador no deja usar la ubicación en esta página (hace falta HTTPS). Escribe una dirección.'));
            return;
        }
        navigator.geolocation.getCurrentPosition(
            (pos) => resolve({ latitude: pos.coords.latitude, longitude: pos.coords.longitude }),
            (err) => {
                const mensajes = {
                    1: 'No has dado permiso para usar tu ubicación. Puedes escribir una dirección.',
                    2: 'No se ha podido saber tu ubicación. Prueba a escribir una dirección.',
                    3: 'La ubicación ha tardado demasiado. Inténtalo de nuevo o escribe una dirección.',
                };
                reject(new Error(mensajes[err.code] || mensajes[2]));
            },
            { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 }
        );
    });
}
