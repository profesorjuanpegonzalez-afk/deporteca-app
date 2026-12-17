// Visitas a la ficha y clics en los contactos de un lugar (#46), para el ranking (#55).
// La API solo suma un contador por lugar, tipo y día: no se guarda nada de quien visita.
import { backendApiBase } from './config';
import { leerCookie } from './cuenta/api';

/**
 * Cuenta una interacción con un lugar. tipo: 'visita' | 'telefono' | 'email' | 'web' |
 * 'instagram' | 'x' | 'como_llegar'. No espera respuesta ni avisa de errores: si falla,
 * la web sigue igual. keepalive deja terminar la petición aunque el enlace cambie de página.
 */
export function registrarInteraccion(lugarId, tipo) {
    if (lugarId == null) return;
    try {
        fetch(`${backendApiBase}/api/lugares/${encodeURIComponent(lugarId)}/interaccion/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                // Con sesión iniciada la API pide el token CSRF; sin sesión no hace falta.
                'X-CSRFToken': leerCookie('csrftoken'),
            },
            body: JSON.stringify({ tipo }),
            credentials: 'include',
            keepalive: true,
        }).catch(() => {});
    } catch (e) {
        // sin fetch (navegadores muy antiguos): no se cuenta
    }
}
