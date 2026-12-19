# Ciclo de vida de una entidad

Cómo pasa una entidad deportiva de "quiero aparecer" a "salgo en el buscador".

## Flujo completo

```mermaid
flowchart TD
    A[Solicitud sin cuenta<br/>solo por la API] -->|POST /api/contactos/| B[Contacto<br/>estado: pending]
    X[Asistente de alta en la web:<br/>cuenta, deportes, ubicación] -->|POST /api/altas/| C
    X -.->|"crea también la solicitud<br/>(enlazada al lugar)"| B
    B -->|señal post_save| M[Email a administración]
    B -->|Admin: acción<br/>'Crear un lugar pendiente…'| C[Lugar<br/>estado: pending<br/>sin suscripción]
    B -.->|estado_solicitud = converted| B
    C -->|Admin: botón 'Aprobar'<br/>en la ficha del lugar| D[Lugar<br/>estado: approved]
    D -->|Admin: marcar<br/>cuota + CIF = verificado<br/>no hace falta si<br/>MOSTRAR_NO_VERIFICADOS| E{¿Requiere<br/>documentación?}
    E -->|No| F[✅ Publicable<br/>sale en la búsqueda]
    E -->|Sí: nombre o CIF duplicado| G[⏸ Oculto hasta<br/>que admin lo revise]
    C -->|Admin: rechazar| R[Lugar rechazado]
    D -->|Admin: inactivar| I[Lugar inactivo]
```

## Paso a paso

1. **Solicitud.** En la web, «Registrar entidad» abre el asistente de alta en 3 pasos (`/cuenta/alta`, `pages/cuenta/AsistenteAlta.jsx`, #32): (1) la cuenta del gestor, con el código por correo, o la sesión ya abierta; (2) la información deportiva (nombre, CIF o NIF, tipo, contacto, deportes, redes, presentación); (3) la ubicación: al buscar la dirección y elegir una sugerencia (`/api/address-suggestions/search/`, Nominatim) se rellenan las coordenadas y, si coincide, la provincia. Al terminar envía `POST /api/altas/` (ver el recuadro del paso 3) y el gestor llega a «Mi espacio» con el lugar «En revisión». `POST /api/contactos/` con `tipo = alta` sigue existiendo en la API para solicitudes sin cuenta: crea un `Contacto` con `estado_solicitud = pending` que la administración convierte en el paso 3. Los mensajes de la página de contacto (`tipo = consulta`) no siguen este ciclo.
2. **Aviso.** Una señal (`lugares/signals.py`) envía un email a las direcciones de `ENTITY_REQUEST_NOTIFICATION_EMAILS`, o a `ADMINS` si esa variable está vacía. En desarrollo el email se imprime en la consola.
3. **Conversión.** En el Django admin → *Mensajes y solicitudes*, la acción **«Crear un lugar pendiente con cada solicitud seleccionada»** crea un `Lugar` con los datos de la solicitud (`estado_aprobacion = pending`, `suscripcion_activa = False`) y marca la solicitud como `converted`.
    **Alta con cuenta (#33).** Si la entidad se registra con cuenta de gestor (`/api/auth/`, código por correo) y envía `POST /api/altas/`, el lugar se crea ya en este paso: `pending`, sin suscripción, con esa cuenta como `gestor` y enlazado a su solicitud (`Contacto` `alta`, que sigue avisando por correo). No hace falta la conversión; se pasa directamente al paso 4. El gestor ya ve su lugar en «Mi espacio» (`/api/mi-lugar/`).
4. **Activación.** Lo más directo es la ficha del lugar en el admin. Arriba, un recuadro dice cómo está el lugar, qué le falta y cuál es el siguiente paso (`lugares/situacion_admin.py`) y, si no está aprobado, tiene dos botones: **«Aprobar y marcar la cuota como pagada»** (hace también el paso 5 y deja poner hasta cuándo está pagada) y **«Aprobar»**. Los dos enseñan antes una página con lo que va a pasar, usan los datos guardados y quedan en el historial del lugar. Para aprobar varios a la vez está la acción **«Aprobar el lugar de cada solicitud seleccionada»**, que pone el lugar en `approved` y la solicitud en `activated`. Aprobar o rechazar el lugar desde su propia ficha también cierra su solicitud de alta (`activated` o `rejected`), para que no siga en «Solicitudes pendientes». La portada del admin avisa de los lugares por aprobar y de las solicitudes que todavía no tienen lugar.
5. **Cuota y CIF (verificación).** Con la configuración por defecto, para que el lugar sea visible la administración tiene que marcar también «Cuota pagada» (`suscripcion_activa`, cuando llega el pago), poner si quiere la fecha de fin en `suscripcion_hasta` («Cuota pagada hasta») y comprobar que tiene `cif`. «Aprobar», sin más, **no** activa la cuota: si al aprobar o al guardar un lugar aprobado aún le falta algo, el admin muestra un aviso con lo que falta («falta la cuota», «la cuota venció el…», «falta el CIF / NIF», «documentación pendiente»). La lista de lugares tiene las columnas *Verificado*, *Sale en la web* y *Qué falta para salir en la web*. Con `DEPORTECA_MOSTRAR_NO_VERIFICADOS=true` este paso no hace falta para salir en el mapa (ver [Activo y verificado](#activo-y-verificado)).
6. **Publicación.** Cuando `puede_publicar_contenido` es `True`, el lugar sale en `busqueda-avanzada` junto con sus ofertas deportivas y eventos. Las ofertas y los eventos se pueden preparar antes, en cualquier paso: mientras el lugar no es publicable, la API pública no los muestra (ni dentro del lugar ni en `/api/eventos/`).
7. **Aviso al gestor.** La primera vez que el lugar es visible y tiene un `gestor` con correo, la app le envía un email con el enlace a la ficha y a «Mi espacio» (`lugares/signals.py`). Es uno por lugar: la fecha queda en `aviso_publicacion_enviado` («Aviso de publicación enviado», en el apartado *Gestor* del admin) y no se repite aunque el lugar se oculte y vuelva a salir. Si el correo falla, el lugar se guarda igual, el error queda en el registro y se reintenta la próxima vez que se guarde. Solo se comprueba **al guardar el lugar**: si se hace visible porque cambia `DEPORTECA_MOSTRAR_NO_VERIFICADOS`, o cambia `suscripcion_hasta` sin pasar por el guardado normal (por ejemplo, directamente en la base de datos), el aviso no sale hasta el siguiente guardado.

## Reglas automáticas al guardar un `Lugar`

- **Geocodificación:** si tiene `direccion` pero no coordenadas, se consultan a Nominatim. Si falla, se guarda igualmente sin coordenadas.
- **Control de duplicados:** si otra entidad tiene el mismo nombre o el mismo CIF, se marca `requiere_documentacion = True` con el motivo. Así se evita que alguien suplante a otra entidad. El lugar queda oculto hasta que la administración lo resuelva: comprueba los documentos y marca **«Documentación revisada»** (`documentacion_revisada`) en la ficha del lugar, en el admin. Desde entonces el duplicado ya no lo bloquea. La marca es de cada lugar: si los dos que coinciden son correctos, hay que marcarla en ambos, porque el que ya estaba publicado también se bloquea la próxima vez que se guarde. Se desmarca sola si cambian el nombre o el CIF (no cuentan las mayúsculas), salvo que se marque en ese mismo guardado. `requiere_documentacion` y `motivo_documentacion` son de solo lectura en el admin y se recalculan en cada guardado, también al activar o aprobar.

## Activo y verificado

Son dos ideas distintas (#36):

- **Activo** (`Lugar.activo`): la administración lo ha aprobado (`estado_aprobacion = approved`) y no tiene documentación pendiente.
- **Verificado** (`Lugar.verificado`): además tiene la cuota pagada, es decir `suscripcion_activa` marcada y `suscripcion_hasta` vacía o igual o posterior a hoy. Pasada esa fecha deja de estar verificado sin que nadie tenga que tocar nada. Los verificados salen **primero** en el listado y en la búsqueda; la API pública devuelve el campo `verificado` para que la web muestre el borde verde y el contacto directo.

En la web, un lugar verificado lleva **borde verde** y la etiqueta «Verificado» en la tarjeta de resultados y en su ficha, y su ficha muestra el **contacto directo**: teléfono, correo y web (#38). En uno no verificado la API pública devuelve esos tres campos vacíos (`null`), así que no se ven ni en la web ni consultando la API; la dirección y las redes sociales sí se muestran. El personal (en la API) y el gestor (en «Mi espacio») siguen viendo y editando esos datos; la vista previa de «Mi espacio» avisa de que no se publican hasta que el lugar esté verificado.

La ficha de un lugar no verificado es un **perfil básico** (#40): nombre, logo, tipo, descripción, dirección, redes, mapa y oferta, sin la etiqueta ni el contacto directo. Al final lleva el recuadro «¿Gestionas este lugar?», que invita a quien lo gestione a escribir desde Contacto (con el asunto ya puesto, «Gestiono «nombre»») o a crearse una cuenta. La administración asigna el lugar a esa cuenta poniendo el **gestor** en el admin; reclamar el perfil desde la web llegará con #57. Con la configuración por defecto solo salen lugares verificados, así que el perfil básico y la invitación solo se ven con `DEPORTECA_MOSTRAR_NO_VERIFICADOS=true`.

Qué lugares salen en el mapa y la búsqueda lo decide la variable de entorno `DEPORTECA_MOSTRAR_NO_VERIFICADOS`:

| Valor | Salen en el mapa | Para el usuario |
|---|---|---|
| `false` (por defecto) | Solo los activos **y** verificados, con CIF | Un lugar que no paga no aparece |
| `true` | Todos los activos | Los que no pagan aparecen con su ficha básica, detrás de los verificados |

Para cambiarlo en desarrollo, pon la variable en `deporteca_project/.env` y reinicia la API. Con `compose.demo.yaml`, ponla en `.env.demo` y vuelve a crear la API: reiniciarla no basta (ver [Traspaso](traspaso.md#decisiones-tomadas-por-defecto)).

## Regla de publicación

```python
activo = estado_aprobacion == 'approved' and not requiere_documentacion
verificado = suscripcion_activa and (suscripcion_hasta is None or suscripcion_hasta >= hoy)

if DEPORTECA_MOSTRAR_NO_VERIFICADOS:
    puede_publicar_contenido = activo
else:
    puede_publicar_contenido = activo and cif and verificado
```

La misma regla existe como filtro de base de datos en `Lugar.objects.publicables()` (`LugarQuerySet` en `lugares/models.py`), que es lo que usan el listado, la búsqueda y los eventos.

| Falta… | Mensaje de la API para la entidad (`avisos_publicacion`) |
|---|---|
| Aprobación | "El equipo de Deporteca está revisando tu lugar. No tienes que hacer nada." (otros textos si está rechazado o inactivo) |
| CIF (solo con `false`) | "Falta el CIF o NIF. Lo añade el equipo de Deporteca: envíanoslo desde Contacto." |
| Cuota (solo con `false`) | "Falta la cuota. La marca el equipo de Deporteca cuando recibe el pago: te diremos cómo pagarla." |
| Cuota vencida (solo con `false`) | "Tu cuota venció el dd/mm/aaaa. Para renovarla, escríbenos desde Contacto." |
| Documentación | "Otro lugar tiene el mismo nombre o CIF que el tuyo y tenemos que comprobarlo. Escríbenos desde Contacto y te diremos qué documento enviar." |

El gestor no puede cambiar nada de esto desde «Mi espacio»: los mensajes dicen quién lo hace. La web no los enseña tal cual: cuenta lo mismo en los dos últimos pasos de la lista «Completa tu ficha», con un enlace a Contacto con el asunto ya puesto.

Cada lugar lleva en «Mi espacio» la lista **«Completa tu ficha»** (`src/cuenta/CompletarFicha.jsx`): descripción, logo, un dato de contacto (teléfono, correo o web) y una oferta activa, que son cosa del gestor y enlazan al campo; y la revisión y la cuota, que hace el equipo. Los pasos se marcan con lo que hay guardado, y con todo hecho la lista queda en una línea. Es una ayuda: los cuatro primeros pasos no son obligatorios ni cambian si el lugar sale en la web.

El endpoint `GET /api/lugares/{id}/estado-publicacion/` devuelve este estado para un lugar concreto (también `activo`, `verificado` y `suscripcion_hasta`).
