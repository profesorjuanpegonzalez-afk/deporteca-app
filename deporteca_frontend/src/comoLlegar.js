// Enlace «Cómo llegar» a Google Maps (#59). No necesita clave de API:
// en el móvil abre la app de Google Maps y en el ordenador la web.

// Number(null) y Number('') dan 0: un valor vacío no es una coordenada.
const coordenada = (valor) => {
    if (valor == null || String(valor).trim() === '') return null;
    const numero = Number(valor);
    return Number.isFinite(numero) ? numero : null;
};

// Devuelve null si el lugar no tiene coordenadas válidas.
// El resultado solo contiene números, así que se puede insertar sin riesgo en el HTML del mapa.
export function urlComoLlegar(lugar) {
    const latitud = coordenada(lugar?.latitud);
    const longitud = coordenada(lugar?.longitud);
    if (latitud == null || longitud == null) return null;
    return `https://www.google.com/maps/dir/?api=1&destination=${latitud},${longitud}`;
}
