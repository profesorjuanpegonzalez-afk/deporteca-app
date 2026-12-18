import react from '@vitejs/plugin-react';
import { defineConfig, loadEnv } from 'vite';

export default defineConfig(({ mode }) => {
  // Solo para esta configuración: al navegador llegan únicamente las variables VITE_*.
  const env = loadEnv(mode, import.meta.dirname, '');

  return {
    plugins: [react()],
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
