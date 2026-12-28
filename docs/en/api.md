!!! info "Translation"
    This page is a translation of the [Spanish version](../api/), which is the source of truth. If they differ, the Spanish version is correct.

# API

The REST API is built with Django REST Framework and lives under `/api/`. Routes are defined in `deporteca_project/lugares/urls.py` and views in `lugares/views.py`.

In development, open `http://127.0.0.1:8000/api/` in a browser to use DRF's **browsable API**.

!!! note "Permissions"
    The API is **closed by default**: only staff (`is_staff`) with a Django session can use it, except for routes marked *Public*. The public API **doesn't create, edit or delete venues**: that happens in the Django admin (`/admin/`). A manager with an account can register a venue pending review at [`/api/altas/`](#venue-sign-up-with-an-account-apialtas). A venue's manager edits the safe fields of its profile through [`/api/mi-lugar/`](#managers-mi-espacio-apimi-lugar).

## Venues (`lugares`)

| Method | Path | Permission | Description |
|---|---|---|---|
| GET | `/api/lugares/` | Public | List with filters (`LugarFilter`), verified venues first. The public only gets **publishable** venues, without internal data (CIF, approval state, fee and its date, documentation), but with `verificado` (`true`/`false`). If it isn't verified, `telefono`, `email` and `web` come back as `null` (direct contact only for verified venues, #38); staff see everything |
| GET | `/api/lugares/{id}/` | Public | Venue detail (404 if not publishable, except for staff) |
| GET | `/api/lugares/busqueda-avanzada/` | Public | **Main search** (see below) |
| GET | `/api/lugares/tipos-lugar/` | Public | Possible `tipo` values |
| GET | `/api/lugares/{id}/estado-publicacion/` | Admin | Whether the venue is publishable, active and verified, and what it's missing |
| GET | `/api/lugares/panel-estado/` | Admin | Publication status of every venue |
| GET | `/api/lugares/pendientes-aprobacion/` | Admin | Venues in `pending` |
| POST | `/api/lugares/{id}/aprobar/` | Admin | → `approved` |
| POST | `/api/lugares/{id}/rechazar/` | Admin | → `rejected` |
| POST | `/api/lugares/{id}/inactivar/` | Admin | → `inactive` |
| GET | `/api/lugares/estadisticas-busqueda/` | Admin | `SearchLog` statistics, with filters and grouping (see below) |
| POST | `/api/lugares/{id}/interaccion/` | Public | Counts a visit to the venue page or a click on a contact (see below) |

### `busqueda-avanzada`

Returns **publishable** venues only (the rule depends on `DEPORTECA_MOSTRAR_NO_VERIFICADOS`, see [Entity lifecycle](ciclo-de-vida-entidad.md#active-and-verified)). **Verified venues come first**; within each group, by relevance (with `q`) and name. Paginated response:

```json
{ "count": 3, "page": 1, "page_size": 20, "results": [ { "id": 1, "nombre": "…", "ofertas_deportivas": [ … ] } ] }
```

| Parameter | Type | Effect |
|---|---|---|
| `q` | text | Searches name, description, address and the sport of active offers (not paused ones). Sorted by relevance: names that start with the text first, then names that contain it, then the rest. With sports-offer filters, the offer whose sport matches must meet them too. Ignores case and accents: «fútbol» and «futbol» give the same results (#155); «ñ» and «n» also count as the same |
| `provincia_id`, `comunidad_autonoma_id` | id | Location |
| `tipo_lugar` | text | `gimnasio`, `piscina`, `centro`, `club_asociacion`, `otro` |
| `deporte_id`, `sexo_id`, `categoria_edad_id`, `tipo_competicion_id`, `tipo_servicio_oferta_id` | id | Sports-offer filters. When combined, **one and the same offer** must match them all ("football" + "female" = a women's football offer, not a venue with men's football and women's basketball). Paused offers don't count |
| `accesible` | `true` | Accessible venues only |
| `servicio_id` | id | Only venues with that facility service (`/api/servicios/`: changing rooms, parking…) |
| `tipo_evento_id`, `con_eventos`, `sin_eventos` | id / `true` | Event filters. Events that are over don't count |
| `latitud`, `longitud` | number | Starting point: sorts by distance (verified venues still come first; venues without coordinates last) and fills `distance_from_query_point` (km) on each venue |
| `radio_km` | number | With `latitud` and `longitud`: only venues inside the radius. Ignored without a starting point, or if 0 or negative |
| `page`, `page_size` | number | Pagination (`page_size` max. 100, default 20) |
| `include_not_publishable` | `true` | Include non-publishable venues (only takes effect for admins) |

Every search (first page only: «Cargar más» doesn't count again) is stored in [`SearchLog`](modelo-de-datos.md#analytics-searchlog) for the statistics, with no data about who searched.

### `estadisticas-busqueda`

Staff only. Counts the stored searches (#60). Accepts the same filters as the search, in any combination: `provincia_id`, `comunidad_autonoma_id`, `deporte_id`, `tipo_lugar`, `tipo_servicio_oferta_id`, `sexo_id` (gender), `categoria_edad_id`, `tipo_competicion_id`, plus `desde` / `hasta` (`YYYY-MM-DD` dates, inclusive). An invalid value answers 400.

- Always: `total_busquedas`, the 10 most-searched values of each filter (`top_provincias`, `top_deportes`, `top_tipos_lugar`, `top_tipos_servicio`, `top_categorias_edad`, `top_generos`), `top_queries` (search text) and `serie_diaria`.
- With `agrupar_por` (comma-separated list of `provincia`, `comunidad_autonoma`, `deporte`, `tipo_lugar`, `tipo_servicio`, `genero`, `categoria_edad`, `tipo_competicion`, `dia`): `agrupado`, one row per combination with the id (or key), the `…_nombre` and the `total`, highest first. `null` = searches without that filter.

```text
GET /api/lugares/estadisticas-busqueda/?deporte_id=3&desde=2026-12-01&agrupar_por=provincia,genero
```

### `interaccion`

Called by the site when a venue page is opened and when one of its contacts is clicked (#46). Adds 1 to the day's counter in [`InteraccionLugar`](modelo-de-datos.md#analytics-interaccionlugar-visits-and-clicks); stores nothing about who did it.

```text
POST /api/lugares/12/interaccion/
{"tipo": "visita"}
```

- `tipo`: `visita`, `telefono`, `email`, `web`, `instagram`, `x` or `como_llegar`. Any other value → 400.
- Answers **204** with no body. A venue that isn't publishable or doesn't exist → 404.
- Staff and the venue's own manager get 204 but are **not counted**, so tests and reviews don't inflate the ranking.
- Per-IP limit: 60 per minute (`DJANGO_THROTTLE_INTERACCIONES`); above it, 429.
- Without a session no CSRF token is needed; when signed in it is (`X-CSRFToken`), like the rest of the API.

## Ranking (`/api/ranking/`)

`GET`, public and read-only (#55). Used by the site's `/ranking` page. Combines the stored searches ([`SearchLog`](modelo-de-datos.md#analytics-searchlog), #60) with the visits and clicks ([`InteraccionLugar`](modelo-de-datos.md#analytics-interaccionlugar-visits-and-clicks), #46).

Filters, all optional, with the same names as the search: `provincia_id`, `deporte_id`, `tipo_lugar`, `tipo_servicio_oferta_id` and `sexo_id` (**gender = the venue's audience**: male, female, mixed; never data about the person searching). `dias` = last N days (1–3660, default 30) or `todo` (all time). An invalid value → 400.

```text
GET /api/ranking/?provincia_id=2&deporte_id=5&dias=90
```

Response:

- `periodo`: `dias` (`null` with `todo`), `desde`, `hasta`.
- `total_busquedas`: searches in the period that used those filters.
- `deportes_mas_buscados` and `tipos_lugar_mas_buscados`: the top 10, with id (or key), `…_nombre` and `total`. Searches without a sport (or type) count in the total but not here.
- `lugares_mas_vistos`: the 10 **publishable** venues with the most page visits in the period (ties: more clicks) that match the filters: the venue's province and type; sport, service type and gender in **one and the same active offer** (as in the search, #43). Each row: `posicion`, `id`, `nombre`, `tipo`, `tipo_nombre`, `provincia_nombre`, `verificado`, `visitas` and `clics` (phone, email, web, social and «Cómo llegar» added up).

Returns nothing about who searches or visits. Venues that aren't publishable never appear, not even for staff.

## Catalogues (read-only)

| Path | Content |
|---|---|
| `/api/deportes/` | Sports with icon |
| `/api/sexos/` | Sex options |
| `/api/categorias-edad/` | Age categories |
| `/api/tipos-competicion/` | Competition types |
| `/api/tipos-servicio-oferta/` | Service types |
| `/api/comunidades-autonomas/` | Autonomous communities |
| `/api/provincias/` | Provinces |
| `/api/tipos-evento/` | Event types |
| `/api/eventos/` | Events that aren't over (staff see them all) |
| `/api/servicios/` | Services. Public read; write is Admin only |

## Articles (read-only)

| Method | Path | Permission | What it does |
|---|---|---|---|
| GET | `/api/articulos/` | Public | Published articles, in pages of 12 (`count`, `next`, `previous`, `results`). Without `contenido` |
| GET | `/api/articulos/{slug}/` | Public | One published article, with `contenido` |
| GET | `/api/articulos-filtros/` | Public | `categorias` and `etiquetas` (`slug` and `nombre`) with at least one published article |

List filters, which can be combined: `categoria` and `etiqueta` (their `slug`), `tipo` (`propio` or `externo`), `q` (text in the title, summary, content, source or tags, ignoring accents), `orden` (`recientes`, the default, or `antiguos`) and `pagina`. A page that doesn't exist answers 404; an unknown `tipo` or `orden`, 400.

Each article has `id`, `slug`, `titulo`, `resumen`, `imagen` (URL or `null`), `fecha`, `tipo` (`propio` = own or `externo` = external) `url_externa` and `fuente` (empty for own articles), `autor`, `categoria` (`slug` and `nombre`, or `null`) and `etiquetas`. Drafts never come out of the API, not even for staff (they answer 404); they're reviewed in the admin. See the [`Articulo`](modelo-de-datos.md#articulo-article) model.

## Public forms (`POST` only)

| Path | Creates |
|---|---|
| `/api/contactos/` | A `Contacto`, and sends an email notice. `tipo`: `alta` (organisation request, the default) or `consulta` (contact page). The website only sends `consulta`: sign-ups go through [`/api/altas/`](#venue-sign-up-with-an-account-apialtas) |
| `/api/sugerencias/` | A place `Sugerencia` (suggestion). The website has no form for it yet |

## Venue manager accounts (`/api/auth/`)

Sign-up, email confirmation, login and password change for **venue managers**, with [django-allauth](https://docs.allauth.org/en/latest/headless/) in API mode (#71). Visitors have no account; staff log in at `/admin/`, with [two-factor authentication](produccion.md#two-factor-authentication-2fa). A staff account that logs in here without the second factor counts as anonymous across the whole API (#68): to manage a venue, use a different account.

Every route starts with `/api/auth/browser/v1`. The main ones:

| Method | Path | What for |
|---|---|---|
| GET | `/auth/session` | Session status (200 when logged in, 401 otherwise). Also sets the `csrftoken` cookie |
| POST | `/auth/signup` | Sign up with `email` and `password`. Returns 401 with the `verify_email` step pending and emails a code |
| POST | `/auth/email/verify` | Confirm the email with the code (`key`). Logs in |
| POST | `/auth/login` | Log in with `email` and `password` (confirmed email only) |
| DELETE | `/auth/session` | Log out |
| POST | `/auth/password/request` | Ask for a password-change code (`email`) |
| POST | `/auth/password/reset` | New password with the code (`key`, `password`) |

- **Cookie session** (`sessionid`, `HttpOnly`) and **CSRF**: every `POST`/`DELETE` sends the `X-CSRFToken` header with the value of the `csrftoken` cookie. Site and API share one domain, so there's no cross-site setup.
- **Codes, not links**: confirmation and password emails carry an 8-character code (for example `HTSV-LMDM`) that the user types on the site.
- **Limits**: after 5 failed logins for the same email within 5 minutes (or 10 per minute from one IP), the response is `too_many_login_attempts`. Sign-ups and code requests are limited too.
- **Change notice**: when the password is changed with the code, the account gets an email saying so, with the link to change it again if it wasn't the owner. If that email fails, the password still changes and the error is logged (`lugares/cuentas.py`). Changes made from the admin or with `changepassword` send no notice.
- **No hints**: asking for a password change, or signing up with an email that already exists, gives the same answer as with a new one.
- Emails go out over SMTP if `EMAIL_HOST` is set (otherwise to the console; see [Email](produccion.md#email)) and link to `DJANGO_FRONTEND_URL`.

## Venue sign-up with an account (`/api/altas/`)

Once the account is confirmed (sign-up and code from [Venue manager accounts](#venue-manager-accounts-apiauth)), `POST /api/altas/` registers a new venue (#33). A session and CSRF are required; without a session, 403. It shares the public forms' rate limit (`DJANGO_THROTTLE_FORMULARIOS`).

| Field | Required | Notes |
|---|---|---|
| `nombre_contacto` | Yes | Contact person (goes into the request) |
| `entidad` | Yes | Venue name |
| `cif` | Yes | Stored in upper case |
| `tipo` | No | `gimnasio`, `piscina`, `centro`, `club_asociacion`, `otro` (default) |
| `descripcion`, `telefono`, `web`, `instagram_link`, `x_link`, `direccion` | No | |
| `provincia`, `comunidad_autonoma` | No | Ids. With a province, the region comes from it |
| `latitud`, `longitud` | No | Both or neither |
| `deportes` | No | List of ids (max. 30): one offer per sport |

- Creates the `Lugar` as `pending`, without subscription, with `gestor` = the account and `email` = its address. It doesn't show on the map or in search until staff activate it.
- Also creates the usual request (`Contacto` with `tipo = alta`, linked to the venue), so the admin notice and the email to staff work as before.
- Returns 201 with the venue as in `/api/mi-lugar/{id}/`. Staff-only fields (`estado_aprobacion`, `suscripcion_activa`, `gestor`…) are ignored if sent.

## Manager's «Mi espacio» (`/api/mi-lugar/`)

A venue's manager (the `gestor` field: set by the account sign-up or by staff in the admin) maintains its profile and offers (#72). A session is required (see [Venue manager accounts](#venue-manager-accounts-apiauth)), plus CSRF on every `PATCH`/`POST`/`DELETE`.

| Method | Path | Description |
|---|---|---|
| GET | `/api/mi-lugar/` | My venues (list, not paginated) |
| GET, PATCH | `/api/mi-lugar/{id}/` | One of my venues: read and edit |
| GET, POST | `/api/mi-lugar/{id}/ofertas/` | The venue's offers: list and create |
| GET, PATCH, DELETE | `/api/mi-lugar/{id}/ofertas/{offer}/` | One offer: read, edit, delete |

- **Editable**: `descripcion`, `telefono`, `web`, `instagram_link`, `x_link`, `email`, `logo` (image up to 2 MB, sent as `multipart/form-data`; replaces `logo_url`), `servicios` (list of ids) and `accesible`.
- **Read-only** (ignored if sent in a `PATCH`): `nombre`, `cif`, `tipo`, location, `estado_aprobacion`, `suscripcion_activa`, `suscripcion_hasta`, `verificado`, `requiere_documentacion`, `motivo_documentacion`, `puede_publicar_contenido`, `avisos_publicacion`. Staff change them in the admin.
- **Calculated** (read-only): `tiene_logo` (also `true` when the logo is an external address set by staff, `logo_url`, which isn't sent here) and `ofertas_activas` (how many offers aren't paused). The website's «Completa tu ficha» checklist uses them.
- **Offers**: `deporte` (required), `sexo_permitido`, `categoria_edad`, `tipo_competicion`, `tipo_servicio` (ids) and `activa`. The server sets the venue. The response adds the names (`deporte_nombre`, etc.). A repeated combination returns 400.
- Changes go live immediately, with no new review.
- **Permissions**: without a session, 403. Another account's venue returns **404** (it doesn't reveal whether it exists). Staff only see the venues they manage here.

On the website, these routes and the [venue manager accounts](#venue-manager-accounts-apiauth) ones are used by the «Mi espacio» screens (#73), under `/cuenta/...`: see [Architecture](arquitectura.md).

## Utilities

| Path | Description |
|---|---|
| `GET /api/address-suggestions/search/?query=…` | Up to 5 addresses with coordinates from the configured provider (Nominatim by default) |
