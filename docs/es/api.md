# API

La API REST está hecha con Django REST Framework y vive bajo `/api/`. Las rutas se definen en `deporteca_project/lugares/urls.py` y las vistas en `lugares/views.py`.

En desarrollo, abre `http://127.0.0.1:8000/api/` en el navegador para usar la **API navegable** de DRF.

!!! note "Permisos"
    La API está **cerrada por defecto**: solo el personal (`is_staff`) con sesión de Django puede usarla, salvo las rutas marcadas como *Público*. La API pública **no crea, edita ni borra lugares**: eso se hace en el admin de Django (`/admin/`). Un gestor con cuenta puede dar de alta un lugar pendiente de revisión en [`/api/altas/`](#alta-de-un-lugar-con-cuenta-apialtas). El gestor de un lugar edita los campos seguros de su ficha en [`/api/mi-lugar/`](#mi-espacio-del-gestor-apimi-lugar).

## Lugares

| Método | Ruta | Permiso | Descripción |
|---|---|---|---|
| GET | `/api/lugares/` | Público | Listado con filtros (`LugarFilter`), los verificados primero. El público solo recibe lugares **publicables** y sin datos internos (CIF, estado de aprobación, cuota y su fecha, documentación), pero sí `verificado` (`true`/`false`). Si no está verificado, `telefono`, `email` y `web` llegan a `null` (contacto directo solo en verificados, #38); el personal lo ve todo |
| GET | `/api/lugares/{id}/` | Público | Detalle de un lugar (404 si no es publicable, salvo para el personal) |
| GET | `/api/lugares/busqueda-avanzada/` | Público | **Búsqueda principal** (ver abajo) |
| GET | `/api/lugares/tipos-lugar/` | Público | Valores posibles de `tipo` |
| GET | `/api/lugares/{id}/estado-publicacion/` | Admin | Si el lugar es publicable, activo y verificado, y qué le falta |
| GET | `/api/lugares/panel-estado/` | Admin | Estado de publicación de todos los lugares |
| GET | `/api/lugares/pendientes-aprobacion/` | Admin | Lugares en `pending` |
| POST | `/api/lugares/{id}/aprobar/` | Admin | → `approved` |
| POST | `/api/lugares/{id}/rechazar/` | Admin | → `rejected` |
| POST | `/api/lugares/{id}/inactivar/` | Admin | → `inactive` |
| GET | `/api/lugares/estadisticas-busqueda/` | Admin | Estadísticas de `SearchLog`, con filtros y agrupación (ver abajo) |
| POST | `/api/lugares/{id}/interaccion/` | Público | Cuenta una visita a la ficha o un clic en un contacto (ver abajo) |

### `busqueda-avanzada`

Solo devuelve lugares **publicables** (la regla depende de `DEPORTECA_MOSTRAR_NO_VERIFICADOS`, ver [Ciclo de vida de una entidad](ciclo-de-vida-entidad.md#activo-y-verificado)). Los **verificados van primero**; dentro de cada grupo, por relevancia (con `q`) y nombre. Respuesta paginada:

```json
{ "count": 3, "page": 1, "page_size": 20, "results": [ { "id": 1, "nombre": "…", "ofertas_deportivas": [ … ] } ] }
```

| Parámetro | Tipo | Efecto |
|---|---|---|
| `q` | texto | Busca en nombre, descripción, dirección y deporte de las ofertas activas (no las pausadas). Ordena por relevancia: primero los nombres que empiezan por el texto, luego los que lo contienen y después el resto. Con filtros de oferta, la oferta que coincide por su deporte también tiene que cumplirlos. No distingue mayúsculas ni tildes: «fútbol» y «futbol» dan los mismos resultados (#155); tampoco la ñ de la n |
| `provincia_id`, `comunidad_autonoma_id` | id | Ubicación |
| `tipo_lugar` | texto | `gimnasio`, `piscina`, `centro`, `club_asociacion`, `otro` |
| `deporte_id`, `sexo_id`, `categoria_edad_id`, `tipo_competicion_id`, `tipo_servicio_oferta_id` | id | Filtros de oferta deportiva. Combinados, los tiene que cumplir **una misma oferta** («fútbol» + «femenino» = una oferta de fútbol femenino, no un lugar con fútbol masculino y baloncesto femenino). Las ofertas pausadas no cuentan |
| `accesible` | `true` | Solo lugares accesibles |
| `servicio_id` | id | Solo lugares con ese servicio de la instalación (`/api/servicios/`: vestuarios, parking…) |
| `tipo_evento_id`, `con_eventos`, `sin_eventos` | id / `true` | Filtros de eventos. Los terminados no cuentan |
| `latitud`, `longitud` | número | Punto de partida: ordena por distancia (los verificados siguen primero; los lugares sin coordenadas, al final) y rellena `distance_from_query_point` (km) en cada lugar |
| `radio_km` | número | Con `latitud` y `longitud`: solo lugares dentro del radio. Sin punto de partida, o si es 0 o negativo, se ignora |
| `page`, `page_size` | número | Paginación (`page_size` máx. 100, por defecto 20) |
| `include_not_publishable` | `true` | Incluir no publicables (solo tiene efecto para admin) |

Cada búsqueda (solo la primera página: «Cargar más» no vuelve a contar) se guarda en [`SearchLog`](modelo-de-datos.md#analitica-searchlog) para las estadísticas, sin datos de quién busca.

### `estadisticas-busqueda`

Solo personal. Cuenta las búsquedas guardadas (#60). Admite los mismos filtros que la búsqueda, en cualquier combinación: `provincia_id`, `comunidad_autonoma_id`, `deporte_id`, `tipo_lugar`, `tipo_servicio_oferta_id`, `sexo_id` (género), `categoria_edad_id`, `tipo_competicion_id`, y además `desde` / `hasta` (fechas `AAAA-MM-DD`, incluidas). Un valor no válido responde 400.

- Siempre: `total_busquedas`, los 10 valores más buscados de cada filtro (`top_provincias`, `top_deportes`, `top_tipos_lugar`, `top_tipos_servicio`, `top_categorias_edad`, `top_generos`), `top_queries` (texto buscado) y `serie_diaria`.
- Con `agrupar_por` (lista separada por comas de `provincia`, `comunidad_autonoma`, `deporte`, `tipo_lugar`, `tipo_servicio`, `genero`, `categoria_edad`, `tipo_competicion`, `dia`): `agrupado`, una fila por combinación con el id (o la clave), el `…_nombre` y el `total`, de más a menos. `null` = búsquedas sin ese filtro.

```text
GET /api/lugares/estadisticas-busqueda/?deporte_id=3&desde=2026-12-01&agrupar_por=provincia,genero
```

### `interaccion`

Lo llama la web al abrir la ficha de un lugar y al pulsar sus contactos (#46). Suma 1 al contador del día en [`InteraccionLugar`](modelo-de-datos.md#analitica-interaccionlugar-visitas-y-clics); no guarda nada de quien lo hace.

```text
POST /api/lugares/12/interaccion/
{"tipo": "visita"}
```

- `tipo`: `visita`, `telefono`, `email`, `web`, `instagram`, `x` o `como_llegar`. Otro valor → 400.
- Responde **204** sin cuerpo. Un lugar no publicable o que no existe → 404.
- El personal y el gestor del propio lugar reciben 204 pero **no cuentan**, para no inflar el ranking con pruebas y revisiones.
- Límite por IP: 60 por minuto (`DJANGO_THROTTLE_INTERACCIONES`); por encima, 429.
- Sin sesión no hace falta el token CSRF; con sesión iniciada, sí (`X-CSRFToken`), como el resto de la API.

## Ranking (`/api/ranking/`)

`GET`, público y de solo lectura (#55). Lo usa la página `/ranking` de la web. Junta las búsquedas guardadas ([`SearchLog`](modelo-de-datos.md#analitica-searchlog), #60) y las visitas y clics ([`InteraccionLugar`](modelo-de-datos.md#analitica-interaccionlugar-visitas-y-clics), #46).

Filtros, todos opcionales y con los mismos nombres que la búsqueda: `provincia_id`, `deporte_id`, `tipo_lugar`, `tipo_servicio_oferta_id` y `sexo_id` (**género = público del lugar**: masculino, femenino, mixto; nunca un dato de quien busca). `dias` = últimos N días (1–3660, por defecto 30) o `todo`. Un valor no válido → 400.

```text
GET /api/ranking/?provincia_id=2&deporte_id=5&dias=90
```

Respuesta:

- `periodo`: `dias` (`null` con `todo`), `desde`, `hasta`.
- `total_busquedas`: búsquedas del periodo que usaron esos filtros.
- `deportes_mas_buscados` y `tipos_lugar_mas_buscados`: los 10 primeros, con id (o clave), `…_nombre` y `total`. Las búsquedas sin deporte (o sin tipo) cuentan en el total pero no aquí.
- `lugares_mas_vistos`: los 10 lugares **publicables** con más visitas a la ficha en el periodo (a igualdad, más clics), que cumplen los filtros: provincia y tipo del lugar; deporte, tipo de servicio y género en **una misma oferta** activa (como en la búsqueda, #43). Cada fila: `posicion`, `id`, `nombre`, `tipo`, `tipo_nombre`, `provincia_nombre`, `verificado`, `visitas` y `clics` (teléfono, correo, web, redes y «Cómo llegar» sumados).

No devuelve nada de quién busca o visita. Los lugares no publicables no salen, tampoco para el personal.

## Catálogos (solo lectura)

| Ruta | Contenido |
|---|---|
| `/api/deportes/` | Deportes con icono |
| `/api/sexos/` | Opciones de sexo |
| `/api/categorias-edad/` | Categorías de edad |
| `/api/tipos-competicion/` | Tipos de competición |
| `/api/tipos-servicio-oferta/` | Tipos de servicio |
| `/api/comunidades-autonomas/` | Comunidades autónomas |
| `/api/provincias/` | Provincias |
| `/api/tipos-evento/` | Tipos de evento |
| `/api/eventos/` | Eventos que no han terminado (el personal los ve todos) |
| `/api/servicios/` | Servicios. Lectura pública; escritura solo Admin |

## Artículos (solo lectura)

| Método | Ruta | Permiso | Qué hace |
|---|---|---|---|
| GET | `/api/articulos/` | Público | Artículos publicados, en páginas de 12 (`count`, `next`, `previous`, `results`). Sin `contenido` |
| GET | `/api/articulos/{slug}/` | Público | Un artículo publicado, con `contenido` |
| GET | `/api/articulos-filtros/` | Público | `categorias` y `etiquetas` (`slug` y `nombre`) con algún artículo publicado |

Filtros del listado, que se pueden combinar: `categoria` y `etiqueta` (su `slug`), `tipo` (`propio` o `externo`), `q` (texto en el título, el resumen, el contenido, la fuente o las etiquetas, sin distinguir tildes), `orden` (`recientes`, por defecto, o `antiguos`) y `pagina`. Una página que no existe responde 404; un `tipo` u `orden` desconocido, 400.

Cada artículo trae `id`, `slug`, `titulo`, `resumen`, `imagen` (URL o `null`), `fecha`, `tipo` (`propio` o `externo`) `url_externa` y `fuente` (vacías en los propios), `autor`, `categoria` (`slug` y `nombre`, o `null`) y `etiquetas`. Los borradores no salen nunca por la API, tampoco para el personal (responden 404); se revisan en el admin. Ver el modelo [`Articulo`](modelo-de-datos.md#articulo).

## Formularios públicos (solo `POST`)

| Ruta | Crea |
|---|---|
| `/api/contactos/` | Un `Contacto` y avisa por email. `tipo`: `alta` (solicitud de entidad, por defecto) o `consulta` (página de contacto). La web solo envía `consulta`: las altas van por [`/api/altas/`](#alta-de-un-lugar-con-cuenta-apialtas) |
| `/api/sugerencias/` | Una `Sugerencia` de lugar. La web todavía no tiene formulario |

## Cuentas de gestores (`/api/auth/`)

Registro, confirmación de correo, inicio de sesión y cambio de contraseña de los **gestores de lugares**, con [django-allauth](https://docs.allauth.org/en/latest/headless/) en modo API (#71). Los visitantes no tienen cuenta; el personal entra en `/admin/`, con [doble factor](produccion.md#doble-factor-2fa). Una cuenta del personal que entre por aquí sin el doble factor cuenta como anónima en toda la API (#68): para gestionar un lugar, usa otra cuenta.

Todas las rutas empiezan por `/api/auth/browser/v1`. Las principales:

| Método | Ruta | Para qué |
|---|---|---|
| GET | `/auth/session` | Estado de la sesión (200 con sesión, 401 sin ella). También deja la cookie `csrftoken` |
| POST | `/auth/signup` | Registro con `email` y `password`. Responde 401 con el paso `verify_email` pendiente y envía un código por correo |
| POST | `/auth/email/verify` | Confirmar el correo con el código (`key`). Inicia la sesión |
| POST | `/auth/login` | Entrar con `email` y `password` (solo con el correo confirmado) |
| DELETE | `/auth/session` | Salir |
| POST | `/auth/password/request` | Pedir un código para cambiar la contraseña (`email`) |
| POST | `/auth/password/reset` | Nueva contraseña con el código (`key`, `password`) |

- **Sesión con cookie** (`sessionid`, `HttpOnly`) y **CSRF**: cada `POST`/`DELETE` lleva la cabecera `X-CSRFToken` con el valor de la cookie `csrftoken`. Web y API van en el mismo dominio, así que no hace falta configurar nada entre sitios.
- **Códigos, no enlaces**: los correos de confirmación y de contraseña llevan un código de 8 caracteres (por ejemplo `HTSV-LMDM`) que se escribe en la web.
- **Límites**: tras 5 inicios de sesión fallidos con el mismo correo en 5 minutos (o 10 por minuto desde la misma IP), la respuesta es `too_many_login_attempts`. También hay límites para registros y para pedir códigos.
- **Aviso de cambio**: al cambiar la contraseña con el código, la cuenta recibe un correo que lo dice, con el enlace para cambiarla otra vez si no ha sido su dueño. Si ese correo falla, la contraseña cambia igual y el error queda en el registro (`lugares/cuentas.py`). Los cambios hechos desde el admin o con `changepassword` no avisan.
- **Sin pistas**: pedir un cambio de contraseña o registrarse con un correo que ya existe responde igual que con uno nuevo.
- Los correos salen por SMTP si está puesta `EMAIL_HOST` (si no, en la consola; ver [Correo](produccion.md#correo)) y enlazan a `DJANGO_FRONTEND_URL`.

## Alta de un lugar con cuenta (`/api/altas/`)

Con la cuenta ya confirmada (registro y código de [Cuentas de gestores](#cuentas-de-gestores-apiauth)), `POST /api/altas/` da de alta un lugar nuevo (#33). Hace falta sesión y CSRF; sin sesión, 403. Tiene el mismo límite que los formularios públicos (`DJANGO_THROTTLE_FORMULARIOS`).

| Campo | Obligatorio | Notas |
|---|---|---|
| `nombre_contacto` | Sí | Persona de contacto (va a la solicitud) |
| `entidad` | Sí | Nombre del lugar |
| `cif` | Sí | Se guarda en mayúsculas |
| `tipo` | No | `gimnasio`, `piscina`, `centro`, `club_asociacion`, `otro` (por defecto) |
| `descripcion`, `telefono`, `web`, `instagram_link`, `x_link`, `direccion` | No | |
| `provincia`, `comunidad_autonoma` | No | Ids. Con provincia, la comunidad sale de ella |
| `latitud`, `longitud` | No | Las dos o ninguna |
| `deportes` | No | Lista de ids (máx. 30): una oferta por deporte |

- Crea el `Lugar` en `pending`, sin suscripción, con `gestor` = la cuenta y `email` = su correo. No sale en el mapa ni en la búsqueda hasta que el personal lo active.
- Crea también la solicitud de siempre (`Contacto` con `tipo = alta`, enlazada al lugar), así que el aviso del admin y el correo al personal siguen igual.
- Responde 201 con el lugar como en `/api/mi-lugar/{id}/`. Los campos del personal (`estado_aprobacion`, `suscripcion_activa`, `gestor`…) se ignoran si llegan.

## «Mi espacio» del gestor (`/api/mi-lugar/`)

El gestor de un lugar (campo `gestor`: lo pone el alta con cuenta o el personal en el admin) mantiene su ficha y sus ofertas (#72). Hace falta sesión (ver [Cuentas de gestores](#cuentas-de-gestores-apiauth)) y CSRF en cada `PATCH`/`POST`/`DELETE`.

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/mi-lugar/` | Mis lugares (lista, sin paginar) |
| GET, PATCH | `/api/mi-lugar/{id}/` | Un lugar mío: ver y editar |
| GET, POST | `/api/mi-lugar/{id}/ofertas/` | Ofertas del lugar: listar y crear |
| GET, PATCH, DELETE | `/api/mi-lugar/{id}/ofertas/{oferta}/` | Una oferta: ver, editar y borrar |

- **Editables**: `descripcion`, `telefono`, `web`, `instagram_link`, `x_link`, `email`, `logo` (imagen de hasta 2 MB, con `multipart/form-data`; sustituye a `logo_url`), `servicios` (lista de ids) y `accesible`.
- **Solo lectura** (se ignoran si llegan en un `PATCH`): `nombre`, `cif`, `tipo`, ubicación, `estado_aprobacion`, `suscripcion_activa`, `suscripcion_hasta`, `verificado`, `requiere_documentacion`, `motivo_documentacion`, `puede_publicar_contenido`, `avisos_publicacion`. Los cambia el personal en el admin.
- **Calculados** (solo lectura): `tiene_logo` (`true` también si el logo es una dirección externa puesta por el personal, `logo_url`, que aquí no se envía) y `ofertas_activas` (cuántas ofertas no están en pausa). Los usa la lista «Completa tu ficha» de la web.
- **Ofertas**: `deporte` (obligatorio), `sexo_permitido`, `categoria_edad`, `tipo_competicion`, `tipo_servicio` (ids) y `activa`. El lugar lo pone el servidor. La respuesta añade los nombres (`deporte_nombre`, etc.). Una combinación repetida da 400.
- Los cambios se publican al momento, sin nueva revisión.
- **Permisos**: sin sesión, 403. Un lugar de otra cuenta responde **404** (tampoco se dice si existe). El personal solo ve aquí los lugares de los que es gestor.

En la web, estas rutas y las de [Cuentas de gestores](#cuentas-de-gestores-apiauth) se usan desde las pantallas de «Mi espacio» (#73), en `/cuenta/...`: ver [Arquitectura](arquitectura.md).

## Utilidades

| Ruta | Descripción |
|---|---|
| `GET /api/address-suggestions/search/?query=…` | Hasta 5 direcciones con coordenadas desde el proveedor configurado (Nominatim por defecto) |
