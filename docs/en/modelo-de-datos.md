!!! info "Translation"
    This page is a translation of the [Spanish version](../modelo-de-datos/), which is the source of truth. If they differ, the Spanish version is correct.

# Data model

All models live in `deporteca_project/lugares/models.py`. The database is PostgreSQL.

## Diagram

```mermaid
erDiagram
    ComunidadAutonoma ||--o{ Provincia : contains
    ComunidadAutonoma ||--o{ Lugar : ""
    Provincia ||--o{ Lugar : ""
    Lugar ||--o{ OfertaDeportiva : offers
    Lugar ||--o{ Evento : organises
    Lugar }o--o{ Servicio : has
    Deporte ||--o{ OfertaDeportiva : ""
    Sexo ||--o{ OfertaDeportiva : ""
    CategoriaEdad ||--o{ OfertaDeportiva : ""
    TipoCompeticion ||--o{ OfertaDeportiva : ""
    TipoServicioOferta ||--o{ OfertaDeportiva : ""
    TipoEvento ||--o{ Evento : ""
    Contacto }o--o| Lugar : "lugar_vinculado"
    Usuario |o--o{ Lugar : "gestor"
    Contacto }o--o| Provincia : ""
    Lugar ||--o{ InteraccionLugar : "visits and clicks"
```

## Main entity: `Lugar` (venue)

A venue is a sports organisation that appears in the search.

| Field | Purpose |
|---|---|
| `nombre`, `descripcion`, `tipo` | Basic data. `tipo`: `gimnasio` (gym), `piscina` (pool), `centro` (sports centre), `club_asociacion` (club/association), `otro` (other) |
| `cif` | Spanish tax ID. Required to publish (with the default settings) |
| `estado_aprobacion` | `pending` / `approved` / `rejected` / `inactive` |
| `suscripcion_activa` | Fee paid. Together with `suscripcion_hasta`, decides whether the venue is **verified** |
| `suscripcion_hasta` | Last day covered by the fee (optional; empty = no end date). After that date the venue is no longer verified |
| `requiere_documentacion`, `motivo_documentacion` | Computed automatically on save (duplicate name or CIF); read-only in the admin |
| `documentacion_revisada` | Ticked by staff once they've seen the documents: the duplicate no longer blocks the venue. Goes back to `False` if the name or CIF changes. Internal field: not in the API |
| `aviso_publicacion_enviado` | When the manager was emailed that the venue is now on the site (empty = not yet). Set by the app; read-only in the admin and not in the API |
| `direccion`, `latitud`, `longitud` | Location. An address without coordinates is geocoded on save |
| `comunidad_autonoma`, `provincia` | Administrative location |
| `telefono`, `email`, `web`, `instagram_link`, `x_link` | Contact |
| `logo` (file) / `logo_url` (external link) | Logo |
| `servicios` | Venue services (M2M with `Servicio`) |
| `accesible` | Accessibility |
| `gestor` | Account (Django user) that edits the venue profile and offers from «Mi espacio». Optional; one account may manage several venues. Set by the account sign-up (`/api/altas/`) or by staff in the admin |

**Computed properties:**

- `activo` (active): approved and no documentation pending.
- `verificado` (verified): `suscripcion_activa` and `suscripcion_hasta` empty or not expired. Verified venues come first in the list and the search.
- `puede_publicar_contenido`: the rule that decides whether a venue shows up in the public search. By default, active + CIF + verified; with `DEPORTECA_MOSTRAR_NO_VERIFICADOS=true`, active is enough (see [Entity lifecycle](ciclo-de-vida-entidad.md#active-and-verified)).
- `avisos_publicacion`: a list of messages explaining what the organisation is missing in order to publish.

`Lugar.objects` has the same rules as filters: `activos()`, `verificados()`, `publicables()` and `con_verificado()` (annotates `es_verificado` for ordering).

The Django admin has *proxy models* per type (`LugarGimnasio`, `LugarPiscina`, `LugarClubAsociacion`, `LugarCentroDeportivo`, `LugarOtro`). They are the same table filtered by `tipo`.

The admin menu doesn't follow the order of the models: it goes by task («Día a día» (day to day), «Contenido de la web» (site content), «Cuentas y acceso» (accounts and access), «Catálogos» and «Registros» (logs)). The groups are in `GRUPOS_DEL_MENU` (`lugares/admin.py`); a new model must be added there, otherwise it shows up at the end. The names and help texts staff see are the models' `verbose_name` and `help_text`: changing them creates a migration that doesn't touch the data.

The admin start page begins with **«Qué hay que hacer hoy»** (what needs doing today, `lugares/tareas_admin.py`): requests without a venue, venues waiting for approval, approved venues that aren't shown on the site (with the reason), fees that have expired or end within 30 days, documentation to review and contact messages from the last 7 days (there is no record of which ones have been read, so all of them count). Each card opens the list already filtered, and only people with permission for that section see it. For venues, the cards and the list's «situación» (situation) filter use the same `Lugar.objects` filters: `aprobados_ocultos()`, `cuota_por_renovar()` and `documentacion_por_revisar()`. The last two leave out rejected and inactive venues.

## `OfertaDeportiva` (sports offer)

What a venue offers: **a combination of sport × sex × age category × competition type × service type**. For example: *Basketball · Female · Under-14 · Federated · School*. The combination is unique per venue.

- Offers can be prepared before the venue is publishable; the public API only shows them once it is.
- The venue's manager creates, edits and deletes its offers through `/api/mi-lugar/{id}/ofertas/`.
- The account sign-up creates one offer per chosen sport; the manager fills in age, sex, competition and service later.
- `activa`: only active offers are returned by the API.

## `Evento` (event)

A venue's events (tournaments, open days, etc.): `titulo`, `tipo_evento`, `descripcion` (max. 140 characters), `fecha_inicio`, `fecha_fin`, `precio`, `es_gratuito`, `link_noticia`.

The public only sees those that aren't over (`Evento.objects.vigentes()`). Without a `fecha_fin`, an event lasts until the end of the day of `fecha_inicio`; with no dates at all, it always shows. Nothing is deleted: the admin still lists them all.

## Requests and suggestions

| Model | What it is | How it's created |
|---|---|---|
| `Contacto` | An organisation's sign-up request (`tipo = alta`) or a message from the contact page (`tipo = consulta`). The admin's «Solicitudes pendientes» only lists sign-ups. Holds the organisation's data, `estado_solicitud` (`pending` / `converted` / `activated` / `rejected`) and `lugar_vinculado` | Contact page (`consulta`) → `POST /api/contactos/`. Account sign-up (`alta`) → `POST /api/altas/`, which creates it along with the venue |
| `ContactoPendiente` | Proxy of `Contacto` showing only pending requests in the admin | — |
| `Sugerencia` | A user suggests a missing place: `name`, `address`, `description` | `POST /api/sugerencias/` (the website has no form for it yet) |

## `Articulo` (article)

Sport, health and training news (#26). One model for both kinds:

- **Own**: has `contenido` and is read inside the site.
- **External**: has `url_externa` and opens in a new tab.

**Exactly one** of the two must be filled in: the model validates it on save and the database enforces it too (constraint `articulo_propio_o_externo`).

| Field | Purpose |
|---|---|
| `titulo`, `resumen`, `imagen`, `fecha` | What the list shows. `resumen`: max. 300 characters; `imagen` optional; `fecha` defaults to today |
| `slug` | Last part of the address (`/api/articulos/{slug}/`). Left empty, it's built from the title and kept unique (`-2`, `-3`…) |
| `contenido` / `url_externa` | Own article or external link (one of the two) |
| `fuente` | Outlet of an external article. Empty = the link's domain |
| `autor` | Free text, optional. The admin fills in the first and last name of whoever creates it |
| `categoria` | One (`CategoriaArticulo`). Required in the admin; empty only in older articles. A category with articles can't be deleted |
| `etiquetas` | Several or none (`EtiquetaArticulo`). Own and external articles share categories and tags |
| `estado` | `borrador` (draft, default) or `publicado` (published). The public only sees published ones (`Articulo.objects.publicados()`) |
| `creado`, `actualizado` | Automatic timestamps |

The list goes from newest to oldest (`fecha`, then `creado`).

**In the admin** (*Contenido de la web → Artículos*, #28) articles are created, edited and deleted. The form separates «Artículo propio» (own article) and «Enlace externo» (external link) and warns when both or neither are filled in. A new article starts as a draft: to show it on the site, set the status to «Publicado» or use the «Publicar los artículos seleccionados» action in the list («Pasar a borrador» takes it down again). The list can be filtered by status, type, category and date, and searched by title, summary, content or source. Categories and tags have their own section; their `slug` comes from the name when they are created and doesn't change.

**On the website** (#29), published articles appear under «Artículos» in the menu (`/articulos`), each on a card with image, category, date, author, title, summary, tags and, if external, the source. They can be filtered and searched, in pages of 12, and the filters are in the address (`/articulos?categoria=noticias`). An own article is read on its own page, `/articulos/{slug}` (#30): image, date, title, summary and content, with a «Compartir» (share) button. The content is plain text: a blank line starts a new paragraph. The admin's «Ver en el sitio» (view on site) button opens that page (or the other website, for an external article); a draft shows «Artículo no encontrado» there until it's published.

## Catalogues

Small tables holding the filter values. Managed in the Django admin and loaded with `python manage.py seed_catalogos`:

`CategoriaArticulo` · `Deporte` (with icon: `icon_image` or `icon_url`) · `Sexo` · `CategoriaEdad` · `TipoCompeticion` · `TipoServicioOferta` · `TipoEvento` · `Servicio` · `ComunidadAutonoma` · `Provincia`

## Analytics: `SearchLog`

Every search in `busqueda-avanzada` (#60) stores one row with the chosen filters (`provincia`, `comunidad_autonoma`, `deporte`, `tipo_lugar`, `tipo_servicio_oferta`, `sexo` = gender, `categoria_edad`, `tipo_competicion`), the search text (`query`), the number of results and the date (`created_at`). Only the first page counts: «Cargar más» adds no rows.

- **No personal data**: nothing about who searched is stored (no user, no IP, no browser).
- An id missing from the catalogue or an unknown `tipo_lugar` is stored empty.
- Aggregated queries on the model: `SearchLog.objects.filtrar(provincia=…, genero=…, desde=…, hasta=…)` and `.agrupar('provincia', 'deporte', …)` (also `'dia'`), by any combination of filters. Used by `GET /api/lugares/estadisticas-busqueda/` (staff only, see [API](api.md#estadisticas-busqueda)) and by the public ranking `GET /api/ranking/` (#55, see [API](api.md#ranking-apiranking)).
- In the admin (*Búsquedas en la web*) they can be viewed and deleted, but not created or edited.

## Analytics: `InteraccionLugar` (visits and clicks)

How many times each venue's page is opened and its contacts are clicked (#46), for the ranking (#55). It's a **daily counter**: one row per `lugar`, `tipo` and `dia`, with the accumulated `total` (unique constraint `interaccion_una_fila_por_dia`).

- `tipo`: `visita` (`/lugar/:id` is opened), `telefono`, `email`, `web`, `instagram`, `x`, `como_llegar` (on the venue page or in the results map popup). Everything except `visita` counts as a click.
- **No personal data**: nothing about who, no IP, no browser, no time of day; only venue, type, day and count.
- Staff, the venue's own manager and the «Mi espacio» preview aren't counted.
- `InteraccionLugar.registrar(lugar, tipo)` adds 1 to today (safe with concurrent requests). Queries: `InteraccionLugar.objects.entre(desde=…, hasta=…).por_lugar()` → rows `{lugar, visitas, clics}`, most visits first.
- The site calls it with `POST /api/lugares/{id}/interaccion/` (see [API](api.md#interaccion)). Deleted along with the venue.
- The public ranking (`GET /api/ranking/`, #55) orders publishable venues by visits in the period and, on a tie, by clicks.
- In the admin (*Visitas y clics*) they can be viewed and deleted, but not created or edited.
