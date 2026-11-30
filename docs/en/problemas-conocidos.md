!!! info "Translation"
    This page is a translation of the [Spanish version](../problemas-conocidos/), which is the source of truth. If they differ, the Spanish version is correct.

# Known issues

Issues found during the code review (October 2026), ordered by priority. When one is fixed, remove it from here in the same change.

## 🔴 Before deploying

### The Google keys need restrictions

`REACT_APP_*` variables end up in the public JavaScript. The Google Places key (optional) must be restricted by domain and by API in Google Cloud Console.

### Old Firebase project

The app no longer uses Firebase, but the Firebase project still exists with old data in Firestore and Storage. It needs closing, or its security rules reviewing so nobody can write to it (#5).

## 🟠 Architecture

### The backend URL is repeated

`REACT_APP_BACKEND_API_BASE` is read in several files (`hooks/useCatalogos.js`, `hooks/useBusquedaLugares.js`, `pages/FichaLugar.jsx`, `EntityRegistrationModal.jsx`), and the search error message always says `http://127.0.0.1:8000`. It should move into a single module (#16).

## 🟡 Bugs and details

- **Pending migration.** `makemigrations --check` detects an uncreated migration for the proxy models (`ContactoPendiente`, `Lugar*`). It doesn't change any tables.
- **`lugares_django.json` can't be loaded.** It starts with a Windows BOM and uses an old schema (`tipo_competicion` as text instead of a foreign key). Only `migrate_to_firestore.py` uses it; for test data use `seed_demo_lugares`.
- **OpenStreetMap tiles in production.** By default the map uses the OpenStreetMap tile servers, whose [usage policy](https://operations.osmfoundation.org/policies/tiles/) doesn't allow heavy use. That's fine for the pilot; with more traffic, configure another provider with `REACT_APP_MAP_TILE_URL`.
- **The search error message has a hardcoded URL.** "No se ha podido conectar con el backend de búsqueda" always says `http://127.0.0.1:8000`, even when `REACT_APP_BACKEND_API_BASE` is different.
- **Nominatim** is used for autocomplete and geocoding. Its usage policy forbids autocomplete and heavy use; production needs another provider or a self-hosted instance.
- **Few tests.** `lugares/tests.py` only covers the API permissions.
- **11 ESLint warnings** in the frontend. In CI, `CI=true` makes `npm run build` treat them as errors.
- **Old Firestore scripts.** `migrate_to_firestore.py`, `deporteca_frontend/populate_regions.py` and `addProvincias.js` date from the Firebase stage and need credentials that aren't in the repo.
