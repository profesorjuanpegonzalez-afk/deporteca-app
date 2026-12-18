import react from '@vitejs/plugin-react';
import { defineConfig, loadEnv } from 'vite';
import { VitePWA } from 'vite-plugin-pwa';

export default defineConfig(({ mode }) => {
  // Solo para esta configuración: al navegador llegan únicamente las variables VITE_*.
  const env = loadEnv(mode, import.meta.dirname, '');

  return {
    plugins: [
      react(),
      // App instalable (#54). Solo en la versión compilada: en desarrollo no hay service worker.
      VitePWA({
        // La app registra sw.js en src/instalable.js, sin recargas automáticas.
        registerType: 'prompt',
        injectRegister: false,
        // .json y no .webmanifest: nginx ya lo sirve con un tipo válido.
        manifestFilename: 'manifest.json',
        includeManifestIcons: false,
        manifest: {
          id: '/',
          name: 'DEPORTECAPP',
          short_name: 'DEPORTECAPP',
          description: 'Encuentra gimnasios, piscinas, clubes y centros deportivos cerca de ti.',
          lang: 'es',
          start_url: '/',
          scope: '/',
          display: 'standalone',
          theme_color: '#ffffff',
          background_color: '#ffffff',
          icons: [
            { src: '/icono-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
            { src: '/icono-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
            { src: '/icono-512-adaptable.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
          ],
        },
        workbox: {
          // Solo los archivos de la propia web. Nada de /api, /media ni teselas del mapa: los datos
          // de cuentas y lugares no se quedan en el dispositivo. No añadas runtimeCaching para eso.
          globPatterns: ['index.html', 'favicon.ico', 'static/**/*'],
          navigateFallback: '/index.html',
          // Rutas de Django y archivos: van siempre a la red.
          navigateFallbackDenylist: [/^\/(api|admin|static|media)(\/|$)/],
          // La versión nueva sustituye a la anterior sin esperar, pero la página abierta no se
          // recarga (se perdería un formulario a medias): se ve al volver a abrir la app.
          skipWaiting: true,
          clientsClaim: true,
          cleanupOutdatedCaches: true,
        },
      }),
    ],
    server: {
      host: true,
      port: 3000,
      strictPort: true, // la API solo acepta peticiones desde el 3000 (DJANGO_CORS_ALLOWED_ORIGINS)
      // Otros nombres desde los que se abre la app en desarrollo, p. ej. detrás de un proxy.
      allowedHosts: (env.DEV_ALLOWED_HOSTS || '').split(',').map((h) => h.trim()).filter(Boolean),
    },
    build: {
      // nginx.conf y el Dockerfile cuentan con estas dos carpetas. En /static/ no puede haber
      // una carpeta admin ni rest_framework: esas rutas van a Django.
      outDir: 'build',
      assetsDir: 'static',
      // Navegadores de 2020 en adelante, para no dejar fuera móviles con unos años.
      target: ['es2020', 'chrome87', 'edge88', 'firefox78', 'safari14'],
      // Sin Firefox: con él, el minificador añade otros tipos de letra a los de Tailwind.
      cssTarget: ['chrome87', 'edge88', 'safari14'],
    },
  };
});
