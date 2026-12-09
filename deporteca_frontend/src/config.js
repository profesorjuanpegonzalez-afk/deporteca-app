// Configuración del frontend, en un solo sitio (#16).

// URL del backend vista desde el navegador (REACT_APP_BACKEND_API_BASE).
// Vacía = misma web: las llamadas van a /api/ del mismo dominio (así funciona en producción).
// Sin definir = el backend local de desarrollo.
export const backendApiBase = process.env.REACT_APP_BACKEND_API_BASE ?? 'http://127.0.0.1:8000';

// La URL del backend para mostrarla en mensajes de error.
export const backendApiBaseVisible = backendApiBase || window.location.origin;
