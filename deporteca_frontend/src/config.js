// Configuración del frontend, en un solo sitio (#16).

// URL del backend vista desde el navegador (VITE_BACKEND_API_BASE).
// Vacía = misma web: las llamadas van a /api/ del mismo dominio (así funciona en producción).
// Sin definir = el backend local de desarrollo.
export const backendApiBase = import.meta.env.VITE_BACKEND_API_BASE ?? 'http://127.0.0.1:8000';

// La URL del backend para mostrarla en mensajes de error.
export const backendApiBaseVisible = backendApiBase || window.location.origin;

// Datos del titular para los textos legales (#63). Son públicos (la ley pide enseñarlos), pero son
// personales y dependen de cada instalación: se ponen en la configuración, nunca en el código.
export const titularLegal = {
    nombre: import.meta.env.VITE_LEGAL_TITULAR || '',
    nif: import.meta.env.VITE_LEGAL_NIF || '',
    domicilio: import.meta.env.VITE_LEGAL_DOMICILIO || '',
    correo: import.meta.env.VITE_LEGAL_CORREO || '',
};
