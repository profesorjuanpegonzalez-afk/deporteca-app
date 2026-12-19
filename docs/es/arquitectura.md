# Arquitectura

## Visión general

```mermaid
flowchart LR
    U[Navegador] --> FE[Frontend React<br/>localhost:3000]
    FE -- "REST /api/*" --> BE[Backend Django + DRF<br/>127.0.0.1:8000]
    BE --> DB[(PostgreSQL)]
    BE -. "geocodificación" .-> NOM[Nominatim / OpenStreetMap]
    FE -. "autocompletado de direcciones" .-> GP[Google Places]
    FE -. "teselas del mapa" .-> MAP[OpenStreetMap]
    ADM[Administración] --> DA[Django admin<br/>/admin/]
    DA --> DB
```

- **Frontend** (`deporteca_frontend/`): una única aplicación React, compilada con Vite (`vite.config.js`). `App.jsx` monta el menú y las rutas. Los catálogos de los filtros se cargan en `hooks/useCatalogos.js`; los filtros, la búsqueda y la paginación están en `hooks/useBusquedaLugares.js`. `pages/Portada.jsx` es el buscador inicial y `MainContent.jsx` los resultados (lista y mapa; #44: los botones «Lista» / «Mapa», y en móvil un botón flotante «Ver mapa» / «Ver lista», solo cambian la vista: la búsqueda y los filtros viven en `App.jsx` y `useBusquedaLugares`, así que se mantienen y no se repite la petición; #53: en móvil y tableta los filtros van plegados tras «Mostrar filtros», que indica cuántos hay puestos). Si una búsqueda no encuentra nada, `SinResultados.jsx` dice qué filtros hay puestos y deja quitarlos uno a uno, ampliar la distancia o quitarlo todo: un filtro nuevo hay que añadirlo también a `filtrosQueRecortan`, en `MainContent.jsx`. Los demás componentes (`LugarCard`, `MapComponent`, etc.) reciben datos y funciones por props. Las páginas usan `react-router-dom`: `Header.jsx` es el menú superior y las rutas (`/`, `/lugar/:id`, `/ranking`, `/articulos`, `/ayuda`, `/como-funciona`, `/contacto`) se definen en `App.jsx`; las páginas nuevas van en `src/pages/`. `/como-funciona` (`pages/ComoFunciona.jsx`, enlazada desde la portada) explica a los visitantes cómo buscar, qué significa «Verificado» y en qué orden salen los lugares: si cambia el orden en `busqueda_avanzada` o la regla de la cuota, hay que revisar ese texto. Comparte el diseño (`PaginaTemas.jsx`) con `/ayuda`. Cada lugar tiene su ficha con URL propia, `/lugar/:id` (`pages/FichaLugar.jsx`), que lee `/api/lugares/:id/`: al pulsar una tarjeta o un marcador del mapa se abre esa página. **Artículos** (#29): `/articulos` (`pages/Articulos.jsx`) lee `/api/articulos/` y muestra una tarjeta igual para los dos tipos; la de un artículo propio lleva a `/articulos/:slug` (`pages/ArticuloPagina.jsx`, #30, lee `/api/articulos/:slug/`) y la de uno externo abre la otra web en una pestaña nueva. **Ranking** (#55): `/ranking` (`pages/Ranking.jsx`) lee `/api/ranking/` (lugares más vistos y deportes y tipos de lugar más buscados); los filtros y el periodo van en la URL (`/ranking?provincia_id=2&dias=90`), así un ranking concreto se puede compartir. **«Mi espacio»** (#73) es la zona privada de los gestores, en `/cuenta/...`: entrar (`/cuenta/entrar`), crear cuenta (`/cuenta/registro`), registrar un lugar con el asistente en 3 pasos (`/cuenta/alta`, #32: cuenta, información deportiva y ubicación; es lo que abre «Registrar entidad»), confirmar el correo con el código (`/cuenta/confirmar`), cambiar la contraseña con código (`/cuenta/recuperar`), mis lugares (`/cuenta`) y editar uno (`/cuenta/lugar/:id`: ficha, logo, ofertas, estado «En revisión» / «Activo» / «Verificado» / «Cuota vencida» y vista previa de la ficha pública). La primera vez que un gestor con algún lugar abre `/cuenta` en un navegador, un recorrido de 3 o 4 pasos (`src/cuenta/Recorrido.jsx`) señala las partes marcadas con `data-recorrido`; el botón «Ayuda» lo repite y enlaza a `/ayuda` (`pages/Ayuda.jsx`), la página pública con las dudas más comunes. Si cambian los estados, los botones o los pasos del alta, hay que revisar esos textos. Las pantallas están en `src/pages/cuenta/`; las llamadas a la API, la sesión (`SesionProvider`) y las piezas comunes en `src/cuenta/`. Los campos de los formularios usan `Campo` (`src/cuenta/ui.jsx`): con `requerido` pinta el asterisco, y si falta algo lo dice junto al campo; el `required` va además en el propio input. Usan la sesión con cookie de allauth, así que web y API tienen que ir en el mismo dominio. Las rutas de acceso coinciden con `HEADLESS_FRONTEND_URLS` de `settings.py`. La ficha pública y la vista previa comparten `FichaContenido` (`pages/FichaLugar.jsx`). En producción, el servidor debe devolver `index.html` para cualquier ruta. La URL del backend se lee en un solo sitio, `src/config.js`.
- **App instalable** (#54): la versión compilada lleva un manifiesto (`manifest.json`, nombre DEPORTECAPP) y un service worker (`sw.js`), que genera `vite-plugin-pwa` con la configuración de `vite.config.js`. El service worker guarda **solo los archivos de la propia web**, para que se abra sin conexión y lo avise (`AvisoConexion.jsx`). La API, las imágenes subidas y el mapa van siempre a la red: los datos de cuentas y lugares no se quedan en el dispositivo. Tampoco responde a `/api`, `/admin`, `/static/admin` ni `/media`, que son de Django. Una versión nueva se descarga sola y se ve al volver a abrir o recargar la app; nunca recarga la página por su cuenta, para no perder un formulario a medias. Necesita HTTPS o `localhost`, y el servidor de desarrollo no lo incluye.
- **Backend** (`deporteca_project/`): un proyecto Django con una sola app, `lugares`, que contiene modelos, API (DRF), filtros, señales y la configuración del Django admin.
- **Django admin** (`/admin/`): es el panel real de gestión. Se entra con contraseña y [doble factor](produccion.md#doble-factor-2fa) (#68): las pantallas están en `lugares/acceso_personal.py` y `PersonalCon2FAMiddleware` trata como anónima cualquier sesión del personal que no lo haya pasado, también en la API. Aquí se revisan solicitudes, se aprueban entidades, se crean, editan y borran lugares y se editan catálogos. En la app web, cada gestor solo edita los datos seguros de sus propios lugares desde «Mi espacio».

## Flujo de búsqueda

Es el flujo principal de la aplicación.

```mermaid
sequenceDiagram
    participant N as Navegador
    participant R as React (App.jsx)
    participant D as Django API
    participant P as PostgreSQL
    R->>D: GET /api/deportes/, /api/provincias/, ... (catálogos)
    D->>P: consulta
    D-->>R: listas para los filtros
    N->>R: elige filtros y busca
    R->>D: GET /api/lugares/busqueda-avanzada/?deporte_id=..&provincia_id=..
    D->>P: filtra lugares y ofertas
    D->>D: filtra por radio (geopy) y por "publicable"
    D->>P: guarda SearchLog
    D-->>R: { count, page, results }
    R-->>N: tarjetas + marcadores en el mapa
```

1. Al arrancar, el frontend carga todos los **catálogos** desde Django (deportes, provincias, comunidades autónomas, sexos, categorías de edad, tipos de evento, competición y servicio, tipos de lugar, servicios de la instalación). Con ellos rellena los desplegables de filtros.
2. Al buscar, llama a `busqueda-avanzada`. Django:
    - busca el texto en nombre, descripción, dirección y deporte de las ofertas activas, y da más relevancia a los nombres que **empiezan** por el texto;
    - filtra por provincia, comunidad, tipo de lugar, accesibilidad, servicios de la instalación y por las **ofertas deportivas** (deporte, sexo, edad, competición, servicio, todas con coincidencia exacta y cumplidas por **una misma oferta** activa);
    - si recibe un punto de partida (`latitud`, `longitud`), calcula la distancia a cada lugar y ordena por ella; con `radio_km`, además, se queda solo con los lugares dentro de ese radio;
    - **devuelve solo lugares publicables** (ver [Ciclo de vida de una entidad](ciclo-de-vida-entidad.md));
    - registra la búsqueda en `SearchLog` para las estadísticas.
3. El frontend pinta los resultados como tarjetas y como marcadores en el mapa Leaflet.

## Dónde se guardan los datos

Todo está en Django (PostgreSQL). La app web no usa Firebase desde #12.

| Funcionalidad | Escribe en | Lee de |
|---|---|---|
| Búsqueda, mapa y tarjetas | — | **Django** |
| Crear, editar y borrar lugares, catálogos y logos | **Django admin** (`/admin/`) | Django |
| Página de contacto | **Django** (`/api/contactos/`) | Django admin |
| Cuentas de gestores | **Django** (`/api/auth/`) | Django |
| Alta de un lugar con cuenta | **Django** (`/api/altas/`) | Django admin y «Mi espacio» |
| Ficha, logo y ofertas, por su gestor | **Django** (`/api/mi-lugar/`) | Django |
| Búsquedas, visitas y clics (sin datos personales) | **Django** (`SearchLog`, `InteraccionLugar`) | Django (`/api/ranking/`) y Django admin |
| Sugerir un lugar (solo API, sin formulario en la web) | **Django** (`/api/sugerencias/`) | Django admin |
| Artículos (borrador / publicado) | **Django admin** (`/admin/`) | Django (`/api/articulos/`, solo publicados) |

## Servicios externos

| Servicio | Para qué | Dónde |
|---|---|---|
| Nominatim (OpenStreetMap) o un servicio compatible (`DEPORTECA_GEOCODER_URL`, #47) | Geocodificar direcciones a coordenadas | Solo el backend (`lugares/geocodificacion.py`): `Lugar.save()`, `/api/address-suggestions/search/` y el filtro `address_query`. La web lo usa a través de la API |
| Google Places (opcional, solo con clave) | Autocompletado de direcciones en «Cerca de» | Frontend (`PlaceAutocomplete.jsx`) |
| Google Fonts | Tipos de letra | Frontend (`index.css`) |
| OpenStreetMap (configurable) | Teselas del mapa | Frontend (`MapComponent.jsx`) |
| SMTP (`EMAIL_HOST`, #51) | Aviso por email de nuevas solicitudes y mensajes, aviso al gestor cuando su lugar sale en la web y códigos de las cuentas de gestores | Backend (`lugares/signals.py` y allauth) |
