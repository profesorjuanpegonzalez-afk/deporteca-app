!!! info "Translation"
    This page is a translation of the [Spanish version](../), which is the source of truth. If they differ, the Spanish version is correct.

# Deporteca

Deporteca is a search engine for sports services in Spain: clubs, associations, gyms, pools and sports centres. The public searches by sport, location, sex, age category or competition type and sees the results on a map and in a list. Organisations register to appear in the search, and the administrators review and approve each one.

## Components

| Folder | What it is | Technology |
|---|---|---|
| `deporteca_frontend/` | Web app: public search and «Mi espacio» for venue managers | React 18 (Vite), Tailwind CSS, Leaflet |
| `deporteca_project/` | API, database and admin panel (`/admin/`) | Django 5.2, Django REST Framework, django-filter, PostgreSQL |
| `docs/` | This documentation | Zensical |

## Project status

The project is in development and has no production deployment yet. It runs locally with the backend at `http://127.0.0.1:8000` and the frontend at `http://localhost:3000`.

The search with its map, the manager accounts, the 3-step sign-up, the articles and the ranking are done. What is missing to open the pilot (domain, real email, legal texts, content…) and the decisions that can be changed are in [Handover](traspaso.md). Pending technical details are in [Known issues](problemas-conocidos.md).

The plan, with its phases and dates, is in the [GitHub milestones](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/milestones) (in Spanish).

## Where to start

- **I want to see everything the site does** → [What Deporteca can do](funcionalidades.md)
- **I want to approve venues, mark fees or publish articles** → [Staff manual](manual-administracion.md)
- **I want to know what is left to decide and do** → [Handover](traspaso.md)
- **I want to run the project on my machine** → [Getting started](puesta-en-marcha.md)
- **I want to understand how it works** → [Architecture](arquitectura.md)
- **I want to know what data is stored** → [Data model](modelo-de-datos.md)
- **I want to understand how an organisation gets listed** → [Entity lifecycle](ciclo-de-vida-entidad.md)
- **I want to call the API** → [API](api.md)
