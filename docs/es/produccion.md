# Producción y demo

`compose.demo.yaml` levanta Deporteca como en producción: sirve tanto para una **demo pública con datos ficticios** como de base para el despliegue real del piloto. No depende de ningún alojamiento concreto: basta un servidor con Docker.

## Qué cambia respecto al entorno de desarrollo

| | Desarrollo (`compose.yaml`) | Producción (`compose.demo.yaml`) |
|---|---|---|
| Django | `runserver`, `DEBUG=true` | gunicorn, `DEBUG=false`, usuario sin privilegios |
| Web | servidor de desarrollo de React | web compilada servida por nginx |
| Código | montado desde tu carpeta | dentro de la imagen |
| Dominio | API en otro puerto | web y API en el mismo dominio (`/api/`) |
| `/admin/` | abierto | solo desde `DEMO_HOST_ADMIN`; en el dominio público da 404 |

Además, con `DEBUG=false`:

- Cookies solo por HTTPS, redirección a HTTPS y cabeceras de seguridad (HSTS, `nosniff`, `X-Frame-Options`).
- Límite de peticiones por IP: formularios públicos (alta de entidad, sugerencias) **10 por hora**, sugerencias de dirección 30 por minuto, visitas y clics contados por lugar (#46) 60 por minuto, el resto 300 por minuto. Se cambian con `DJANGO_THROTTLE_FORMULARIOS`, `DJANGO_THROTTLE_DIRECCIONES`, `DJANGO_THROTTLE_INTERACCIONES` y `DJANGO_THROTTLE_ANON`.
- Los errores se registran en `docker logs`, nunca se muestran al visitante.
- Redes separadas: la base de datos no tiene salida a internet; solo la API sale (para [buscar direcciones](#busqueda-de-direcciones-geocodificacion) y enviar [correo](#correo)).

## Puesta en marcha

```bash
cp .env.demo.example .env.demo     # rellena dominio, DJANGO_SECRET_KEY y POSTGRES_PASSWORD
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo up -d --build
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo exec api python manage.py seed_demo_lugares
```

La web queda en `http://127.0.0.1:8080` (solo en la propia máquina). Delante hace falta algo que ponga HTTPS:

- **Túnel de Cloudflare** (recomendado): crea un túnel en Cloudflare Zero Trust, copia su token en `TUNNEL_TOKEN` y arranca con `--profile tunel`. En el túnel, el nombre público apunta a `http://web:8080`. No hace falta abrir puertos.
- **Proxy propio** (nginx, Caddy, Nginx Proxy Manager...): que reenvíe a la web y envíe `X-Forwarded-For` y `X-Forwarded-Proto`.

!!! warning "La web se compila con su configuración"
    Las variables `VITE_*` quedan dentro del JavaScript al compilar. Si cambias `.env.demo`, vuelve a ejecutar `up -d --build`. Un `.env.demo` anterior al cambio a Vite (#80) sigue sirviendo: `REACT_APP_MAP_TILE_URL` y `REACT_APP_MAP_TILE_ATTRIBUTION` se usan si las nuevas `VITE_…` no están o están vacías.

**Textos legales:** antes de abrir la web al público, rellena en `.env.demo` los datos del titular (`VITE_LEGAL_TITULAR`, `VITE_LEGAL_NIF`, `VITE_LEGAL_DOMICILIO`, `VITE_LEGAL_CORREO`). Salen en `/aviso-legal` y `/privacidad`; no los escribas en el código ni en un issue, porque el repositorio es público.

### Con lugares reales, sin la demo

`seed_demo_lugares` crea 14 lugares inventados. Para una web con lugares reales, ejecuta en su lugar estos dos comandos, **una sola vez**, con la base de datos recién creada:

```bash
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo exec api python manage.py loaddata provincias_y_ccaa.json
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo exec api python manage.py seed_catalogos
```

El primero carga las comunidades autónomas y las provincias; el segundo, los deportes, las edades y las demás listas. **Sin provincias nadie puede registrar un lugar**, porque el alta obliga a elegir una. Los servicios de la instalación y los tipos de evento empiezan vacíos: se añaden en el admin, en *Catálogos*.

### Base de datos

PostgreSQL 13 o posterior (`compose.demo.yaml` usa la 15). La búsqueda sin tildes (#155) necesita la extensión `unaccent`, que viene con PostgreSQL. La crea sola la migración al arrancar la API: es una extensión «de confianza», así que basta con que el usuario de la app sea el propietario de la base de datos (o tenga permiso `CREATE` en ella); no hace falta un superusuario. Si el alojamiento ofrece PostgreSQL gestionado, comprueba que permite `unaccent`.

## Admin

`/admin/` solo responde en el host de `DEMO_HOST_ADMIN` (por ejemplo, un nombre interno con HTTPS). Para crear el usuario:

```bash
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo exec api python manage.py createsuperuser
```

**Una cuenta por persona**: crea una para cada miembro del personal y no compartáis usuario ni contraseña. Así se sabe quién hizo cada cambio (el «Histórico» del admin) y se puede quitar el acceso a una sola persona. Quien no necesite permiso para todo puede ser *staff* sin ser superusuario.

### Doble factor (2FA)

En `/admin/` es **obligatorio**, también en desarrollo (#68): contraseña y, después, un código de 6 cifras de una app de autenticación (Google Authenticator, Aegis, 2FAS, Bitwarden…).

**Activarlo** (la primera vez que entras):

1. Entra en `/admin/` con tu usuario y contraseña.
2. Escanea el QR con la app, o escribe en ella la clave que sale debajo.
3. Escribe el código de 6 cifras que muestra la app.
4. Guarda los **10 códigos de respaldo** en un gestor de contraseñas o en papel: solo se muestran una vez. Cada uno sirve para entrar una vez sin el móvil.

Hazlo nada más crear la cuenta: hasta entonces, quien sepa la contraseña podría activar su propio móvil.

**Recuperar el acceso**:

| Situación | Qué hacer |
|---|---|
| Sin el móvil, con códigos de respaldo | Escribe uno en lugar del código de la app |
| Quedan pocos códigos, o los ha visto alguien | Arriba en el admin, «Códigos de respaldo» → crear otros (los anteriores dejan de funcionar) |
| Móvil nuevo, o sin móvil ni códigos | Otro superusuario borra las filas de esa cuenta en el admin, en *Cuentas y acceso → Doble factor (2FA)*. O, en el servidor, `python manage.py restablecer_2fa <usuario>` (dentro del contenedor `api`). Al volver a entrar se activa de nuevo |
| Contraseña olvidada | En el servidor, `python manage.py changepassword <usuario>` |

Si sospechas que alguien ha entrado con una cuenta, cambia también su contraseña: eso cierra sus sesiones abiertas.

### Límite de intentos

Tras **5 contraseñas fallidas** con el mismo usuario en 5 minutos (o 10 por minuto desde la misma IP), el login no acepta ninguna, ni la buena, hasta que pasa ese tiempo. Los códigos del 2FA tienen el mismo límite por cuenta. Para que funcione bien en producción:

- `DJANGO_CACHE_TABLE`: los contadores se guardan en la caché, y con varios procesos tiene que ser compartida.
- `DJANGO_NUM_PROXIES`: cuántos proxies hay delante de Django, para contar por la IP del visitante y no por la del proxy.

`compose.demo.yaml` ya pone los dos.

## Copias de seguridad

`scripts/copia.sh` guarda dos archivos con la misma fecha en `copias/` (#52):

- `deporteca-<fecha>.dump`: la base de datos completa.
- `deporteca-<fecha>.media.tar.gz`: las imágenes subidas (logos de los lugares).

Los scripts se ejecutan en el servidor, desde la carpeta del repositorio, con las mismas opciones de `docker compose` con las que arrancaste la app. En Windows, desde WSL o Git Bash.

```bash
scripts/copia.sh -p deporteca-demo -f compose.demo.yaml --env-file .env.demo   # producción
scripts/copia.sh                                                               # desarrollo
```

Al terminar borra las copias de más de 14 días, solo si la nueva ha salido bien. Se cambia con `COPIAS_DIAS` (`0` = no borrar nunca), y la carpeta con `COPIAS_DIR`.

!!! warning "Guárdalas también fuera del servidor, y cifradas"
    Si se pierde el servidor, se pierden las copias que estén en él. Llevan datos personales y las claves del doble factor: no las subas al repositorio ni las envíes por correo. Guarda aparte `.env.demo`: no va dentro de la copia y hace falta para volver a montar la app.

### Copia automática

Cuando haya servidor, prográmala una vez al día con `cron` (`crontab -e`, con un usuario que pueda usar Docker):

```cron
30 4 * * * cd /ruta/a/deporteca-app && scripts/copia.sh -p deporteca-demo -f compose.demo.yaml --env-file .env.demo >> copias/copia.log 2>&1
```

Antes crea la carpeta con `mkdir -p copias`. Después, programa el envío de `copias/` a otro sitio (otro servidor o un almacenamiento en la nube; `restic` y `rclone` cifran) y revisa de vez en cuando que hay una copia de hoy. Si el alojamiento ya ofrece copias de la base de datos, sirven como segunda copia.

### Ensayar una restauración

Una copia que nunca se ha restaurado no es de fiar. Hazlo una vez al mes y siempre antes de una actualización grande:

```bash
scripts/restaurar.sh --probar copias/deporteca-<fecha>.dump -p deporteca-demo -f compose.demo.yaml --env-file .env.demo
```

Restaura la copia en una base de datos aparte, muestra cuántos lugares, cuentas y solicitudes tiene, y la borra. No para la web ni toca los datos actuales.

### Restaurar

```bash
scripts/restaurar.sh copias/deporteca-<fecha>.dump -p deporteca-demo -f compose.demo.yaml --env-file .env.demo
```

1. Pide escribir el nombre de la base de datos (`deporteca`) para confirmar.
2. Restaura la copia en una base de datos nueva. Si falla, los datos actuales siguen como estaban.
3. Para la API un momento y cambia una base de datos por la otra. Al arrancar, la API aplica las migraciones que falten.
4. Recupera las imágenes de la copia. Las subidas después no se borran.

Lo que se haya guardado después de la copia deja de verse, pero no se pierde: la base de datos anterior queda como `deporteca_anterior_<fecha>`. Cuando hayas comprobado la web y el admin, bórrala (con el nombre que mostró el script):

```bash
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo exec db dropdb -U deporteca deporteca_anterior_<fecha>
```

**En un servidor nuevo**: copia `.env.demo`, arranca la app con los pasos de [Puesta en marcha](#puesta-en-marcha) (sin `seed_demo_lugares`) y restaura.

En cada pull request, la comprobación «Copias de seguridad» hace una copia, borra los datos y los restaura en un entorno de prueba.

## Sin Google

Sin `VITE_GOOGLE_MAPS_API_KEY`, el campo de dirección es un texto normal (el backend busca la dirección con el proveedor de la sección siguiente). Es lo que usa la demo.

## Búsqueda de direcciones (geocodificación)

Convertir una dirección en un punto del mapa lo hace siempre el backend, nunca el navegador (salvo el autocompletado de Google, si hay clave). Por defecto usa el **Nominatim público** de OpenStreetMap (#47), gratuito y sin clave, pero su [política de uso](https://operations.osmfoundation.org/policies/nominatim/) limita la app entera a una petición por segundo y no permite autocompletado. Nuestro formulario solo busca al pulsar un botón, así que sirve para la demo y las pruebas; con uso real hay que elegir otra opción:

| Opción | Coste | Qué poner en el `.env` del backend |
|---|---|---|
| Nominatim público | Gratis, con los límites anteriores | `DEPORTECA_GEOCODER_USER_AGENT` con el nombre de la app y un contacto |
| Servicio compatible con Nominatim (por ejemplo, LocationIQ) | Según el plan del proveedor | `DEPORTECA_GEOCODER_URL` y `DEPORTECA_GEOCODER_API_KEY` |
| Nominatim propio | El servidor (necesita bastante memoria y disco) | `DEPORTECA_GEOCODER_URL` |

- El servicio tiene que tener la misma API que Nominatim: `<URL>/search?q=…&format=json`, con la clave (si la pide) en el parámetro `key`. La URL se escribe sin `/search`. Un proveedor con otra API necesita cambios en `lugares/geocodificacion.py`.
- Antes de elegir, comprueba sus condiciones: límites, si deja **guardar** las coordenadas (la app las guarda en cada lugar), la atribución y dónde trata los datos.
- Después de cambiar las variables, vuelve a crear el contenedor de la API (`up -d api`) y busca una dirección en el alta de un lugar.
- Con `compose.demo.yaml`, las variables van en `.env.demo` (están comentadas en `.env.demo.example`).

## Correo

La app envía cuatro tipos de correo: el **aviso al personal** de cada alta y mensaje de contacto, los **códigos de las cuentas** de los gestores (confirmar el correo, cambiar la contraseña), el **aviso de seguridad** cuando cambia la contraseña de una cuenta y el **aviso al gestor** cuando su lugar sale en la web por primera vez. Sin configurar nada se imprimen en la consola (`docker logs`) y no le llegan a nadie: sin correo real, los gestores no pueden terminar el registro (#51).

Hace falta una cuenta SMTP (la del proveedor del dominio o un servicio de envío). En el entorno del backend:

```ini
EMAIL_HOST=smtp.tu-proveedor.com
EMAIL_PORT=587
EMAIL_USE_TLS=true
EMAIL_HOST_USER=usuario
EMAIL_HOST_PASSWORD=contraseña
DEFAULT_FROM_EMAIL=Deporteca <avisos@tu-dominio.es>
ENTITY_REQUEST_NOTIFICATION_EMAILS=persona1@tu-dominio.es,persona2@tu-dominio.es
DJANGO_FRONTEND_URL=https://tu-dominio.es
```

- Si el proveedor usa el puerto 465, pon `EMAIL_PORT=465`, `EMAIL_USE_TLS=false` y `EMAIL_USE_SSL=true`.
- Si tu `.env` viene de una versión anterior, borra la línea `DJANGO_EMAIL_BACKEND=…console…`: manda sobre `EMAIL_HOST` y los correos seguirían en la consola.
- El remitente tiene que ser una dirección que el proveedor permita. Para que los correos no acaben en spam, añade al DNS del dominio los registros SPF y DKIM que indique el proveedor, y uno DMARC.
- Con `compose.demo.yaml`, las variables van en `.env.demo` (están comentadas en `.env.demo.example`). `DJANGO_FRONTEND_URL` no hace falta: sale de `DEMO_DOMINIO`. Si la contraseña lleva `$` o `#`, ponla entre comillas simples.

Para probarlo, vuelve a crear el contenedor de la API (`up -d api`) y, dentro de él:

```bash
python manage.py sendtestemail tu-correo@example.org
```

Si algo está mal (contraseña, puerto, remitente), el error sale ahí mismo. Después registra un lugar de prueba y comprueba que llegan el código al gestor y el aviso al personal. Si falla el aviso de un alta, el alta se guarda igual, aparece en el admin y el error queda en `docker logs`.

## Comprobar que funciona

- `https://<dominio>/api/salud/` devuelve `{"estado": "ok"}`.
- `https://<dominio>/admin/` devuelve 404.
- Arriba de la web aparece el aviso «Versión de demostración» (se quita con `DEMO_AVISO=false`).
- La web se puede instalar (#54). Necesita HTTPS. En Android (Chrome): menú ⋮ → *Instalar aplicación* o *Añadir a pantalla de inicio*. En iPhone (Safari): *Compartir* → *Añadir a pantalla de inicio*. Con el modo avión, la app se abre y avisa de que no hay conexión.

Después de actualizar, quien ya tenía la web abierta o instalada puede ver la versión anterior una vez más: la nueva aparece al recargar o volver a abrirla.
