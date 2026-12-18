# Frontend de Deporteca

React 18 + [Vite](https://vite.dev/) + Tailwind CSS + Leaflet. Necesita Node.js 22.12 o superior.

```bash
npm ci
cp .env.example .env
npm start        # desarrollo, en http://localhost:3000
npm run lint     # ESLint: falla también con los avisos
npm run build    # versión de producción, en build/
```

- `vite.config.js`: servidor de desarrollo y compilación. `eslint.config.js`: reglas de ESLint.
- App instalable: el manifiesto y el service worker salen de `vite.config.js`, solo al compilar. Los iconos (`public/icono-*.png`, `favicon.ico`) son `src/assets/logo.png` centrado sobre blanco.
- Las variables `VITE_*` de `.env` acaban en el JavaScript público: nunca pongas secretos en ellas.
- Los archivos con JSX llevan la extensión `.jsx`.

Con Docker, variables de entorno y problemas habituales: `docs/es/puesta-en-marcha.md`. Cómo está organizado el código: `docs/es/arquitectura.md`.
