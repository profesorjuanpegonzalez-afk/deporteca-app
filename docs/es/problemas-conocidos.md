# Problemas conocidos

Lista de problemas detectados en la revisión del código (octubre 2026), ordenados por prioridad. Cuando se resuelva uno, bórralo de aquí en el mismo cambio.

## 🔴 Antes de desplegar

### Las claves de Google necesitan restricciones

Las variables `REACT_APP_*` acaban en el JavaScript público. La clave de Google Places (opcional) tiene que estar restringida por dominio y por API en Google Cloud Console.

### Proyecto de Firebase antiguo

La app ya no usa Firebase, pero el proyecto de Firebase sigue existiendo con datos antiguos en Firestore y Storage. Hay que cerrarlo o revisar sus reglas de seguridad para que no se pueda escribir en él (#5).

## 🟠 Arquitectura

### La URL del backend se repite

`REACT_APP_BACKEND_API_BASE` se lee en varios archivos (`hooks/useCatalogos.js`, `hooks/useBusquedaLugares.js`, `pages/FichaLugar.jsx`, `EntityRegistrationModal.jsx`) y el mensaje de error de búsqueda siempre dice `http://127.0.0.1:8000`. Hay que llevarla a un único módulo (#16).

## 🟡 Errores y detalles

- **Migración pendiente.** `makemigrations --check` detecta una migración sin crear para los modelos proxy (`ContactoPendiente`, `Lugar*`). No cambia tablas.
- **`lugares_django.json` no se puede cargar.** Tiene BOM de Windows al principio y usa un esquema antiguo (`tipo_competicion` como texto en vez de clave foránea). Solo lo usa `migrate_to_firestore.py`; para datos de prueba usa `seed_demo_lugares`.
- **Teselas de OpenStreetMap en producción.** El mapa usa por defecto los servidores de OpenStreetMap, cuya [política de uso](https://operations.osmfoundation.org/policies/tiles/) no permite un uso intensivo. Para el piloto basta; con más tráfico hay que configurar otro proveedor con `REACT_APP_MAP_TILE_URL`.
- **El mensaje de error de búsqueda tiene la URL escrita a mano.** "No se ha podido conectar con el backend de búsqueda" siempre dice `http://127.0.0.1:8000`, aunque `REACT_APP_BACKEND_API_BASE` sea otra.
- **Nominatim** se usa para autocompletado y geocodificación. Su política de uso no permite autocompletado ni uso intensivo; en producción hace falta otro proveedor o una instancia propia.
- **Pocos tests.** `lugares/tests.py` solo cubre los permisos de la API.
- **11 avisos de ESLint** en el frontend. En CI, `CI=true` hace que `npm run build` los trate como errores.
- **Scripts antiguos de Firestore.** `migrate_to_firestore.py`, `deporteca_frontend/populate_regions.py` y `addProvincias.js` son de la etapa Firebase y necesitan credenciales que no están en el repo.
