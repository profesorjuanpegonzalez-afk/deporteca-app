# Ciclo de vida de una entidad

Cómo pasa una entidad deportiva de "quiero aparecer" a "salgo en el buscador".

## Flujo completo

```mermaid
flowchart TD
    A[Solicitud sin cuenta<br/>solo por la API] -->|POST /api/contactos/| B[Contacto<br/>estado: pending]
    X[Asistente de alta en la web:<br/>cuenta, deportes, ubicación] -->|POST /api/altas/| C
    X -.->|"crea también la solicitud<br/>(enlazada al lugar)"| B
    B -->|señal post_save| M[Email a administración]
    B -->|Admin: acción<br/>'crear lugar pendiente'| C[Lugar<br/>estado: pending<br/>sin suscripción]
    B -.->|estado_solicitud = converted| B
    C -->|Admin: acción<br/>'activar lugar vinculado'| D[Lugar<br/>estado: approved]
    D -->|Admin: marcar<br/>suscripción activa + CIF| E{¿Requiere<br/>documentación?}
    E -->|No| F[✅ Publicable<br/>sale en la búsqueda]
    E -->|Sí: nombre o CIF duplicado| G[⏸ Oculto hasta<br/>que admin lo revise]
    C -->|Admin: rechazar| R[Lugar rechazado]
    D -->|Admin: inactivar| I[Lugar inactivo]
```

## Paso a paso

1. **Solicitud.** En la web, «Registrar entidad» abre el asistente de alta en 3 pasos (`/cuenta/alta`, `pages/cuenta/AsistenteAlta.jsx`, #32): (1) la cuenta del gestor, con el código por correo, o la sesión ya abierta; (2) la información deportiva (nombre, CIF, tipo, contacto, deportes, redes, presentación); (3) la ubicación: al buscar la dirección y elegir una sugerencia (`/api/address-suggestions/search/`, Nominatim) se rellenan las coordenadas y, si coincide, la provincia. Al terminar envía `POST /api/altas/` (ver el recuadro del paso 3) y el gestor llega a «Mi espacio» con el lugar «En revisión». `POST /api/contactos/` con `tipo = alta` sigue existiendo en la API para solicitudes sin cuenta: crea un `Contacto` con `estado_solicitud = pending` que la administración convierte en el paso 3. Los mensajes de la página de contacto (`tipo = consulta`) no siguen este ciclo.
2. **Aviso.** Una señal (`lugares/signals.py`) envía un email a las direcciones de `ENTITY_REQUEST_NOTIFICATION_EMAILS`, o a `ADMINS` si esa variable está vacía. En desarrollo el email se imprime en la consola.
3. **Conversión.** En el Django admin → *Contactos*, la acción **"crear lugar pendiente"** crea un `Lugar` con los datos de la solicitud (`estado_aprobacion = pending`, `suscripcion_activa = False`) y marca la solicitud como `converted`.
    **Alta con cuenta (#33).** Si la entidad se registra con cuenta de gestor (`/api/auth/`, código por correo) y envía `POST /api/altas/`, el lugar se crea ya en este paso: `pending`, sin suscripción, con esa cuenta como `gestor` y enlazado a su solicitud (`Contacto` `alta`, que sigue avisando por correo). No hace falta la conversión; se pasa directamente al paso 4. El gestor ya ve su lugar en «Mi espacio» (`/api/mi-lugar/`).
4. **Activación.** La acción **"activar lugar vinculado"** pone el lugar en `approved` y la solicitud en `activated`. Aprobar o rechazar el lugar desde su propia ficha también cierra su solicitud de alta (`activated` o `rejected`), para que no siga contando en el aviso de «Solicitudes pendientes».
5. **Suscripción y CIF.** Para que el lugar sea visible, la administración tiene que marcar también `suscripcion_activa` (cuando llega el pago) y comprobar que tiene `cif`. El paso 4 **no** activa la suscripción: si al activar o al guardar un lugar aprobado aún le falta algo, el admin muestra un aviso con lo que falta («falta la cuota», «falta el CIF», «documentación pendiente»). La lista de lugares tiene las columnas *Visible* y *Qué falta para salir en el mapa*.
6. **Publicación.** Cuando `puede_publicar_contenido` es `True`, el lugar sale en `busqueda-avanzada` junto con sus ofertas deportivas y eventos. Las ofertas y los eventos se pueden preparar antes, en cualquier paso: mientras el lugar no es publicable, la API pública no los muestra (ni dentro del lugar ni en `/api/eventos/`).

## Reglas automáticas al guardar un `Lugar`

- **Geocodificación:** si tiene `direccion` pero no coordenadas, se consultan a Nominatim. Si falla, se guarda igualmente sin coordenadas.
- **Control de duplicados:** si otra entidad tiene el mismo nombre o el mismo CIF, se marca `requiere_documentacion = True` con el motivo. Así se evita que alguien suplante a otra entidad. El lugar queda oculto hasta que la administración lo resuelva.

## Regla de publicación

```python
puede_publicar_contenido = (
    estado_aprobacion == 'approved'
    and cif
    and not requiere_documentacion
    and suscripcion_activa
)
```

| Falta… | Mensaje que ve la entidad (`avisos_publicacion`) |
|---|---|
| Aprobación | "Tu entidad esta pendiente de revision por administracion." |
| CIF | "Debes completar el CIF para poder publicar ofertas y eventos." |
| Suscripción | "Debes activar la cuota para publicar ofertas y eventos." |
| Documentación | El motivo calculado (nombre/CIF duplicado) |

El endpoint `GET /api/lugares/{id}/estado-publicacion/` devuelve este estado para un lugar concreto.
