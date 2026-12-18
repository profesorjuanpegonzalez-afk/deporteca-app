!!! info "Translation"
    This page is a translation of the [Spanish version](../arquitectura/), which is the source of truth. If they differ, the Spanish version is correct.

# Architecture

## Overview

```mermaid
flowchart LR
    U[Browser] --> FE[React frontend<br/>localhost:3000]
    FE -- "REST /api/*" --> BE[Django + DRF backend<br/>127.0.0.1:8000]
    BE --> DB[(PostgreSQL)]
    BE -. "geocoding" .-> NOM[Nominatim / OpenStreetMap]
    FE -. "address autocomplete" .-> GP[Google Places]
    FE -. "map tiles" .-> MAP[OpenStreetMap]
    ADM[Administrators] --> DA[Django admin<br/>/admin/]
    DA --> DB
```

- **Frontend** (`deporteca_frontend/`): a single React app, built with Vite (`vite.config.js`). `App.jsx` sets up the menu and the routes. The filter catalogues load in `hooks/useCatalogos.js`; filters, search and pagination live in `hooks/useBusquedaLugares.js`. `pages/Portada.jsx` is the landing search and `MainContent.jsx` the results (list and map; #44: the «Lista» / «Mapa» buttons, plus a floating «Ver mapa» / «Ver lista» button on mobile, only switch the view: search and filters live in `App.jsx` and `useBusquedaLugares`, so they are kept and no new request is made; #53: on mobile and tablet the filters are collapsed behind «Mostrar filtros», which shows how many are set); the other components (`LugarCard`, `MapComponent`, etc.) receive data and functions through props. Pages use `react-router-dom`: `Header.jsx` is the top menu and the routes (`/`, `/lugar/:id`, `/ranking`, `/articulos`, `/contacto`) are defined in `App.jsx`; new pages go in `src/pages/`. Each venue has its own page with a shareable URL, `/lugar/:id` (`pages/FichaLugar.jsx`), which reads `/api/lugares/:id/`: clicking a card or a map marker opens it. **Articles** (#29): `/articulos` (`pages/Articulos.jsx`) reads `/api/articulos/` and shows the same card for both kinds; an own article's card leads to `/articulos/:slug` (`pages/ArticuloPagina.jsx`, #30, reads `/api/articulos/:slug/`) and an external one's opens the other website in a new tab. **Ranking** (#55): `/ranking` (`pages/Ranking.jsx`) reads `/api/ranking/` (most-viewed venues and most-searched sports and venue types); filters and period live in the URL (`/ranking?provincia_id=2&dias=90`), so a specific ranking can be shared. **«Mi espacio»** (#73) is the managers' private area, under `/cuenta/...`: sign in (`/cuenta/entrar`), create an account (`/cuenta/registro`), register a venue with the 3-step wizard (`/cuenta/alta`, #32: account, sports information and location; this is what «Registrar entidad» opens), confirm the email with the code (`/cuenta/confirmar`), change the password with a code (`/cuenta/recuperar`), my venues (`/cuenta`) and edit one (`/cuenta/lugar/:id`: profile, logo, offers, status «En revisión» / «Activo» / «Verificado» / «Cuota vencida» (fee expired) and a preview of the public page). The screens live in `src/pages/cuenta/`; API calls, the session (`SesionProvider`) and shared pieces in `src/cuenta/`. They use allauth's cookie session, so the website and the API must share the same domain. The sign-in routes match `HEADLESS_FRONTEND_URLS` in `settings.py`. The public page and the preview share `FichaContenido` (`pages/FichaLugar.jsx`). In production, the server must return `index.html` for any path. The backend URL is read in one place, `src/config.js`.
- **Backend** (`deporteca_project/`): a Django project with a single app, `lugares`, containing the models, the API (DRF), filters, signals and the Django admin configuration.
- **Django admin** (`/admin/`): the real management panel. Login takes a password and a [second factor](produccion.md#two-factor-authentication-2fa) (#68): the screens are in `lugares/acceso_personal.py`, and `PersonalCon2FAMiddleware` treats any staff session that hasn't passed it as anonymous, in the API too. This is where requests are reviewed, organisations approved, venues created, edited and deleted, and catalogues edited. In the web app, each manager can only edit the safe fields of their own venues, from «Mi espacio».

## Search flow

This is the main flow of the application.

```mermaid
sequenceDiagram
    participant N as Browser
    participant R as React (App.jsx)
    participant D as Django API
    participant P as PostgreSQL
    R->>D: GET /api/deportes/, /api/provincias/, ... (catalogues)
    D->>P: query
    D-->>R: lists for the filters
    N->>R: picks filters and searches
    R->>D: GET /api/lugares/busqueda-avanzada/?deporte_id=..&provincia_id=..
    D->>P: filters venues and offers
    D->>D: filters by radius (geopy) and by "publishable"
    D->>P: stores SearchLog
    D-->>R: { count, page, results }
    R-->>N: cards + map markers
```

1. On startup the frontend loads every **catalogue** from Django (sports, provinces, autonomous communities, sexes, age categories, event, competition and service types, venue types, facility services). These fill the filter dropdowns.
2. A search calls `busqueda-avanzada`. Django:
    - searches the text in name, description, address and the sport of active offers, ranking names that **start** with the text highest;
    - filters by province, community, venue type, accessibility, facility services and by **sports offers** (sport, sex, age, competition, service, all exact matches and met by **one and the same** active **offer**);
    - if it receives a starting point (`latitud`, `longitud`), computes the distance to each venue and sorts by it; with `radio_km`, it also keeps only the venues inside that radius;
    - **returns only publishable venues** (see [Entity lifecycle](ciclo-de-vida-entidad.md));
    - records the search in `SearchLog` for the statistics.
3. The frontend renders the results as cards and as markers on the Leaflet map.

## Where the data lives

Everything is in Django (PostgreSQL). The web app hasn't used Firebase since #12.

| Feature | Writes to | Reads from |
|---|---|---|
| Search, map and cards | — | **Django** |
| Create, edit and delete venues, catalogues and logos | **Django admin** (`/admin/`) | Django |
| Contact page | **Django** (`/api/contactos/`) | Django admin |
| Manager accounts | **Django** (`/api/auth/`) | Django |
| Venue sign-up with an account | **Django** (`/api/altas/`) | Django admin and «Mi espacio» |
| Profile, logo and offers, by the venue's manager | **Django** (`/api/mi-lugar/`) | Django |
| Searches, visits and clicks (no personal data) | **Django** (`SearchLog`, `InteraccionLugar`) | Django (`/api/ranking/`) and Django admin |
| Suggest a place (API only, no form on the website) | **Django** (`/api/sugerencias/`) | Django admin |
| Articles (draft / published) | **Django admin** (`/admin/`) | Django (`/api/articulos/`, published only) |

## External services

| Service | What for | Where |
|---|---|---|
| Nominatim (OpenStreetMap) or a compatible service (`DEPORTECA_GEOCODER_URL`, #47) | Geocoding addresses to coordinates | Backend only (`lugares/geocodificacion.py`): `Lugar.save()`, `/api/address-suggestions/search/` and the `address_query` filter. The site uses it through the API |
| Google Places (optional, only with a key) | Address autocomplete in «Cerca de» | Frontend (`PlaceAutocomplete.jsx`) |
| Google Fonts | Typefaces | Frontend (`index.css`) |
| OpenStreetMap (configurable) | Map tiles | Frontend (`MapComponent.jsx`) |
| SMTP (`EMAIL_HOST`, #51) | Email notice for new requests and messages, notice to the manager when their venue appears on the site, and the managers' account codes | Backend (`lugares/signals.py` and allauth) |
