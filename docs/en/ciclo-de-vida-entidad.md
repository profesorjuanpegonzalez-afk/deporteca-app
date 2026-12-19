!!! info "Translation"
    This page is a translation of the [Spanish version](../ciclo-de-vida-entidad/), which is the source of truth. If they differ, the Spanish version is correct.

# Entity lifecycle

How a sports organisation goes from "I want to be listed" to "I show up in the search".

## Full flow

```mermaid
flowchart TD
    A[Request without an account<br/>API only] -->|POST /api/contactos/| B[Contacto<br/>status: pending]
    X[Sign-up wizard on the site:<br/>account, sports, location] -->|POST /api/altas/| C
    X -.->|"also creates the request<br/>(linked to the venue)"| B
    B -->|post_save signal| M[Email to administrators]
    B -->|Admin: action<br/>'Crear un lugar pendiente…'| C[Lugar<br/>status: pending<br/>no subscription]
    B -.->|estado_solicitud = converted| B
    C -->|Admin: 'Aprobar' button<br/>on the venue's page| D[Lugar<br/>status: approved]
    D -->|Admin: tick<br/>fee + CIF = verified<br/>not needed with<br/>MOSTRAR_NO_VERIFICADOS| E{Requires<br/>documentation?}
    E -->|No| F[✅ Publishable<br/>shows in search]
    E -->|Yes: duplicate name or CIF| G[⏸ Hidden until<br/>admin reviews it]
    C -->|Admin: reject| R[Venue rejected]
    D -->|Admin: deactivate| I[Venue inactive]
```

## Step by step

1. **Request.** On the site, «Registrar entidad» opens the 3-step sign-up wizard (`/cuenta/alta`, `pages/cuenta/AsistenteAlta.jsx`, #32): (1) the manager account, with the code by email, or the session already open; (2) the sports information (name, CIF or NIF (tax ID), type, contact, sports, social links, presentation); (3) the location: searching the address and picking a suggestion (`/api/address-suggestions/search/`, Nominatim) fills in the coordinates and, when it matches, the province. At the end it sends `POST /api/altas/` (see the box in step 3) and the manager lands in «Mi espacio» with the venue «En revisión» (under review). `POST /api/contactos/` with `tipo = alta` still exists in the API for requests without an account: it creates a `Contacto` with `estado_solicitud = pending` that the administrators convert in step 3. Messages from the contact page (`tipo = consulta`) don't follow this lifecycle.
2. **Notice.** A signal (`lugares/signals.py`) emails the addresses in `ENTITY_REQUEST_NOTIFICATION_EMAILS`, or `ADMINS` if that variable is empty. In development the email is printed to the console.
3. **Conversion.** In the Django admin → *Mensajes y solicitudes* (messages and requests), the action **«Crear un lugar pendiente con cada solicitud seleccionada»** (create a pending venue from each selected request) creates a `Lugar` from the request data (`estado_aprobacion = pending`, `suscripcion_activa = False`) and marks the request as `converted`.
    **Sign-up with an account (#33).** If the organisation signs up with a manager account (`/api/auth/`, code by email) and sends `POST /api/altas/`, the venue is created at this point already: `pending`, no subscription, with that account as `gestor` and linked to its request (a `Contacto` `alta`, which still sends the email notice). No conversion is needed; go straight to step 4. The manager already sees the venue in «Mi espacio» (`/api/mi-lugar/`).
4. **Activation.** The most direct way is the venue's page in the admin. At the top, a box says how the venue stands, what's missing and what the next step is (`lugares/situacion_admin.py`) and, if the venue isn't approved, it has two buttons: **«Aprobar y marcar la cuota como pagada»** (approve and mark the fee as paid: it also does step 5 and lets you set until when it's paid) and **«Aprobar»** (approve). Both first show a page saying what will happen, use the saved data and are recorded in the venue's history. To approve several at once, the action **«Aprobar el lugar de cada solicitud seleccionada»** (approve the venue of each selected request) sets the venue to `approved` and the request to `activated`. Approving or rejecting the venue from its own page also closes its sign-up request (`activated` or `rejected`), so it no longer appears in «Solicitudes pendientes» (pending requests). The admin start page shows the venues waiting for approval and the requests that don't have a venue yet.
5. **Fee and CIF (verification).** With the default settings, to make the venue visible an administrator must also tick «Cuota pagada» (fee paid, `suscripcion_activa`, once the payment arrives), optionally set the end date in `suscripcion_hasta` («Cuota pagada hasta», fee paid until) and check that it has a `cif`. «Aprobar» on its own does **not** activate the fee: if a venue is still missing something when it's approved, or when an approved venue is saved, the admin shows a warning listing what's missing («falta la cuota», «la cuota venció el…» (the fee expired on…), «falta el CIF / NIF», «documentación pendiente»). The venue list has the columns *Verificado*, *Sale en la web* (shown on the site) and *Qué falta para salir en la web* (what's missing to appear on the site). With `DEPORTECA_MOSTRAR_NO_VERIFICADOS=true` this step isn't needed to appear on the map (see [Active and verified](#active-and-verified)).
6. **Publication.** Once `puede_publicar_contenido` is `True`, the venue appears in `busqueda-avanzada` together with its sports offers and events. Offers and events can be prepared earlier, at any step: while the venue isn't publishable, the public API doesn't show them (neither inside the venue nor in `/api/eventos/`).
7. **Notice to the manager.** The first time the venue is visible and has a `gestor` with an email address, the app emails them a link to its page and to «Mi espacio» (`lugares/signals.py`). It's one per venue: the date is stored in `aviso_publicacion_enviado` («Aviso de publicación enviado», in the *Gestor* section of the admin) and it isn't repeated if the venue is hidden and shown again. If the email fails, the venue is still saved, the error is logged and it's retried the next time the venue is saved. This is only checked **when the venue is saved**: if it becomes visible because `DEPORTECA_MOSTRAR_NO_VERIFICADOS` changes, or `suscripcion_hasta` is changed without a normal save (for example, directly in the database), the notice doesn't go out until the next save.

## Automatic rules when saving a `Lugar`

- **Geocoding:** if it has a `direccion` but no coordinates, Nominatim is queried. If that fails, the venue is still saved without coordinates.
- **Duplicate check:** if another organisation has the same name or the same CIF, `requiere_documentacion = True` is set with the reason. This prevents someone impersonating another organisation. The venue stays hidden until an administrator resolves it: they check the documents and tick **«Documentación revisada»** (documentation reviewed, `documentacion_revisada`) on the venue's page in the admin. From then on the duplicate no longer blocks it. The tick belongs to each venue: if both matching venues are legitimate, tick it on both, because the one that was already published also gets blocked the next time it's saved. It's cleared automatically if the name or CIF changes (upper/lower case doesn't count), unless it's ticked in that same save. `requiere_documentacion` and `motivo_documentacion` are read-only in the admin and are recalculated on every save, including when activating or approving.

## Active and verified

These are two separate ideas (#36):

- **Active** (`Lugar.activo`): the administrators have approved it (`estado_aprobacion = approved`) and it has no documentation pending.
- **Verified** (`Lugar.verificado`): it has also paid the fee, i.e. `suscripcion_activa` is ticked and `suscripcion_hasta` is empty or today or later. After that date it stops being verified without anyone having to change anything. Verified venues come **first** in the list and in the search; the public API returns the `verificado` field so the site can show the green border and direct contact.

On the site, a verified venue has a **green border** and a «Verificado» label on its results card and its profile page, and its profile shows **direct contact**: phone, email and website (#38). For an unverified venue the public API returns those three fields empty (`null`), so they can't be seen on the site or through the API; the address and social links are still shown. Staff (in the API) and the manager (in «Mi espacio») still see and edit that data; the «Mi espacio» preview notes that it isn't published until the venue is verified.

An unverified venue's page is a **basic profile** (#40): name, logo, type, description, address, social links, map and offers, without the label or direct contact. At the bottom it has a «¿Gestionas este lugar?» (do you manage this venue?) box inviting its manager to write from the Contact page (subject already filled in, «Gestiono «name»») or to create an account. Administrators assign the venue to that account by setting its **gestor** (manager) in the admin; claiming the profile from the site will come with #57. With the default settings only verified venues are shown, so the basic profile and the invitation are only seen with `DEPORTECA_MOSTRAR_NO_VERIFICADOS=true`.

Which venues appear on the map and in the search is decided by the `DEPORTECA_MOSTRAR_NO_VERIFICADOS` environment variable:

| Value | Shown on the map | For users |
|---|---|---|
| `false` (default) | Only active **and** verified venues, with a CIF | A venue that doesn't pay doesn't appear |
| `true` | All active venues | Venues that don't pay appear with their basic profile, after the verified ones |

To change it in development, set the variable in `deporteca_project/.env` and restart the API. With `compose.demo.yaml`, set it in `.env.demo` and recreate the API: a restart isn't enough (see [Handover](traspaso.md#decisions-taken-by-default)).

## Publication rule

```python
activo = estado_aprobacion == 'approved' and not requiere_documentacion
verificado = suscripcion_activa and (suscripcion_hasta is None or suscripcion_hasta >= today)

if DEPORTECA_MOSTRAR_NO_VERIFICADOS:
    puede_publicar_contenido = activo
else:
    puede_publicar_contenido = activo and cif and verificado
```

The same rule exists as a database filter in `Lugar.objects.publicables()` (`LugarQuerySet` in `lugares/models.py`), which is what the list, the search and the events use.

| Missing… | API message for the organisation (`avisos_publicacion`) |
|---|---|
| Approval | "El equipo de Deporteca está revisando tu lugar. No tienes que hacer nada." (the team is reviewing it, nothing to do; other texts when rejected or inactive) |
| CIF (only with `false`) | "Falta el CIF o NIF. Lo añade el equipo de Deporteca: envíanoslo desde Contacto." (the team adds it: send it to us) |
| Fee (only with `false`) | "Falta la cuota. La marca el equipo de Deporteca cuando recibe el pago: te diremos cómo pagarla." (the team ticks it when the payment arrives) |
| Expired fee (only with `false`) | "Tu cuota venció el dd/mm/aaaa. Para renovarla, escríbenos desde Contacto." (to renew it, write to us) |
| Documentation | "Otro lugar tiene el mismo nombre o CIF que el tuyo y tenemos que comprobarlo. Escríbenos desde Contacto y te diremos qué documento enviar." (another venue has the same name or CIF: write to us) |

The manager can't change any of this from «Mi espacio»: the messages say who does it. The website doesn't show them as they are: the last two steps of the «Completa tu ficha» checklist say the same, with a link to the Contact page with the subject already filled in.

Each venue in «Mi espacio» has the **«Completa tu ficha»** (complete your profile) checklist (`src/cuenta/CompletarFicha.jsx`): description, logo, one contact detail (phone, email or website) and one active offer, which are up to the manager and link to the field; and the review and the fee, which the team handles. Steps are ticked from the saved data, and once everything is done the list shrinks to one line. It's only a guide: the first four steps aren't required and don't affect whether the venue appears on the site.

The `GET /api/lugares/{id}/estado-publicacion/` endpoint returns this status for a specific venue (also `activo`, `verificado` and `suscripcion_hasta`).
