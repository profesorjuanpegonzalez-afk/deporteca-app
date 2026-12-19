!!! info "Translation"
    This page is a translation of the [Spanish version](../documentacion/), which is the source of truth. If they differ, the Spanish version is correct.

# About these docs

The documentation is generated with [Zensical](https://zensical.org/) and exists in two languages:

| Content | Config | Language | Role |
|---|---|---|---|
| `docs/es/` | `docs/zensical.toml` | Spanish | **Source of truth** |
| `docs/en/` | `docs/zensical.en.toml` | English | Mirror of the Spanish version |

## Maintenance rule

1. **Always edit the Spanish version first** (`docs/es/`).
2. In the **same change**, mirror the same content in English (`docs/en/`), in the file with the **same name**.
3. If the two versions disagree, the Spanish one is correct.
4. Every English page starts with a notice saying it is a translation.

File names are the same in both languages (in Spanish) so it's easy to see which page matches which.

## Build and preview

Run every command from the `docs/` folder:

```bash
pip install zensical          # or: pipx install zensical
cd docs

# Live-reloading preview
# (port 8001 so it doesn't clash with Django on 8000)
zensical serve -a localhost:8001
zensical serve -f zensical.en.toml -a localhost:8002

# Full build: ALWAYS Spanish first, then English
zensical build
zensical build -f zensical.en.toml
```

The output goes to `docs/site/` (Spanish at the root, English in `docs/site/en/`). That folder is in `.gitignore`.

!!! warning "Order matters"
    The Spanish build empties `docs/site/`, including the `en/` folder. If you build Spanish after English, the English version disappears.

## Publishing to GitHub Pages

The **Publicar documentación** workflow (`.github/workflows/documentacion.yml`) builds both languages and publishes them whenever `docs/` changes on `main`:

- Spanish: `https://profesorjuanpegonzalez-afk.github.io/deporteca-app/`
- English: `https://profesorjuanpegonzalez-afk.github.io/deporteca-app/en/`

GitHub Pages has to be enabled once for this to work. Only the repository administrator can do it:

1. On GitHub, open *Settings → Pages* and choose **Source: GitHub Actions**.
2. In the **Actions** tab, open *Publicar documentación* and click *Run workflow* on `main`.

Until it is enabled, those addresses don't exist: the workflow builds, leaves a notice and publishes nothing.

Once both addresses open, change the link to the manual on the admin's start page (`deporteca_project/templates/admin/index.html`): it now leads to GitHub, and the manual reads better on the published site.

If the address changes (another repository name or a custom domain), update `site_url` in `docs/zensical.toml` and `docs/zensical.en.toml`.

## Adding a page

1. Create `docs/es/my-page.md` and add it to `nav` in `docs/zensical.toml`.
2. Create `docs/en/my-page.md` with the translation and the translation notice, and add it to `nav` in `docs/zensical.en.toml`.

Diagrams are written in [Mermaid](https://mermaid.js.org/) inside ` ```mermaid ` blocks.

The pictures in the [staff manual](manual-administracion.md) are **duplicated** in `es/images/manual/` and `en/images/manual/`, because each site only sees its own folder: if you change one, change the other too. Only use made-up venues and people, with no QR codes or backup codes.

The manual is also read on GitHub, where `!!!` boxes don't display well and links to headings with accents don't match the ones on this site. Avoid both in the Spanish version.

## Videos and pictures on the «Ayuda» page

The site's `/ayuda` page shows some tasks with a short video and with pictures. A program makes them, with made-up data and on a disposable copy of the site, so nothing has to be recorded by hand. When a screen that appears in them changes, make them again from the repository root (Docker is needed):

```bash
python3 -m venv .venv-guias                                        # first time only
.venv-guias/bin/pip install -r scripts/guias/requirements.txt      # first time only
.venv-guias/bin/playwright install chromium-headless-shell         # first time only
PYTHON=.venv-guias/bin/python scripts/guias/grabar.sh
```

The files end up in `deporteca_frontend/public/ayuda/`. Look at them before committing. Whatever a video shows must also be written on the page.

## The manual as a PDF

To send or print the [staff manual](manual-administracion.md), build both languages and run this from the repository root, with the same set-up as above:

```bash
.venv-guias/bin/python scripts/guias/pdf_manual.py
```

It leaves one PDF per language in `docs/site/pdf/`. They aren't committed: make them again when they are needed.

## Theme

The theme is dark by default, with a button (top right) to switch to light. The choice is stored in the browser and shared between both languages. `stylesheets/theme-toggle.css` and `javascripts/theme-toggle.js` are **duplicated** in `es/` and `en/` (each site only sees its own folder): if you change one, change the other too. They only differ in the button labels.
