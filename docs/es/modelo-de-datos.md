# Modelo de datos

Todos los modelos están en `deporteca_project/lugares/models.py`. La base de datos es PostgreSQL.

## Diagrama

```mermaid
erDiagram
    ComunidadAutonoma ||--o{ Provincia : contiene
    ComunidadAutonoma ||--o{ Lugar : ""
    Provincia ||--o{ Lugar : ""
    Lugar ||--o{ OfertaDeportiva : ofrece
    Lugar ||--o{ Evento : organiza
    Lugar }o--o{ Servicio : tiene
    Deporte ||--o{ OfertaDeportiva : ""
    Sexo ||--o{ OfertaDeportiva : ""
    CategoriaEdad ||--o{ OfertaDeportiva : ""
    TipoCompeticion ||--o{ OfertaDeportiva : ""
    TipoServicioOferta ||--o{ OfertaDeportiva : ""
    TipoEvento ||--o{ Evento : ""
    Contacto }o--o| Lugar : "lugar_vinculado"
    Usuario |o--o{ Lugar : "gestor"
    Contacto }o--o| Provincia : ""
    Lugar ||--o{ InteraccionLugar : "visitas y clics"
```

## Entidad principal: `Lugar`

Un lugar es una entidad deportiva que aparece en el buscador.

| Campo | Para qué |
|---|---|
| `nombre`, `descripcion`, `tipo` | Datos básicos. `tipo`: `gimnasio`, `piscina`, `centro`, `club_asociacion`, `otro` |
| `cif` | Identificador fiscal. Obligatorio para publicar (con la configuración por defecto) |
| `estado_aprobacion` | `pending` / `approved` / `rejected` / `inactive` |
| `suscripcion_activa` | Cuota pagada. Con `suscripcion_hasta`, decide si el lugar está **verificado** |
| `suscripcion_hasta` | Último día cubierto por la cuota (opcional; vacío = sin fecha de fin). Pasada la fecha, el lugar deja de estar verificado |
| `requiere_documentacion`, `motivo_documentacion` | Se calculan solos al guardar (nombre o CIF duplicado); solo lectura en el admin |
| `documentacion_revisada` | La marca el personal cuando ha visto los documentos: el duplicado deja de bloquear el lugar. Vuelve a `False` si cambian el nombre o el CIF. Campo interno: no sale en la API |
| `aviso_publicacion_enviado` | Cuándo se avisó por correo al gestor de que el lugar ya sale en la web (vacío = todavía no). Lo pone la app; solo lectura en el admin y no sale en la API |
| `direccion`, `latitud`, `longitud` | Ubicación. Si hay dirección sin coordenadas, se geocodifica al guardar |
| `comunidad_autonoma`, `provincia` | Ubicación administrativa |
| `telefono`, `email`, `web`, `instagram_link`, `x_link` | Contacto |
| `logo` (archivo) / `logo_url` (enlace externo) | Logo |
| `servicios` | Servicios del lugar (M2M con `Servicio`) |
| `accesible` | Accesibilidad |
| `gestor` | Cuenta (usuario de Django) que edita la ficha y las ofertas desde «Mi espacio». Opcional; una cuenta puede gestionar varios lugares. Lo pone el alta con cuenta (`/api/altas/`) o el personal en el admin |

**Propiedades calculadas:**

- `activo`: aprobado y sin documentación pendiente.
- `verificado`: `suscripcion_activa` y `suscripcion_hasta` vacía o no vencida. Los verificados salen primero en el listado y la búsqueda.
- `puede_publicar_contenido`: la regla que decide si un lugar sale en la búsqueda pública. Por defecto, activo + CIF + verificado; con `DEPORTECA_MOSTRAR_NO_VERIFICADOS=true`, basta con activo (ver [Ciclo de vida de una entidad](ciclo-de-vida-entidad.md#activo-y-verificado)).
- `avisos_publicacion`: lista de mensajes que explican qué le falta a la entidad para poder publicar.

`Lugar.objects` tiene las mismas reglas como filtros: `activos()`, `verificados()`, `publicables()` y `con_verificado()` (anota `es_verificado` para ordenar).

Para el Django admin existen *modelos proxy* por tipo (`LugarGimnasio`, `LugarPiscina`, `LugarClubAsociacion`, `LugarCentroDeportivo`, `LugarOtro`). Son la misma tabla filtrada por `tipo`.

El menú del admin no sigue el orden de los modelos: va por tareas («Día a día», «Contenido de la web», «Cuentas y acceso», «Catálogos» y «Registros»). Los grupos están en `GRUPOS_DEL_MENU` (`lugares/admin.py`); un modelo nuevo hay que añadirlo ahí, y si no, sale al final. Los nombres y las ayudas que ve el personal son los `verbose_name` y `help_text` de los modelos: cambiarlos crea una migración que no toca los datos.

La portada del admin empieza por **«Qué hay que hacer hoy»** (`lugares/tareas_admin.py`): solicitudes sin lugar creado, lugares por aprobar, aprobados que no salen en la web (con el motivo), cuotas vencidas o que terminan en 30 días, documentación por revisar y mensajes de contacto de los últimos 7 días (no se guarda cuáles están leídos, así que se cuentan todos). Cada tarjeta abre la lista ya filtrada y solo la ve quien tiene permiso para esa sección. En los lugares, las tarjetas y el filtro «situación» de la lista usan los mismos filtros de `Lugar.objects`: `aprobados_ocultos()`, `cuota_por_renovar()` y `documentacion_por_revisar()`. Los dos últimos no cuentan los lugares rechazados ni los inactivos.

## `OfertaDeportiva`

Qué ofrece un lugar: **una combinación de deporte × sexo × categoría de edad × tipo de competición × tipo de servicio**. Por ejemplo: *Baloncesto · Femenino · Infantil · Federada · Escuela*. La combinación es única por lugar.

- Se pueden preparar ofertas aunque el lugar aún no sea publicable; la API pública solo las muestra cuando lo es.
- El gestor del lugar crea, edita y borra sus ofertas desde `/api/mi-lugar/{id}/ofertas/`.
- El alta con cuenta crea una oferta por cada deporte elegido; el gestor completa después edad, sexo, competición y servicio.
- `activa`: solo las ofertas activas se devuelven en la API.

## `Evento`

Eventos de un lugar (torneos, jornadas, etc.): `titulo`, `tipo_evento`, `descripcion` (máx. 140 caracteres), `fecha_inicio`, `fecha_fin`, `precio`, `es_gratuito`, `link_noticia`.

El público solo ve los que no han terminado (`Evento.objects.vigentes()`). Sin `fecha_fin`, un evento dura hasta que acaba el día de `fecha_inicio`; sin ninguna fecha, sale siempre. No se borra nada: en el admin siguen todos.

## Solicitudes y sugerencias

| Modelo | Qué es | Cómo se crea |
|---|---|---|
| `Contacto` | Solicitud de alta de una entidad (`tipo = alta`) o mensaje de la página de contacto (`tipo = consulta`). Las «Solicitudes pendientes» del admin solo muestran altas. Contiene los datos de la entidad, `estado_solicitud` (`pending` / `converted` / `activated` / `rejected`) y `lugar_vinculado` | Página de contacto (`consulta`) → `POST /api/contactos/`. Alta con cuenta (`alta`) → `POST /api/altas/`, que la crea junto con el lugar |
| `ContactoPendiente` | Proxy de `Contacto` para ver solo las pendientes en el admin | — |
| `Sugerencia` | Un usuario sugiere un lugar que no está: `name`, `address`, `description` | `POST /api/sugerencias/` (la web todavía no tiene formulario) |

## `Articulo`

Noticias de deporte, salud y entrenamiento (#26). Un solo modelo para los dos tipos:

- **Propio**: tiene `contenido` y se lee dentro de la web.
- **Externo**: tiene `url_externa` y se abre en otra pestaña.

Hay que rellenar **exactamente uno** de los dos: el modelo lo valida al guardar y la base de datos lo impide también (restricción `articulo_propio_o_externo`).

| Campo | Para qué |
|---|---|
| `titulo`, `resumen`, `imagen`, `fecha` | Lo que se ve en el listado. `resumen`: máx. 300 caracteres; `imagen` opcional; `fecha` por defecto hoy |
| `slug` | Parte final de la dirección (`/api/articulos/{slug}/`). Si se deja vacío se genera del título y no se repite (`-2`, `-3`…) |
| `contenido` / `url_externa` | Artículo propio o enlace externo (uno de los dos) |
| `fuente` | Medio de un artículo externo. Vacía = el dominio del enlace |
| `autor` | Texto libre, opcional. En el admin sale el nombre y los apellidos de quien lo crea |
| `categoria` | Una (`CategoriaArticulo`). Obligatoria en el admin; vacía solo en artículos anteriores. Una categoría con artículos no se puede borrar |
| `etiquetas` | Varias o ninguna (`EtiquetaArticulo`). Propios y externos comparten categorías y etiquetas |
| `estado` | `borrador` (por defecto) o `publicado`. El público solo ve los publicados (`Articulo.objects.publicados()`) |
| `creado`, `actualizado` | Fechas automáticas |

El listado va del más reciente al más antiguo (`fecha`, luego `creado`).

**En el admin** (*Contenido de la web → Artículos*, #28) se crean, editan y borran. El formulario separa «Artículo propio» y «Enlace externo» y avisa si se rellenan los dos o ninguno. Un artículo nuevo empieza como borrador: para que se vea en la web, cambia el estado a «Publicado» o usa la acción «Publicar los artículos seleccionados» en el listado («Pasar a borrador» lo retira). El listado se filtra por estado, tipo, categoría y fecha, y se busca por título, resumen, contenido o fuente. Las categorías y las etiquetas tienen su propia sección; su `slug` sale del nombre al crearlas y no cambia.

**En la web** (#29), los publicados salen en «Artículos» del menú (`/articulos`), cada uno en una tarjeta con imagen, categoría, fecha, autor, título, resumen, etiquetas y, si es externo, la fuente. Se filtran y se buscan, en páginas de 12, y los filtros van en la dirección (`/articulos?categoria=noticias`). Un artículo propio se lee en su propia página, `/articulos/{slug}` (#30): imagen, fecha, título, resumen y contenido, con un botón «Compartir». El contenido es texto sin formato: una línea en blanco empieza un párrafo nuevo. El botón «Ver en el sitio» del admin abre esa página (o la otra web, si el artículo es externo); un borrador ahí sale como «Artículo no encontrado» hasta que se publica.

## Catálogos

Tablas pequeñas con los valores de los filtros. Se gestionan en el Django admin y se cargan con `python manage.py seed_catalogos`:

`CategoriaArticulo` · `Deporte` (con icono: `icon_image` o `icon_url`) · `Sexo` · `CategoriaEdad` · `TipoCompeticion` · `TipoServicioOferta` · `TipoEvento` · `Servicio` · `ComunidadAutonoma` · `Provincia`

## Analítica: `SearchLog`

Cada búsqueda en `busqueda-avanzada` (#60) guarda una fila con los filtros elegidos (`provincia`, `comunidad_autonoma`, `deporte`, `tipo_lugar`, `tipo_servicio_oferta`, `sexo` = género, `categoria_edad`, `tipo_competicion`), el texto buscado (`query`), el número de resultados y la fecha (`created_at`). Solo cuenta la primera página: «Cargar más» no añade filas.

- **Sin datos personales**: no se guarda quién busca (ni usuario, ni IP, ni navegador).
- Un id que no existe en el catálogo o un `tipo_lugar` desconocido se guardan vacíos.
- Consultas agregadas en el modelo: `SearchLog.objects.filtrar(provincia=…, genero=…, desde=…, hasta=…)` y `.agrupar('provincia', 'deporte', …)` (también `'dia'`), por cualquier combinación de filtros. Lo usa `GET /api/lugares/estadisticas-busqueda/` (solo personal, ver [API](api.md#estadisticas-busqueda)) y el ranking público `GET /api/ranking/` (#55, ver [API](api.md#ranking-apiranking)).
- En el admin (*Búsquedas en la web*) se consultan y se pueden borrar, pero no crear ni editar.

## Analítica: `InteraccionLugar` (visitas y clics)

Cuántas veces se abre la ficha de cada lugar y se pulsa en sus contactos (#46), para el ranking (#55). Es un **contador por día**: una fila por `lugar`, `tipo` y `dia`, con el `total` acumulado (restricción única `interaccion_una_fila_por_dia`).

- `tipo`: `visita` (se abre `/lugar/:id`), `telefono`, `email`, `web`, `instagram`, `x`, `como_llegar` (en la ficha o en el popup del mapa de resultados). Todos menos `visita` cuentan como clic.
- **Sin datos personales**: no se guarda quién, ni IP, ni navegador, ni la hora; solo lugar, tipo, día y número.
- No cuentan el personal ni el gestor del propio lugar, ni la vista previa de «Mi espacio».
- `InteraccionLugar.registrar(lugar, tipo)` suma 1 al día de hoy (seguro con peticiones a la vez). Consultas: `InteraccionLugar.objects.entre(desde=…, hasta=…).por_lugar()` → filas `{lugar, visitas, clics}`, de más a menos visitas.
- La web lo llama con `POST /api/lugares/{id}/interaccion/` (ver [API](api.md#interaccion)). Se borra con el lugar.
- El ranking público (`GET /api/ranking/`, #55) ordena los lugares publicables por visitas en el periodo y, a igualdad, por clics.
- En el admin (*Visitas y clics*) se consultan y se pueden borrar, pero no crear ni editar.
