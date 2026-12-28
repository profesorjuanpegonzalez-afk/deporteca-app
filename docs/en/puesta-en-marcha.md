!!! info "Translation"
    This page is a translation of the [Spanish version](../puesta-en-marcha/), which is the source of truth. If they differ, the Spanish version is correct.

# Getting started

This page explains how to set up the environment from scratch, how to start it again day to day, and how to move over from the previous version of the project (with configuration written in the code).

## Requirements

- Python 3.12 or later
- Node.js 22.12 or later (Vite doesn't start on old versions)
- PostgreSQL 15 or later: installed on the system **or** via Docker (see below)

Or just Docker, with the quick start.

## Quick start with Docker (recommended)

All you need is [Docker](https://docs.docker.com/get-docker/) (Docker Desktop on Windows and macOS). It starts the database, the backend and the frontend with one command. From the repository root:

```bash
# First time only: create the .env files and fill in at least POSTGRES_PASSWORD and DJANGO_SECRET_KEY
cp deporteca_project/.env.example deporteca_project/.env    # Windows: copy
cp deporteca_frontend/.env.example deporteca_frontend/.env

docker compose up -d --build
docker compose exec api python manage.py seed_catalogos
docker compose exec api python manage.py seed_demo_lugares   # fictitious data (see step 2)
docker compose exec api python manage.py createsuperuser
```

- App: `http://localhost:3000` · Admin: `http://localhost:8000/admin/`
- The first time you log in to the admin it asks you to set up two-factor authentication with a phone app. If you lose access: `docker compose exec api python manage.py restablecer_2fa <username>`. See [Two-factor authentication](produccion.md#two-factor-authentication-2fa).
- The code is mounted into the containers: when you save a file, the backend and the frontend reload on their own.
- Migrations are applied automatically when the backend starts.
- Any Django command: `docker compose exec api python manage.py <command>` (for example `test lugares.tests`).

| To… | Command |
|---|---|
| See the logs | `docker compose logs -f api` (or `web`, `db`) |
| Stop (data is kept) | `docker compose down` |
| Start again | `docker compose up -d` |
| After changing `requirements.txt` or `package.json` | `docker compose up -d --build -V` (`-V` refreshes the dependencies; the database and the images are kept) |
| Also delete the database and the uploaded images | `docker compose down -v` |

Settings specific to your machine (other ports, a network, a local domain…) go in `compose.override.yaml`, which git ignores. Docker applies it automatically.

If you'd rather not use Docker, follow steps 1 to 3.

## 1. Database

Pick **one** option.

=== "Docker"

    Create a container with the `deporteca` database (first time only):

    ```bash
    docker run -d --name deporteca-pg \
      -e POSTGRES_DB=deporteca \
      -e POSTGRES_PASSWORD=put-a-password-here \
      -p 127.0.0.1:5432:5432 \
      postgres:15
    ```

    Use the same password for `POSTGRES_PASSWORD` in the backend `.env` file. The data lives inside the container: `docker stop deporteca-pg` stops it without losing anything, and `docker start deporteca-pg` starts it again.

=== "Installed PostgreSQL"

    Create the database (first time only), with pgAdmin or from the terminal:

    ```bash
    createdb -U postgres deporteca
    ```

    In `.env`, set your installation's user and password (`POSTGRES_USER`, `POSTGRES_PASSWORD`).

## 2. Backend

```bash
cd deporteca_project
python -m venv .venv
# Windows (PowerShell): .venv\Scripts\Activate.ps1
# Linux / macOS:        source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env
```

Edit `.env` and fill in at least `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD`. To generate a key:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Then:

```bash
python manage.py migrate
python manage.py seed_catalogos       # sports, sexes, age categories, types...
python manage.py createsuperuser      # user for /admin/
```

For locations and data, pick one of these two options:

```bash
# A) Only the real autonomous communities and provinces (71 records), no venues
python manage.py loaddata provincias_y_ccaa.json

# B) Demo: A (if the table is empty), the catalogues and 14 fictitious venues, already publishable
python manage.py seed_demo_lugares
```

`seed_demo_lugares` can be run again without duplicating anything. The venues are made up (emails and websites on `example.org`, phone numbers `900 000 0xx`) and show up in the search straight away.

```bash
python manage.py runserver
```

- API: `http://127.0.0.1:8000/api/`
- Admin: `http://127.0.0.1:8000/admin/`
- A 404 at `http://127.0.0.1:8000/` (the root) is normal: the backend only has `/api/` and `/admin/`.

## 3. Frontend

```bash
cd deporteca_frontend
npm ci
cp .env.example .env          # Windows: copy .env.example .env
```

Check `.env` (see [Environment variables](#environment-variables)); the Google Maps key is optional. Then:

```bash
npm start
```

The app is at `http://localhost:3000` (the browser doesn't open by itself). To produce the production build: `npm run build`.

!!! warning "If your `.env` is from before Vite (#80)"
    The frontend variables used to start with `REACT_APP_`: change that prefix to `VITE_` in your `.env`. The old names are ignored.

With Docker, changes to `.env` don't apply until the container is recreated: `docker compose up -d web`. Without Docker, if a change doesn't show, stop `npm start` (Ctrl+C) and start it again.

## Starting the environment again

Once set up, day to day you start the three pieces **in this order**, each in its own terminal:

```bash
# 1. Database (Docker only; installed PostgreSQL usually starts on its own)
docker start deporteca-pg

# 2. Backend
cd deporteca_project
.venv\Scripts\Activate.ps1      # Linux / macOS: source .venv/bin/activate
python manage.py migrate        # in case there are new migrations
python manage.py runserver

# 3. Frontend
cd deporteca_frontend
npm ci                          # only if package-lock.json changed
npm start
```

To stop: Ctrl+C in the backend and frontend, and `docker stop deporteca-pg` if you use Docker.

## Moving over from the previous version

Until October 2026, keys and configuration were written directly in `settings.py` and `App.js`. They are now read from `.env` files. If you already had the project running:

1. **Copy your personal documents out of the project folder** and clone the repository again (or `git fetch && git reset --hard origin/main`). Don't `push` from the old folder: it would upload the old history and the deleted files again.
2. Create the new virtual environment in `deporteca_project/.venv` (the old `venv/` is no longer used) and install `requirements.txt`.
3. Create `deporteca_project/.env` from `.env.example`:
    - `POSTGRES_PASSWORD`: your local PostgreSQL password (it used to be in `settings.py`).
    - `DJANGO_SECRET_KEY`: generate a **new** one (the old one was published on GitHub).
    - `DJANGO_DEBUG=true` on your machine.
4. Your `deporteca` database stays the same: no need to reload data. Run `python manage.py migrate` just in case.
5. Create `deporteca_frontend/.env` from `.env.example`. The Google Maps key (optional) is in Google Cloud Console → *APIs & Services* → *Credentials*.
6. Start everything as in [Starting the environment again](#starting-the-environment-again).

## Opening the app from another machine

By default everything works on `localhost`. If the project runs on another computer (a server, a virtual machine…) and you open it from your browser, keep in mind:

1. **The simplest way is an SSH tunnel**, which makes your browser use `localhost`:

    ```bash
    ssh -N -L 3000:localhost:3000 -L 8000:localhost:8000 user@server
    ```

    Then open `http://localhost:3000`. **Both** ports are needed: the browser downloads the app from 3000 and calls the API on 8000.

2. **`VITE_BACKEND_API_BASE` is the API URL as seen from the browser**, not from the server. With the tunnel: `http://localhost:8000`. And the origin you open the app from must be in `DJANGO_CORS_ALLOWED_ORIGINS` (default `http://localhost:3000`).

## Environment variables

Each folder has a `.env.example` listing every variable. `.env` files are in `.gitignore`: **they are never committed**.

### Backend (`deporteca_project/.env`)

| Variable | Required | Default | Description |
|---|---|---|---|
| `DJANGO_SECRET_KEY` | **Yes** | — | Django secret key. The server won't start without it |
| `DJANGO_DEBUG` | No | `false` | `true` only in development |
| `DJANGO_ALLOWED_HOSTS` | No | `localhost,127.0.0.1` | Hostnames the API is served from, comma-separated |
| `DJANGO_CORS_ALLOWED_ORIGINS` | No | `http://localhost:3000` | Allowed frontend origins, comma-separated |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_HOST` / `POSTGRES_PORT` | No | `deporteca` / `postgres` / empty / `localhost` / `5432` | PostgreSQL connection |
| `EMAIL_HOST` | No | empty | SMTP server. Empty = emails are printed to the console. See [Production](produccion.md#email) |
| `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL` | No | `25`, `false`, `false` | Port and encryption: 587 with TLS or 465 with SSL, never both |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | No | empty | SMTP server username and password |
| `EMAIL_TIMEOUT` | No | `10` | Seconds to wait for the mail server |
| `DEFAULT_FROM_EMAIL` | No | `no-reply@deporteca.local` | Sender of every email |
| `ENTITY_REQUEST_NOTIFICATION_EMAILS` | No | empty | Who receives notices of new requests and contact messages, comma-separated. Empty = nobody |
| `DJANGO_EMAIL_BACKEND` | No | depends on `EMAIL_HOST` | Another Django email backend; if set, it takes precedence over `EMAIL_HOST` |
| `DJANGO_FRONTEND_URL` | No | `http://localhost:3000` | Address of the React site, for the links in emails to managers |
| `DEPORTECA_MOSTRAR_NO_VERIFICADOS` | No | `false` | `false`: only verified venues (fee up to date and CIF) appear on the map and in the search. `true`: all active venues (approved, no documentation pending) appear, verified ones first. See [Entity lifecycle](ciclo-de-vida-entidad.md#active-and-verified) |
| `DEPORTECA_GEOCODER_URL` / `DEPORTECA_GEOCODER_USER_AGENT` / `DEPORTECA_GEOCODER_API_KEY` | No | `https://nominatim.openstreetmap.org` / `deporteca-app` / empty | Address search provider: Nominatim or a compatible service, the app's name and contact, and a key if it needs one. See [Production](produccion.md#address-search-geocoding) |
| `DJANGO_THROTTLE_ANON` / `DJANGO_THROTTLE_FORMULARIOS` / `DJANGO_THROTTLE_DIRECCIONES` / `DJANGO_THROTTLE_INTERACCIONES` | No | `300/min` / `10/hour` / `30/min` / `60/min` | Per-IP rate limits: all anonymous requests, public forms, address suggestions and visits/clicks per venue (#46). See [Production](produccion.md) |

### Frontend (`deporteca_frontend/.env`)

| Variable | Description |
|---|---|
| `VITE_BACKEND_API_BASE` | Backend URL **as seen from the browser**. Defaults to `http://127.0.0.1:8000` |
| `VITE_GOOGLE_MAPS_API_KEY` | Optional. Google Places key for address autocomplete. Empty = plain text field |
| `VITE_MAP_TILE_URL`, `VITE_MAP_TILE_ATTRIBUTION` | Optional. Map tile URL and its attribution. Empty = OpenStreetMap |
| `VITE_LEGAL_TITULAR`, `VITE_LEGAL_NIF`, `VITE_LEGAL_DOMICILIO`, `VITE_LEGAL_CORREO` | Owner's name, tax number, address and email, for the legal texts. Empty = «Pendiente de completar» |
| `DEV_ALLOWED_HOSTS` | Optional, development only. Other names you open the app from (for example, behind a proxy), comma-separated. `localhost` always works |

!!! warning "`VITE_*` variables are public"
    Vite embeds them in the JavaScript the browser downloads. Don't put secrets there. Protect the Google key with **HTTP-referrer and API restrictions** in Google Cloud Console.

## Checks

```bash
# Backend
python manage.py check
python manage.py test lugares.tests
ruff check .                  # requires: pip install ruff

# Frontend
npm run lint
npm run build
```

On Windows, `deporteca_project/scripts/verify.ps1` runs the backend checks.

### Automatic checks (GitHub Actions)

On every pull request and every change to `main`, GitHub runs the **Comprobaciones** workflow (`.github/workflows/comprobaciones.yml`), with four jobs in parallel:

| Job | What it does |
|---|---|
| Backend (Django) | `ruff check .`, `manage.py check`, `makemigrations --check --dry-run` and `manage.py test lugares.tests`, against a temporary PostgreSQL 15 database with `DJANGO_DEBUG=false` (so it runs `collectstatic` first) |
| Frontend (React) | `npm ci`, `npm run lint` (warnings count as errors) and `npm run build`. Then it builds the production image, starts it and checks that nginx serves the home page, an app route, the `/static/` files and those of the installable app (manifest, icons and `sw.js`) |
| Backups («Copias de seguridad») | `shellcheck`, `docker compose -f compose.demo.yaml config -q` (validates the production file without starting it) and a real backup and restore with `scripts/copia.sh` and `scripts/restaurar.sh` in a temporary environment. See [Backups](produccion.md#backups) |
| Documentation (ES and EN) | `zensical build`, then `zensical build -f zensical.en.toml` |

The result shows at the bottom of each PR and in the repository's **Actions** tab. It can also be started by hand from that tab (*Run workflow*). It needs no secrets: the workflow's Django key and database password are test values.

If you add or change a check, change the workflow too so they stay the same.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `ImproperlyConfigured: Falta DJANGO_SECRET_KEY` | `deporteca_project/.env` doesn't exist or the variable is missing |
| `connection to server at "localhost" … failed` | PostgreSQL isn't running (`docker start deporteca-pg`) or the password in `.env` doesn't match |
| 404 at `http://127.0.0.1:8000/` | Normal: use `/api/` or `/admin/` |
| "No se ha podido hacer la búsqueda" | The browser can't reach `VITE_BACKEND_API_BASE`: backend stopped, port 8000 not tunnelled, or CORS. In development, the message shows the URL it's trying to reach |
| The search returns nothing | No publishable venues: approved, with a CIF and the fee up to date (or, with `DEPORTECA_MOSTRAR_NO_VERIFICADOS=true`, just approved) |
| I changed the frontend `.env` and nothing happens | With Docker, `docker compose up -d web`; without Docker, restart `npm start`. Check that the variables start with `VITE_` |
| `Blocked request. This host … is not allowed` | You are opening the development app under another name: add it to `DEV_ALLOWED_HOSTS` in the frontend `.env` |
