# AGENTS.md

Instructions for AI coding agents (GitHub Copilot and others) working in this repository. Read this file before making any change. Full project documentation lives in `docs/es/` (Spanish, source of truth) and `docs/en/` (English mirror).

## Communication

- Reply in the language the user writes in (usually Spanish).
- Code comments, UI text, docs and commit messages follow the language rules below, not the chat language.
- Before a non-trivial change (several files, new dependency, model change, anything touching auth or data), explain the plan and wait for confirmation.
- Never claim something works without running the relevant check (see [Commands](#commands)).
- The person you're helping may not be a developer. Explain each git and terminal step in plain words before running it, and say what it does.

## Planning and workflow

Human-readable version: [`CONTRIBUTING.md`](CONTRIBUTING.md). Follow it; the rules below are the agent's checklist.

- **The plan lives in GitHub issues and milestones**, not in chat or loose documents. Milestones are the pilot phases with due dates (Fase 1 → Fase 4, pilot on 2027-01-15; "Después del piloto" comes after). Read the issue before changing code.
- **No issue, no work.** If the request doesn't match an open issue, say so and offer to draft one (Spanish, sections `## Objetivo`, `## Hecho cuando` checklist, `## Notas`). If it belongs to a later milestone than the current one, say so and ask before starting.
- **Issues state technical defaults** (Django only, Django accounts, approved = visible, paid = verified, registration creates an inactive place). Follow them; don't reopen them. Only the owner can overrule one.
- **Stick to the issue's "Hecho cuando" list.** Don't fix unrelated things in the same change; propose a new issue instead.
- **Ownership:** only work on issues assigned to the person you're helping. Issues labelled `seguridad` or `backend`, and any change to models, migrations, permissions, auth, `settings.py` or dependencies, are maintainer territory: if the owner asks for one, explain that and suggest asking the maintainer in the issue instead.
- **One issue → one branch → one pull request:**
    1. Start from an up-to-date `main` (`git checkout main && git pull`).
    2. Branch `type/number-short-description`, e.g. `feat/59-como-llegar`.
    3. Make the change, run the checks for every part touched (see [Commands](#commands)).
    4. Commit with a type prefix (see [Git](#git)), push the branch.
    5. Open a PR using `.github/pull_request_template.md`: what changes, how to test, checks run, and `Closes #N`.
    6. Never merge your own PR; the other person reviews. Address review comments on the same branch.
- Example of a complete PR: #61.

## Project overview

Deporteca is a sports-services finder for Spain (clubs, gyms, pools, sports centres) with a map, filters, organisation sign-up and admin approval.

| Path | What | Stack |
|---|---|---|
| `deporteca_project/` | Backend API + Django admin | Django 5.2, DRF, django-filter, PostgreSQL |
| `deporteca_project/lugares/` | The only Django app: models, views, serializers, filters, signals, admin | |
| `deporteca_frontend/` | Web app | React 18 (Vite), Tailwind, Leaflet |
| `docs/` | Documentation site | Zensical (`docs/zensical.toml` = ES, `docs/zensical.en.toml` = EN) |

Key concepts (details in `docs/es/ciclo-de-vida-entidad.md`):

- `Lugar` is a venue. It only appears in public search when `puede_publicar_contenido` is true: approved + CIF + active subscription + no documentation required.
- `OfertaDeportiva` = sport × sex × age category × competition type × service type, per venue.
- `Contacto` is an organisation sign-up request, converted into a `Lugar` from the Django admin.
- **Django is the only backend.** The web app no longer uses Firebase (#12), and the old Firestore scripts were removed (#15). Don't add Firebase code back.

## Commands

Backend (from `deporteca_project/`, with `.venv` active):

```bash
pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test lugares.tests
ruff check .
python manage.py runserver
```

With Docker (`compose.yaml` at the repo root), run backend commands as `docker compose exec api python manage.py …` and frontend ones as `docker compose exec web npm …`.

Frontend (from `deporteca_frontend/`):

```bash
npm ci
npm run lint
npm run build
npm start
```

Docs (from `docs/`), always Spanish first:

```bash
zensical build && zensical build -f zensical.en.toml
```

Run the checks for every part you touched before saying a change is done. GitHub Actions runs the same checks on every PR and on `main` (`.github/workflows/comprobaciones.yml`); keep that file in sync when a check changes.

## Running the app locally

Full guide: `docs/es/puesta-en-marcha.md`. Short version, in this order:

1. **Database:** `docker start deporteca-pg` (Docker) or make sure the local PostgreSQL service is running.
2. **Backend:** activate `.venv`, `python manage.py migrate`, `python manage.py runserver` → `http://127.0.0.1:8000/api/` (the root `/` is a normal 404).
3. **Frontend:** `npm start` → `http://localhost:3000`.

Things that have caused confusion before:

- Both `.env` files must exist (copy from `.env.example`). Without `DJANGO_SECRET_KEY` Django refuses to start.
- After changing the frontend `.env`: with Docker, recreate the container (`docker compose up -d web`); without it, restart `npm start` if the change doesn't show.
- After changing `package.json` with Docker: `docker compose up -d --build -V web` (without `-V` the old `node_modules` volume is reused).
- To use the dev app from another machine, use an SSH tunnel for ports 3000 **and** 8000 and open `localhost:3000`.
- `VITE_BACKEND_API_BASE` is the API URL as seen from the **browser**, and that origin must be in `DJANGO_CORS_ALLOWED_ORIGINS`.
- The search error message always says `127.0.0.1:8000`, whatever the real URL is.

## Hard rules

### Secrets and configuration

- **Never hardcode secrets, keys, passwords or hostnames.** Backend config comes from env vars read in `settings.py`. Frontend config comes from `VITE_*` vars.
- When adding a config value, add it to the matching `.env.example` with a comment, and to the env-var table in `docs/es/puesta-en-marcha.md` (+ EN mirror).
- Never commit `.env`, `venv/`/`.venv/`, `node_modules/`, `__pycache__/`, `build/`, `docs/site/`, Firebase service-account JSON files or `.docx` working documents. They are in `.gitignore`; don't force-add them.
- `VITE_*` values are public (bundled into the browser JS). Never put a real secret there.

### Backend

- The API is closed by default (`IsAdminUser`, session auth only, set in `settings.py`). Public routes must declare `permission_classes = [AllowAny]` explicitly. Don't add `AllowAny` write endpoints except narrow public forms. Venues are created, edited and deleted in the Django admin, not through `/api/lugares/` (read-only).
- Business rules belong in the model (`models.py`: `save()`, `clean()`, properties), not in views or the frontend.
- Changing a model requires a migration in the same change: `python manage.py makemigrations lugares`. Never edit an applied migration.
- Don't return raw exception text to clients in new code.
- Ruff config is in `deporteca_project/pyproject.toml`; code must pass `ruff check .`.

### Frontend

- The backend URL comes from `src/config.js` (`import { backendApiBase } from './config'`), which reads `VITE_BACKEND_API_BASE`. Don't read the variable or hardcode `http://127.0.0.1:8000` anywhere else.
- **Don't bring Firebase back.** New features go through the Django API (#12).
- Admin-only UI is not a security boundary. Anything sensitive must be enforced by the backend.
- `npm run lint` fails on warnings too; `npm run build` doesn't run ESLint, so run both. Files with JSX must end in `.jsx`.

### Language and style

- Code identifiers, models, fields, comments and UI text are in **Spanish**, matching the existing code (`Lugar`, `ofertas_deportivas`, `puede_publicar_contenido`).
- Follow the style of the surrounding code; don't reformat files you aren't otherwise changing.

### Documentation

- **Spanish (`docs/es/`) is the source of truth.** Edit it first, then mirror the same change in `docs/en/` (same file name) **in the same change**. English pages keep their "Translation" notice at the top.
- New page → add it to `nav` in both `docs/zensical.toml` and `docs/zensical.en.toml`.
- When you fix something listed in `docs/es/problemas-conocidos.md`, remove it there (and in EN) in the same change.
- Update the relevant docs page whenever you change behaviour, the API, models or configuration.
- If a change adds, removes or alters something a visitor, manager or staff member can do, update `docs/es/funcionalidades.md` (+ EN) in the same change, including its list of what the site doesn't do yet. Keep that page in plain language, without technical terms.
- Any change to setup, dependencies, env vars or how the app is started must update `docs/es/puesta-en-marcha.md` (+ EN), including the "Volver a arrancar el entorno" and "Si algo falla" sections, and the short version in [Running the app locally](#running-the-app-locally).

### Git

- Small, focused commits with a prefix: `feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`, `ci:`. The message explains **why**, not only what.
- Work on a branch and open a pull request (see [Planning and workflow](#planning-and-workflow)). Don't push directly to `main` and never force-push `main`.
- Never commit generated or local files (see the secrets section).

## Skills (planned)

Task-specific skills (for example "add an API endpoint", "add a docs page", "release") will be added as Agent Skills. Until then, this file is the single source of agent rules. When adding skills, keep the always-on rules here and put step-by-step procedures in the skill.
