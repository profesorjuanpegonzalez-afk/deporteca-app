# Production and demo

`compose.demo.yaml` runs Deporteca the way it runs in production. It serves both as a **public demo with fictitious data** and as the starting point for the real pilot deployment. It isn't tied to any particular host: a server with Docker is enough.

## What changes compared to the development setup

| | Development (`compose.yaml`) | Production (`compose.demo.yaml`) |
|---|---|---|
| Django | `runserver`, `DEBUG=true` | gunicorn, `DEBUG=false`, unprivileged user |
| Website | React development server | built site served by nginx |
| Code | mounted from your folder | inside the image |
| Domain | API on another port | site and API on the same domain (`/api/`) |
| `/admin/` | open | only from `DEMO_HOST_ADMIN`; 404 on the public domain |

On top of that, with `DEBUG=false`:

- HTTPS-only cookies, redirect to HTTPS and security headers (HSTS, `nosniff`, `X-Frame-Options`).
- Per-IP rate limits: public forms (entity sign-up, suggestions) **10 per hour**, address suggestions 30 per minute, visits and clicks counted per venue (#46) 60 per minute, everything else 300 per minute. Change them with `DJANGO_THROTTLE_FORMULARIOS`, `DJANGO_THROTTLE_DIRECCIONES`, `DJANGO_THROTTLE_INTERACCIONES` and `DJANGO_THROTTLE_ANON`.
- Errors are logged to `docker logs` and never shown to visitors.
- Separate networks: the database has no internet access; only the API goes out (for [address search](#address-search-geocoding) and sending [email](#email)).

## Getting it running

```bash
cp .env.demo.example .env.demo     # fill in the domain, DJANGO_SECRET_KEY and POSTGRES_PASSWORD
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo up -d --build
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo exec api python manage.py seed_demo_lugares
```

The site is then at `http://127.0.0.1:8080` (on that machine only). Something in front has to add HTTPS:

- **Cloudflare Tunnel** (recommended): create a tunnel in Cloudflare Zero Trust, put its token in `TUNNEL_TOKEN` and start with `--profile tunel`. In the tunnel, point the public hostname at `http://web:8080`. No ports need opening.
- **Your own proxy** (nginx, Caddy, Nginx Proxy Manager...): forward to the site and send `X-Forwarded-For` and `X-Forwarded-Proto`.

!!! warning "The site is built with its configuration"
    `VITE_*` variables end up inside the JavaScript at build time. If you change `.env.demo`, run `up -d --build` again. A `.env.demo` from before the move to Vite (#80) still works: `REACT_APP_MAP_TILE_URL` and `REACT_APP_MAP_TILE_ATTRIBUTION` are used when the new `VITE_…` ones are missing or empty.

**Legal texts:** before opening the site to the public, fill in the owner's details in `.env.demo` (`VITE_LEGAL_TITULAR`, `VITE_LEGAL_NIF`, `VITE_LEGAL_DOMICILIO`, `VITE_LEGAL_CORREO`). They show on `/aviso-legal` and `/privacidad`; don't write them in the code or in an issue, because the repository is public.

### With real venues, without the demo

`seed_demo_lugares` creates 14 made-up venues. For a site with real venues, run these two commands instead, **once only**, on a newly created database:

```bash
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo exec api python manage.py loaddata provincias_y_ccaa.json
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo exec api python manage.py seed_catalogos
```

The first loads the autonomous communities and provinces; the second, the sports, ages and other lists. **Without provinces nobody can register a venue**, because the sign-up requires one. Facility services and event types start empty: add them in the admin, under *Catálogos*.

### Database

PostgreSQL 13 or later (`compose.demo.yaml` uses 15). Accent-insensitive search (#155) needs the `unaccent` extension, which ships with PostgreSQL. The migration creates it by itself when the API starts: it's a "trusted" extension, so it's enough for the app's user to own the database (or have the `CREATE` privilege on it); no superuser is needed. If the hosting offers managed PostgreSQL, check that it allows `unaccent`.

## Admin

`/admin/` only answers on the `DEMO_HOST_ADMIN` host (for example, an internal name with HTTPS). To create the user:

```bash
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo exec api python manage.py createsuperuser
```

**One account per person**: create one for each member of staff and don't share usernames or passwords. That way you know who made each change (the admin's «Histórico») and can remove one person's access. Anyone who doesn't need permission for everything can be *staff* without being a superuser.

### Two-factor authentication (2FA)

It's **mandatory** in `/admin/`, in development too (#68): the password and then a 6-digit code from an authenticator app (Google Authenticator, Aegis, 2FAS, Bitwarden…).

**Turning it on** (the first time you log in):

1. Log in to `/admin/` with your username and password.
2. Scan the QR code with the app, or type in the key shown below it.
3. Enter the 6-digit code the app shows.
4. Save the **10 recovery codes** in a password manager or on paper: they are shown only once. Each one lets you log in once without your phone.

Do it as soon as the account is created: until then, anyone who knows the password could enrol their own phone.

**Getting back in**:

| Situation | What to do |
|---|---|
| No phone, but you have recovery codes | Enter one instead of the app's code |
| Few codes left, or someone has seen them | At the top of the admin, «Códigos de respaldo» → create new ones (the old ones stop working) |
| New phone, or neither phone nor codes | Another superuser deletes that account's rows in the admin, under *Cuentas y acceso → Doble factor (2FA)*. Or, on the server, `python manage.py restablecer_2fa <username>` (inside the `api` container). It's set up again at the next login |
| Forgotten password | On the server, `python manage.py changepassword <username>` |

If you suspect someone got into an account, change its password too: that closes its open sessions.

### Attempt limit

After **5 wrong passwords** for the same username within 5 minutes (or 10 per minute from one IP), the login accepts none, not even the right one, until that time has passed. 2FA codes have the same limit per account. For this to work well in production:

- `DJANGO_CACHE_TABLE`: the counters live in the cache, which has to be shared when there are several processes.
- `DJANGO_NUM_PROXIES`: how many proxies sit in front of Django, so it counts by the visitor's IP and not the proxy's.

`compose.demo.yaml` already sets both.

## Backups

`scripts/copia.sh` saves two files with the same date in `copias/` (#52):

- `deporteca-<date>.dump`: the whole database.
- `deporteca-<date>.media.tar.gz`: the uploaded images (venue logos).

The scripts run on the server, from the repository folder, with the same `docker compose` options you started the app with. On Windows, use WSL or Git Bash.

```bash
scripts/copia.sh -p deporteca-demo -f compose.demo.yaml --env-file .env.demo   # production
scripts/copia.sh                                                               # development
```

When it finishes it deletes backups older than 14 days, only if the new one succeeded. Change that with `COPIAS_DIAS` (`0` = never delete), and the folder with `COPIAS_DIR`.

!!! warning "Keep them off the server too, and encrypted"
    If the server is lost, so are the backups on it. They contain personal data and the two-factor keys: don't commit them to the repository or send them by email. Keep `.env.demo` separately: it isn't in the backup and you need it to set the app up again.

### Automatic backup

Once there is a server, schedule it once a day with `cron` (`crontab -e`, as a user allowed to use Docker):

```cron
30 4 * * * cd /path/to/deporteca-app && scripts/copia.sh -p deporteca-demo -f compose.demo.yaml --env-file .env.demo >> copias/copia.log 2>&1
```

Create the folder first with `mkdir -p copias`. Then schedule sending `copias/` somewhere else (another server or cloud storage; `restic` and `rclone` encrypt) and check now and then that there is a backup from today. If the hosting already offers database backups, they work as a second copy.

### Rehearsing a restore

A backup that has never been restored can't be trusted. Do this once a month, and always before a big update:

```bash
scripts/restaurar.sh --probar copias/deporteca-<date>.dump -p deporteca-demo -f compose.demo.yaml --env-file .env.demo
```

It restores the backup into a separate database, shows how many venues, accounts and requests it holds, and deletes it. It doesn't stop the site or touch the current data.

### Restoring

```bash
scripts/restaurar.sh copias/deporteca-<date>.dump -p deporteca-demo -f compose.demo.yaml --env-file .env.demo
```

1. It asks you to type the database name (`deporteca`) to confirm.
2. It restores the backup into a new database. If that fails, the current data stays as it was.
3. It stops the API for a moment and swaps one database for the other. When it starts, the API applies any missing migrations.
4. It brings back the images from the backup. Images uploaded later aren't deleted.

Anything saved after the backup is no longer visible, but it isn't lost: the previous database is kept as `deporteca_anterior_<date>`. Once you have checked the site and the admin, delete it (using the name the script showed):

```bash
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo exec db dropdb -U deporteca deporteca_anterior_<date>
```

**On a new server**: copy `.env.demo`, start the app with the steps in [Getting it running](#getting-it-running) (without `seed_demo_lugares`) and restore.

On every pull request, the «Copias de seguridad» check makes a backup, deletes the data and restores it in a test environment.

## Without Google

Without `VITE_GOOGLE_MAPS_API_KEY`, the address field is plain text (the backend looks the address up with the provider from the next section). The demo works this way.

## Address search (geocoding)

Turning an address into a point on the map is always done by the backend, never the browser (except Google's autocomplete, if there is a key). By default it uses OpenStreetMap's **public Nominatim** (#47), free and with no key, but its [usage policy](https://operations.osmfoundation.org/policies/nominatim/) limits the whole app to one request per second and forbids autocomplete. Our form only searches when a button is pressed, so it's fine for the demo and testing; real use needs another option:

| Option | Cost | What to put in the backend `.env` |
|---|---|---|
| Public Nominatim | Free, with the limits above | `DEPORTECA_GEOCODER_USER_AGENT` with the app's name and a contact |
| Nominatim-compatible service (for example, LocationIQ) | Depends on the provider's plan | `DEPORTECA_GEOCODER_URL` and `DEPORTECA_GEOCODER_API_KEY` |
| Self-hosted Nominatim | The server (it needs plenty of memory and disk) | `DEPORTECA_GEOCODER_URL` |

- The service must have the same API as Nominatim: `<URL>/search?q=…&format=json`, with the key (if it needs one) in the `key` parameter. Write the URL without `/search`. A provider with a different API needs changes in `lugares/geocodificacion.py`.
- Before choosing, check its terms: limits, whether you may **store** the coordinates (the app saves them on each venue), attribution and where it processes the data.
- After changing the variables, recreate the API container (`up -d api`) and search for an address in the venue sign-up.
- With `compose.demo.yaml`, the variables go in `.env.demo` (they are commented out in `.env.demo.example`).

## Email

The app sends four kinds of email: the **notice to staff** for each sign-up and contact message, the **account codes** for managers (confirming the email, changing the password), the **security notice** when an account's password changes, and the **notice to the manager** when their venue appears on the site for the first time. With nothing configured they are printed to the console (`docker logs`) and reach nobody: without real email, managers can't finish signing up (#51).

You need an SMTP account (from the domain provider or a sending service). In the backend environment:

```ini
EMAIL_HOST=smtp.your-provider.com
EMAIL_PORT=587
EMAIL_USE_TLS=true
EMAIL_HOST_USER=username
EMAIL_HOST_PASSWORD=password
DEFAULT_FROM_EMAIL=Deporteca <avisos@your-domain.es>
ENTITY_REQUEST_NOTIFICATION_EMAILS=person1@your-domain.es,person2@your-domain.es
DJANGO_FRONTEND_URL=https://your-domain.es
```

- If the provider uses port 465, set `EMAIL_PORT=465`, `EMAIL_USE_TLS=false` and `EMAIL_USE_SSL=true`.
- If your `.env` comes from an earlier version, delete the `DJANGO_EMAIL_BACKEND=…console…` line: it takes precedence over `EMAIL_HOST`, so emails would stay in the console.
- The sender must be an address the provider allows. To keep emails out of spam, add the SPF and DKIM records the provider gives you to the domain's DNS, plus a DMARC one.
- With `compose.demo.yaml`, the variables go in `.env.demo` (they are commented out in `.env.demo.example`). `DJANGO_FRONTEND_URL` isn't needed: it comes from `DEMO_DOMINIO`. If the password contains `$` or `#`, put it in single quotes.

To test it, recreate the API container (`up -d api`) and, inside it:

```bash
python manage.py sendtestemail your-email@example.org
```

If something is wrong (password, port, sender), the error shows right there. Then register a test venue and check that the manager gets the code and staff get the notice. If the notice for a sign-up fails, the sign-up is still saved, it shows in the admin and the error is in `docker logs`.

## Checking it works

- `https://<domain>/api/salud/` returns `{"estado": "ok"}`.
- `https://<domain>/admin/` returns 404.
- The «Versión de demostración» notice shows at the top of the site (turn it off with `DEMO_AVISO=false`).
- The site can be installed (#54). It needs HTTPS. On Android (Chrome): ⋮ menu → *Install app* or *Add to Home screen*. On iPhone (Safari): *Share* → *Add to Home Screen*. In aeroplane mode, the app opens and says there is no connection.

After an update, anyone who already had the site open or installed may see the previous version once more: the new one appears when they reload or reopen it.
