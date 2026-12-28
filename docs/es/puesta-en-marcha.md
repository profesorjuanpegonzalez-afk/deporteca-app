# Puesta en marcha

Esta página explica cómo montar el entorno desde cero, cómo volver a arrancarlo cada día y cómo pasar desde la versión anterior del proyecto (con la configuración escrita en el código).

## Requisitos

- Python 3.12 o superior
- Node.js 22.12 o superior (Vite no arranca con versiones antiguas)
- PostgreSQL 15 o superior: instalado en el sistema **o** con Docker (ver abajo)

O solo Docker, con el arranque rápido.

## Arranque rápido con Docker (recomendado)

Solo necesitas [Docker](https://docs.docker.com/get-docker/) (Docker Desktop en Windows y macOS). Levanta la base de datos, el backend y el frontend con un comando. Desde la raíz del repositorio:

```bash
# Solo la primera vez: crea los .env y rellena al menos POSTGRES_PASSWORD y DJANGO_SECRET_KEY
cp deporteca_project/.env.example deporteca_project/.env    # Windows: copy
cp deporteca_frontend/.env.example deporteca_frontend/.env

docker compose up -d --build
docker compose exec api python manage.py seed_catalogos
docker compose exec api python manage.py seed_demo_lugares   # datos ficticios (ver paso 2)
docker compose exec api python manage.py createsuperuser
```

- App: `http://localhost:3000` · Admin: `http://localhost:8000/admin/`
- La primera vez que entres en el admin te pedirá activar el doble factor con una app del móvil. Si pierdes el acceso: `docker compose exec api python manage.py restablecer_2fa <usuario>`. Ver [Doble factor](produccion.md#doble-factor-2fa).
- El código está montado en los contenedores: al guardar un archivo, el backend y el frontend se recargan solos.
- Las migraciones se aplican solas al arrancar el backend.
- Cualquier comando de Django: `docker compose exec api python manage.py <comando>` (por ejemplo `test lugares.tests`).

| Para… | Comando |
|---|---|
| Ver los registros | `docker compose logs -f api` (o `web`, `db`) |
| Parar (se conservan los datos) | `docker compose down` |
| Volver a arrancar | `docker compose up -d` |
| Tras cambiar `requirements.txt` o `package.json` | `docker compose up -d --build -V` (`-V` renueva las dependencias; la base de datos y las imágenes se conservan) |
| Borrar también la base de datos y las imágenes subidas | `docker compose down -v` |

Ajustes propios de tu máquina (otros puertos, una red, un dominio local…) van en `compose.override.yaml`, que git ignora. Docker lo aplica automáticamente.

Si prefieres no usar Docker, sigue los pasos 1 a 3.

## 1. Base de datos

Elige **una** opción.

=== "Docker"

    Crea un contenedor con la base de datos `deporteca` (solo la primera vez):

    ```bash
    docker run -d --name deporteca-pg \
      -e POSTGRES_DB=deporteca \
      -e POSTGRES_PASSWORD=pon-aqui-una-contraseña \
      -p 127.0.0.1:5432:5432 \
      postgres:15
    ```

    Usa la misma contraseña en `POSTGRES_PASSWORD` del archivo `.env` del backend. Los datos se guardan dentro del contenedor: `docker stop deporteca-pg` lo para sin perder nada y `docker start deporteca-pg` lo vuelve a arrancar.

=== "PostgreSQL instalado"

    Crea la base de datos (solo la primera vez), con pgAdmin o desde la terminal:

    ```bash
    createdb -U postgres deporteca
    ```

    En `.env` pon el usuario y la contraseña de tu instalación (`POSTGRES_USER`, `POSTGRES_PASSWORD`).

## 2. Backend

```bash
cd deporteca_project
python -m venv .venv
# Windows (PowerShell): .venv\Scripts\Activate.ps1
# Linux / macOS:        source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env
```

Edita `.env` y rellena como mínimo `DJANGO_SECRET_KEY` y `POSTGRES_PASSWORD`. Para generar una clave:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Después:

```bash
python manage.py migrate
python manage.py seed_catalogos       # deportes, sexos, categorías de edad, tipos...
python manage.py createsuperuser      # usuario para /admin/
```

Para la ubicación y los datos, elige una de estas dos opciones:

```bash
# A) Solo las comunidades autónomas y provincias reales (71 registros), sin lugares
python manage.py loaddata provincias_y_ccaa.json

# B) Demo: lo de A (si la tabla está vacía), los catálogos y 14 lugares ficticios ya publicables
python manage.py seed_demo_lugares
```

`seed_demo_lugares` se puede repetir sin duplicar nada. Los lugares son inventados (correos y webs en `example.org`, teléfonos `900 000 0xx`) y salen en la búsqueda desde el primer momento.

```bash
python manage.py runserver
```

- API: `http://127.0.0.1:8000/api/`
- Admin: `http://127.0.0.1:8000/admin/`
- En `http://127.0.0.1:8000/` (la raíz) es normal ver un error 404: el backend solo tiene `/api/` y `/admin/`.

## 3. Frontend

```bash
cd deporteca_frontend
npm ci
cp .env.example .env          # Windows: copy .env.example .env
```

Revisa `.env` (ver [Variables de entorno](#variables-de-entorno)); la clave de Google Maps es opcional. Luego:

```bash
npm start
```

La app queda en `http://localhost:3000` (el navegador no se abre solo). Para generar la versión de producción: `npm run build`.

!!! warning "Si tu `.env` es anterior a Vite (#80)"
    Las variables del frontend empezaban por `REACT_APP_`: cambia ese prefijo por `VITE_` en tu `.env`. Con los nombres antiguos se ignoran.

Con Docker, los cambios de `.env` no se aplican hasta volver a crear el contenedor: `docker compose up -d web`. Sin Docker, si un cambio no se nota, para `npm start` (Ctrl+C) y vuelve a lanzarlo.

## Volver a arrancar el entorno

Una vez montado, el día a día es arrancar las tres piezas **en este orden**, cada una en su terminal:

```bash
# 1. Base de datos (solo con Docker; PostgreSQL instalado suele arrancar solo)
docker start deporteca-pg

# 2. Backend
cd deporteca_project
.venv\Scripts\Activate.ps1      # Linux / macOS: source .venv/bin/activate
python manage.py migrate        # por si hay migraciones nuevas
python manage.py runserver

# 3. Frontend
cd deporteca_frontend
npm ci                          # solo si package-lock.json ha cambiado
npm start
```

Para parar: Ctrl+C en el backend y en el frontend, y `docker stop deporteca-pg` si usas Docker.

## Pasar desde la versión anterior

Hasta octubre de 2026, las claves y la configuración estaban escritas directamente en `settings.py` y `App.js`. Ahora se leen de archivos `.env`. Si ya tenías el proyecto funcionando:

1. **Copia tus documentos personales fuera de la carpeta del proyecto** y vuelve a clonar el repositorio (o `git fetch && git reset --hard origin/main`). No hagas `push` desde la carpeta antigua: volvería a subir el historial y los archivos borrados.
2. Crea el entorno virtual nuevo en `deporteca_project/.venv` (el antiguo `venv/` ya no se usa) e instala `requirements.txt`.
3. Crea `deporteca_project/.env` a partir de `.env.example`:
    - `POSTGRES_PASSWORD`: la contraseña de tu PostgreSQL local (antes estaba en `settings.py`).
    - `DJANGO_SECRET_KEY`: genera una **nueva** (la anterior se publicó en GitHub).
    - `DJANGO_DEBUG=true` en tu máquina.
4. Tu base de datos `deporteca` sigue igual: no hace falta volver a cargar datos. Ejecuta `python manage.py migrate` por si acaso.
5. Crea `deporteca_frontend/.env` a partir de `.env.example`. La clave de Google Maps (opcional) está en Google Cloud Console → *APIs y servicios* → *Credenciales*.
6. Arranca como en [Volver a arrancar el entorno](#volver-a-arrancar-el-entorno).

## Abrir la app desde otra máquina

Por defecto todo funciona en `localhost`. Si el proyecto corre en otro ordenador (un servidor, una máquina virtual…) y lo abres desde tu navegador, ten en cuenta:

1. **La forma más sencilla es un túnel SSH**, que hace que tu navegador use `localhost`:

    ```bash
    ssh -N -L 3000:localhost:3000 -L 8000:localhost:8000 usuario@servidor
    ```

    Después abre `http://localhost:3000`. Hacen falta **los dos** puertos: el navegador descarga la app del 3000 y llama a la API en el 8000.

2. **`VITE_BACKEND_API_BASE` es la URL de la API vista desde el navegador**, no desde el servidor. Con el túnel: `http://localhost:8000`. Y el origen desde el que abres la app tiene que estar en `DJANGO_CORS_ALLOWED_ORIGINS` (por defecto `http://localhost:3000`).

## Variables de entorno

Cada carpeta tiene un `.env.example` con todas las variables. Los archivos `.env` están en `.gitignore`: **nunca se suben al repositorio**.

### Backend (`deporteca_project/.env`)

| Variable | Obligatoria | Por defecto | Descripción |
|---|---|---|---|
| `DJANGO_SECRET_KEY` | **Sí** | — | Clave secreta de Django. Sin ella el servidor no arranca |
| `DJANGO_DEBUG` | No | `false` | `true` solo en desarrollo |
| `DJANGO_ALLOWED_HOSTS` | No | `localhost,127.0.0.1` | Dominios desde los que se sirve la API, separados por comas |
| `DJANGO_CORS_ALLOWED_ORIGINS` | No | `http://localhost:3000` | Orígenes del frontend permitidos, separados por comas |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_HOST` / `POSTGRES_PORT` | No | `deporteca` / `postgres` / vacío / `localhost` / `5432` | Conexión a PostgreSQL |
| `EMAIL_HOST` | No | vacío | Servidor SMTP. Vacío = los correos se imprimen en la consola. Ver [Producción](produccion.md#correo) |
| `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL` | No | `25`, `false`, `false` | Puerto y cifrado: 587 con TLS o 465 con SSL, nunca los dos |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | No | vacío | Usuario y contraseña del servidor SMTP |
| `EMAIL_TIMEOUT` | No | `10` | Segundos de espera al servidor de correo |
| `DEFAULT_FROM_EMAIL` | No | `no-reply@deporteca.local` | Remitente de todos los correos |
| `ENTITY_REQUEST_NOTIFICATION_EMAILS` | No | vacío | Quién recibe el aviso de nuevas solicitudes y mensajes de contacto, separados por comas. Vacío = nadie |
| `DJANGO_EMAIL_BACKEND` | No | según `EMAIL_HOST` | Otro backend de email de Django; si se pone, manda sobre `EMAIL_HOST` |
| `DJANGO_FRONTEND_URL` | No | `http://localhost:3000` | Dirección de la web React, para los enlaces de los correos a los gestores |
| `DEPORTECA_MOSTRAR_NO_VERIFICADOS` | No | `false` | `false`: en el mapa y la búsqueda solo salen los lugares verificados (cuota al día y CIF). `true`: salen todos los activos (aprobados y sin documentación pendiente) y los verificados van primero. Ver [Ciclo de vida de una entidad](ciclo-de-vida-entidad.md#activo-y-verificado) |
| `DEPORTECA_GEOCODER_URL` / `DEPORTECA_GEOCODER_USER_AGENT` / `DEPORTECA_GEOCODER_API_KEY` | No | `https://nominatim.openstreetmap.org` / `deporteca-app` / vacío | Proveedor de la búsqueda de direcciones: Nominatim o un servicio compatible, nombre y contacto de la app, y clave si la pide. Ver [Producción](produccion.md#busqueda-de-direcciones-geocodificacion) |
| `DJANGO_THROTTLE_ANON` / `DJANGO_THROTTLE_FORMULARIOS` / `DJANGO_THROTTLE_DIRECCIONES` / `DJANGO_THROTTLE_INTERACCIONES` | No | `300/min` / `10/hour` / `30/min` / `60/min` | Límites de peticiones por IP: todo lo anónimo, formularios públicos, sugerencias de dirección y visitas/clics por lugar (#46). Ver [Producción](produccion.md) |

### Frontend (`deporteca_frontend/.env`)

| Variable | Descripción |
|---|---|
| `VITE_BACKEND_API_BASE` | URL del backend **vista desde el navegador**. Por defecto `http://127.0.0.1:8000` |
| `VITE_GOOGLE_MAPS_API_KEY` | Opcional. Clave de Google Places para el autocompletado. Vacía = campo de texto normal |
| `VITE_MAP_TILE_URL`, `VITE_MAP_TILE_ATTRIBUTION` | Opcionales. URL de las teselas del mapa y su atribución. Vacías = OpenStreetMap |
| `VITE_LEGAL_TITULAR`, `VITE_LEGAL_NIF`, `VITE_LEGAL_DOMICILIO`, `VITE_LEGAL_CORREO` | Nombre, NIF, domicilio y correo del titular, para los textos legales. Vacías = «Pendiente de completar» |
| `DEV_ALLOWED_HOSTS` | Opcional, solo en desarrollo. Otros nombres desde los que abres la app (por ejemplo, detrás de un proxy), separados por comas. `localhost` siempre vale |

!!! warning "Las variables `VITE_*` son públicas"
    Vite las incrusta en el JavaScript que descarga el navegador. No pongas secretos ahí. Protege la clave de Google con **restricciones de dominio (HTTP referrer) y de API** en Google Cloud Console.

## Comprobaciones

```bash
# Backend
python manage.py check
python manage.py test lugares.tests
ruff check .                  # requiere: pip install ruff

# Frontend
npm run lint
npm run build
```

En Windows, `deporteca_project/scripts/verify.ps1` ejecuta las comprobaciones del backend.

### Comprobaciones automáticas (GitHub Actions)

En cada pull request y en cada cambio en `main`, GitHub ejecuta el workflow **Comprobaciones** (`.github/workflows/comprobaciones.yml`), con cuatro trabajos en paralelo:

| Trabajo | Qué hace |
|---|---|
| Backend (Django) | `ruff check .`, `manage.py check`, `makemigrations --check --dry-run` y `manage.py test lugares.tests`, con una base de datos PostgreSQL 15 temporal y `DJANGO_DEBUG=false` (por eso ejecuta antes `collectstatic`) |
| Frontend (React) | `npm ci`, `npm run lint` (los avisos cuentan como errores) y `npm run build`. Después construye la imagen de producción, la arranca y comprueba que nginx sirve la portada, una ruta de la app, los archivos de `/static/` y los de la app instalable (manifiesto, iconos y `sw.js`) |
| Copias de seguridad | `shellcheck`, `docker compose -f compose.demo.yaml config -q` (valida el archivo de producción sin arrancarlo) y una copia y restauración reales con `scripts/copia.sh` y `scripts/restaurar.sh`, en un entorno temporal. Ver [Copias de seguridad](produccion.md#copias-de-seguridad) |
| Documentación (ES y EN) | `zensical build` y después `zensical build -f zensical.en.toml` |

El resultado aparece al final de cada PR y en la pestaña **Actions** del repositorio. También se puede lanzar a mano desde esa pestaña (*Run workflow*). No necesita secretos: la clave de Django y la contraseña de la base de datos del workflow son valores de prueba.

Si añades o cambias una comprobación, cambia también el workflow para que sigan siendo las mismas.

## Si algo falla

| Síntoma | Causa probable |
|---|---|
| `ImproperlyConfigured: Falta DJANGO_SECRET_KEY` | No existe `deporteca_project/.env` o falta la variable |
| `connection to server at "localhost" … failed` | PostgreSQL no está en marcha (`docker start deporteca-pg`) o la contraseña de `.env` no coincide |
| 404 en `http://127.0.0.1:8000/` | Normal: usa `/api/` o `/admin/` |
| "No se ha podido hacer la búsqueda" | El navegador no llega a `VITE_BACKEND_API_BASE`: backend parado, puerto 8000 sin túnel, o CORS. En desarrollo, el mensaje muestra la URL a la que intenta conectar |
| La búsqueda no devuelve nada | No hay lugares publicables: aprobados, con CIF y con la cuota al día (o, con `DEPORTECA_MOSTRAR_NO_VERIFICADOS=true`, solo aprobados) |
| He cambiado `.env` del frontend y no pasa nada | Con Docker, `docker compose up -d web`; sin Docker, reinicia `npm start`. Comprueba que las variables empiezan por `VITE_` |
| `Blocked request. This host … is not allowed` | Abres la app de desarrollo con otro nombre: añádelo a `DEV_ALLOWED_HOSTS` en el `.env` del frontend |
