# Traspaso: decisiones y tareas pendientes

Qué queda por decidir y por hacer para abrir el piloto, y dónde se cambia cada cosa. La parte técnica de las fases 2, 3 y 4 está hecha; lo que falta necesita cuentas, contenido o una decisión del propietario.

Cuando se cierre una tarea o se tome una decisión, actualiza esta página en el mismo cambio.

## Decisiones tomadas por defecto

Para poder avanzar se eligió un comportamiento en cada caso. Todos se pueden cambiar.

| Decisión | Cómo funciona ahora | Cómo se cambia | Qué cambia para la gente |
|---|---|---|---|
| **¿Sale en el mapa un lugar que no paga?** | No: solo salen los aprobados con CIF y la cuota al día | Variable `DEPORTECA_MOSTRAR_NO_VERIFICADOS=true` y volver a crear la API | Salen todos los aprobados. Los que no pagan, detrás y con una ficha básica sin teléfono, correo ni web. Ver [Activo y verificado](ciclo-de-vida-entidad.md#activo-y-verificado) |
| **Fin de la cuota** | Se marca a mano en el admin. La fecha «Cuota pagada hasta» es opcional; vacía = no vence | En el admin, en la ficha del lugar | Pasada la fecha, el lugar deja de estar verificado y, con el ajuste anterior, deja de salir |
| **Cambios de los gestores** | Se publican al momento. Nombre, CIF, tipo y ubicación solo los cambia el personal | Issue nuevo (revisión previa) | Con revisión, los cambios tardarían en verse |
| **Nombre o CIF repetido** | El lugar queda oculto hasta que el personal ve los documentos y marca «Documentación revisada» | En el admin, en la ficha de cada lugar. Ver [las reglas](ciclo-de-vida-entidad.md#reglas-automaticas-al-guardar-un-lugar) | Al marcarla, el duplicado deja de ocultar el lugar |
| **Aviso al gestor** | Un solo correo, la primera vez que su lugar sale en la web | Issue nuevo | Se podría avisar también de otros cambios, como el fin de la cuota |
| **«Género» en el ranking** | Es el público de las ofertas del lugar (masculino, femenino, mixto), nunca un dato de quien busca | Issue nuevo | — |
| **Filtro «Femenino» o «Masculino»** | Coincidencia exacta: no incluye las ofertas «Mixto» | Issue nuevo | Si se incluyen, saldrían más resultados |
| **Orden del ranking** | Más visitas a la ficha y, a igualdad, más clics. Últimos 30 días, sin mínimo de visitas | Issue nuevo (`RankingView` en `lugares/views.py`) | Al principio, un lugar con una sola visita puede aparecer |
| **Orden de la búsqueda por cercanía** | Primero los verificados y, dentro de cada grupo, los más cercanos | Issue nuevo | Solo se nota si salen lugares que no pagan |
| **Proveedor de direcciones** | Nominatim público: gratis, sin clave y con límites de uso | Variables `DEPORTECA_GEOCODER_*`. Ver [las opciones](produccion.md#busqueda-de-direcciones-geocodificacion) | Nada visible: más margen de uso |
| **Horarios** | No hay un campo propio: van en la descripción del lugar | Issue nuevo | Con un campo, se podrían mostrar aparte o filtrar |
| **Duración de los códigos por correo** | 15 minutos para confirmar el correo y 3 para cambiar la contraseña | Issue nuevo (`ACCOUNT_*_BY_CODE_TIMEOUT` en `settings.py`, y los textos que dicen los minutos) | Con más tiempo, menos gente tendría que pedir otro código |
| **Doble factor en el admin** | Obligatorio para todo el personal | No tiene interruptor, a propósito | — |

!!! note "Variables en producción"
    `DEPORTECA_MOSTRAR_NO_VERIFICADOS`, `DEPORTECA_GEOCODER_*` y las variables de correo se ponen en `.env.demo`: están comentadas en `.env.demo.example`. Después, vuelve a crear la API con el mismo comando de [actualizar la versión publicada](#manejar-la-aplicacion).

## Tareas pendientes, en orden

### 1. Cuentas y seguridad

1. **Cambiar las contraseñas que estuvieron publicadas** ([#2](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/2)). Las de los usuarios de Django (`python manage.py changepassword <usuario>`) y las de cualquier otro sitio donde se usaran las mismas.
2. **Volver a clonar el repositorio** ([#3](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/3)). Pasos en [Pasar desde la versión anterior](puesta-en-marcha.md#pasar-desde-la-version-anterior). No subas nada desde la carpeta antigua.
3. **Clave de Google** ([#4](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/4)). La app solo la usa para autocompletar la dirección en «Cerca de», y funciona sin ella; la versión de producción no la lleva. En Google Cloud Console → *APIs y servicios* → *Credenciales*:
    - Lo más sencillo: **borrar la clave**.
    - Si se quiere conservar: crear una nueva, borrar la antigua y restringir la nueva por dominio (*HTTP referrers*) y a las API de mapas que use el autocompletado (Maps JavaScript, Places y Geocoding). Firebase ya no hace falta.
4. **Cerrar el proyecto de Firebase** ([#5](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/5)). La app ya no lo usa. Comprueba primero si hay datos que quieras guardar en Firestore o Storage; después, en la consola de Firebase, *Configuración del proyecto* → *Eliminar proyecto*. Asegúrate antes de que ninguna otra aplicación usa ese proyecto: se borra entero, también en Google Cloud.
5. **Opcional:** pedir a GitHub Support que borre el commit antiguo ([#8](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/8)).

### 2. Ajustes de GitHub

Solo los puede cambiar quien administra el repositorio, en *Settings*:

1. **Publicar la documentación** ([#6](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/6)): *Pages* → **Source: GitHub Actions**. Después, pestaña **Actions** → *Publicar documentación* → *Run workflow* sobre `main`. Cuando se abran las [dos direcciones](documentacion.md#publicacion-en-github-pages), cierra #6 y [#22](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/22).
2. **Avisos de seguridad de dependencias** ([#81](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/81)): en el apartado de seguridad del código (*Code security*), comprueba que **Dependabot alerts** está activado.
3. **Comprobaciones obligatorias** ([#20](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/20)): en *Branches* (o *Rules*), exige para `main` los cuatro trabajos: «Backend (Django)», «Frontend (React)», «Copias de seguridad» y «Documentación (ES y EN)». Así no se puede aceptar un PR que falle.

### 3. Servidor, dominio y correo

1. **Elegir el alojamiento.** Basta un servidor con Docker. Los pasos están en [Producción y demo](produccion.md#puesta-en-marcha).
2. **Dominio** ([#50](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/50)): en el panel del proveedor del dominio, apunta el DNS al servidor o al túnel. El nombre va en `DEMO_DOMINIO`. Solo si se conserva la clave de Google, añade el dominio a sus restricciones.
3. **Correo** ([#51](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/51)): hace falta una cuenta SMTP, los registros SPF, DKIM y DMARC en el DNS, y decidir quién recibe los avisos (`ENTITY_REQUEST_NOTIFICATION_EMAILS`). **Sin correo real, los gestores no pueden terminar el registro.** Pasos y prueba en [Correo](produccion.md#correo).
4. **Proveedor de direcciones**: elegir una opción de [la tabla](produccion.md#busqueda-de-direcciones-geocodificacion).
5. **Copias automáticas** ([#52](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/52)): programar la [copia diaria](produccion.md#copia-automatica), enviarla cifrada a otro sitio, guardar `.env.demo` aparte y ensayar una restauración.
6. **Cuentas del admin**: una por persona, cada una con su [doble factor](produccion.md#doble-factor-2fa) activado nada más crearla. Quien además gestione un lugar necesita otra cuenta, con otro correo.

### 4. Contenido

1. **Textos legales** ([#63](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/63)): aviso legal, privacidad y cookies. Las páginas ya están, con enlaces en el pie. Falta poner los [datos del titular](produccion.md#con-lugares-reales-sin-la-demo) en el servidor y que el titular dé el visto bueno a los textos. En [Datos para los textos legales](#datos-para-los-textos-legales) está lo que guarda la app.
2. **Lugares reales** ([#64](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/64)): 20–30, mejor en una o dos provincias. Se dan de alta con «Registrar entidad», en el admin uno a uno, o [todos a la vez desde una hoja de cálculo](manual-administracion.md#cargar-muchos-lugares-a-la-vez). Con los ajustes actuales, cada uno necesita aprobación, CIF y cuota marcada para salir en el mapa; la ficha de cada lugar en el admin dice qué le falta y tiene el botón para aprobarlo.
3. **Artículos** ([#65](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/65)): de 3 a 5, propios o enlaces. Se escriben en el admin, en *Contenido de la web → Artículos*; empiezan como borrador y se ven al [publicarlos](modelo-de-datos.md#articulo).
4. **Logo en grande, si existe** ([#54](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/54)): el icono de la app instalada sale de un logo de 344×285 píxeles, ampliado. Con el original en 1024×1024 o más (o en SVG) se vería más nítido.

### 5. Piloto

1. **Pruebas generales** ([#66](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/66)): en el móvil y en el ordenador. Buscar y filtrar, mapa y «Cómo llegar», ficha, alta con cuenta, «Mi espacio», contacto, artículos y ranking. En la administración, aprobar un lugar siguiendo el [manual](manual-administracion.md#aprobar-un-lugar). Lee también las páginas `/como-funciona` y `/ayuda`: si algo no se entiende, también es un fallo. Cada fallo, en un issue con la etiqueta `bug`. El diseño móvil se ha revisado con un navegador simulado, así que conviene probarlo en teléfonos reales, sobre todo en un iPhone. Falta también [instalar la app](produccion.md#comprobar-que-funciona) en un Android y en un iPhone; si funciona, cierra [#54](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/54).
2. **Usuarios de prueba** ([#67](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/67)): lista de deportistas y entidades, forma de recoger su opinión y mensaje de invitación.

## Datos para los textos legales

Esto describe lo que hace la app, para quien escriba los textos. Si algo de aquí cambia, cambia también `deporteca_frontend/src/pages/Legal.jsx`. No es asesoramiento legal.

**Qué se guarda:**

| Dato | Cuándo | De quién |
|---|---|---|
| Nombre, correo, asunto y mensaje | Página de contacto | Quien escribe |
| Correo y contraseña (cifrada, no se puede leer) | Al crear una cuenta | Gestores y personal |
| Persona de contacto, correo, teléfono, CIF, dirección y redes | Alta de un lugar | Gestor y entidad. En un lugar verificado se publican el teléfono, el correo y la web |
| Filtros y texto de cada búsqueda, número de resultados y fecha | Cada búsqueda | De nadie: no se guarda usuario, IP ni navegador. El texto es libre, así que podría contener lo que alguien escriba |
| **Recuento de visitas y clics** por lugar y día | Al abrir una ficha o pulsar un contacto | De nadie: solo lugar, tipo, día y total. El texto de privacidad lo menciona |

El correo de la cuenta de un gestor se usa para enviarle los códigos de acceso, para avisarle si cambia su contraseña y para avisarle, una vez, de que su lugar ya sale en la web.

El servidor también usa la IP para limitar el número de peticiones, y puede aparecer en sus registros técnicos.

**Cookies propias:** `csrftoken` (seguridad de los formularios; se crea al abrir la web) y `sessionid` (mantiene la sesión; al crear una cuenta o entrar). No hay cookies de publicidad ni de analítica propias. Además, el navegador guarda una copia de los archivos de la web (programa, estilos y logo) para abrirla sin conexión; no incluye datos personales ni de lugares.

**Almacenamiento del navegador** (`localStorage`): una sola clave, `deporteca-recorrido-visto`. Se crea la primera vez que un gestor ve el recorrido de «Mi espacio» y sirve para no repetirlo. Su valor es siempre `1`, sin datos personales, y no se envía al servidor.

**Servicios externos que recibe el navegador** (ven la IP del visitante): mapas de OpenStreetMap y, solo si se configura la clave, Google Places. Los tipos de letra y los iconos del mapa los sirve la propia web. Las direcciones que se buscan se envían, desde el servidor, al proveedor de direcciones. Al elegir alojamiento, túnel y proveedor de correo, añádelos a esta lista.

## Manejar la aplicación

| Para… | Ver |
|---|---|
| Arrancarla en un ordenador | [Puesta en marcha](puesta-en-marcha.md#arranque-rapido-con-docker-recomendado) |
| Publicarla en un servidor | [Producción y demo](produccion.md#puesta-en-marcha) |
| Hacer una copia | [Copias de seguridad](produccion.md#copias-de-seguridad) |
| Recuperar una copia | [Restaurar](produccion.md#restaurar) |
| El trabajo de cada día: aprobar lugares, cuotas, artículos, mensajes | [Manual de administración](manual-administracion.md), con imágenes. También se abre desde el inicio del admin |
| Recuperar el acceso al admin | [Doble factor](produccion.md#doble-factor-2fa) |

**Actualizar la versión publicada**: haz antes una copia de seguridad y después, en el servidor, desde la carpeta del repositorio:

```bash
git pull
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo up -d --build
```

Si usas el túnel de Cloudflare, añade `--profile tunel` antes de `up`. Los cambios de la base de datos se aplican solos al arrancar. Al terminar, sigue [Comprobar que funciona](produccion.md#comprobar-que-funciona).

## Para después del piloto

Está en el milestone [Después del piloto](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/milestone/13): eventos destacados, reclamar un perfil y pagar la cuota, y valoraciones. Los detalles técnicos pendientes están en [Problemas conocidos](problemas-conocidos.md).
