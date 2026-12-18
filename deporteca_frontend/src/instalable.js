/**
 * App instalable (#54): registra el service worker que genera la compilación (vite.config.js).
 * Guarda los archivos de la web para que se abra sin conexión; nunca datos de la API.
 * Necesita HTTPS o localhost: en otro caso el navegador no ofrece serviceWorker y no se hace nada.
 */
export default function registrarServiceWorker() {
    if (!import.meta.env.PROD || !('serviceWorker' in navigator)) return;

    window.addEventListener('load', async () => {
        try {
            const registro = await navigator.serviceWorker.register('/sw.js');
            // Una app instalada puede pasar días abierta: al volver a ella se mira si hay versión nueva.
            document.addEventListener('visibilitychange', () => {
                if (document.visibilityState === 'visible') registro.update().catch(() => {});
            });
        } catch (e) {
            console.error('No se ha podido registrar el service worker:', e);
        }
    });
}
