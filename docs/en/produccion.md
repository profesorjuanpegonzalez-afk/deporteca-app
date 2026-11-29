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
- Per-IP rate limits: public forms (entity sign-up, suggestions) **10 per hour**, address suggestions 30 per minute, everything else 300 per minute. Change them with `DJANGO_THROTTLE_FORMULARIOS`, `DJANGO_THROTTLE_DIRECCIONES` and `DJANGO_THROTTLE_ANON`.
- Errors are logged to `docker logs` and never shown to visitors.
- Separate networks: the database has no internet access; only the API goes out (for Nominatim).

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
    `REACT_APP_*` variables end up inside the JavaScript at build time. If you change `.env.demo`, run `up -d --build` again.

## Admin

`/admin/` only answers on the `DEMO_HOST_ADMIN` host (for example, an internal name with HTTPS). To create the user:

```bash
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo exec api python manage.py createsuperuser
```

## Without Firebase or Google

If the `REACT_APP_FIREBASE_*` and `REACT_APP_GOOGLE_MAPS_API_KEY` keys aren't set, the site works with Django alone: it doesn't sign in to Firebase anonymously, and the address field is plain text (the backend looks the address up with Nominatim). The demo works this way.

## Checking it works

- `https://<domain>/api/salud/` returns `{"estado": "ok"}`.
- `https://<domain>/admin/` returns 404.
- The «Versión de demostración» notice shows at the top of the site (turn it off with `DEMO_AVISO=false`).
