# Sobre esta documentación

La documentación se genera con [Zensical](https://zensical.org/) y existe en dos idiomas:

| Contenido | Configuración | Idioma | Papel |
|---|---|---|---|
| `docs/es/` | `docs/zensical.toml` | Español | **Fuente de verdad** |
| `docs/en/` | `docs/zensical.en.toml` | Inglés | Espejo de la versión española |

## Regla de mantenimiento

1. **Siempre se edita primero el español** (`docs/es/`).
2. En el **mismo cambio**, se replica en inglés (`docs/en/`) el mismo contenido, en el archivo con el **mismo nombre**.
3. Si las dos versiones no coinciden, la española es la correcta.
4. Cada página en inglés empieza con un aviso que indica que es una traducción.

Los nombres de archivo son iguales en los dos idiomas (en español) para que sea fácil ver qué página corresponde a cuál.

## Compilar y previsualizar

Todos los comandos se ejecutan desde la carpeta `docs/`:

```bash
pip install zensical          # o: pipx install zensical
cd docs

# Previsualización con recarga automática
# (puerto 8001 para no chocar con Django en el 8000)
zensical serve -a localhost:8001
zensical serve -f zensical.en.toml -a localhost:8002

# Compilación completa: SIEMPRE primero español y después inglés
zensical build
zensical build -f zensical.en.toml
```

El resultado queda en `docs/site/` (español en la raíz, inglés en `docs/site/en/`). Esa carpeta está en `.gitignore`.

!!! warning "El orden importa"
    La compilación en español vacía `docs/site/`, incluida la carpeta `en/`. Si compilas el español después del inglés, la versión inglesa desaparece.

## Publicación en GitHub Pages

El workflow **Publicar documentación** (`.github/workflows/documentacion.yml`) compila los dos idiomas y los publica cada vez que cambia `docs/` en `main`:

- Español: `https://profesorjuanpegonzalez-afk.github.io/deporteca-app/`
- Inglés: `https://profesorjuanpegonzalez-afk.github.io/deporteca-app/en/`

Para que funcione hay que activar GitHub Pages una vez. Solo puede hacerlo el administrador del repositorio:

1. En GitHub, abre *Settings → Pages* y elige **Source: GitHub Actions**.
2. En la pestaña **Actions**, abre *Publicar documentación* y pulsa *Run workflow* sobre `main`.

Mientras no esté activado, esas direcciones no existen: el workflow compila, deja un aviso y no publica nada.

Cuando las dos direcciones se abran, cambia el enlace al manual que hay en el inicio del admin (`deporteca_project/templates/admin/index.html`): ahora lleva a GitHub, y en la web publicada se lee mejor.

Si cambia la dirección (otro nombre de repositorio o un dominio propio), actualiza `site_url` en `docs/zensical.toml` y `docs/zensical.en.toml`.

## Añadir una página

1. Crea `docs/es/mi-pagina.md` y añádela a `nav` en `docs/zensical.toml`.
2. Crea `docs/en/mi-pagina.md` con la traducción y el aviso de traducción, y añádela a `nav` en `docs/zensical.en.toml`.

Los diagramas se escriben en [Mermaid](https://mermaid.js.org/) dentro de bloques ` ```mermaid `.

Las imágenes del [manual de administración](manual-administracion.md) están **duplicadas** en `es/images/manual/` y `en/images/manual/`, porque cada sitio solo ve su carpeta: si cambias una, cambia también la otra. Usa solo lugares y personas inventados, sin códigos QR ni códigos de respaldo.

El manual se lee también en GitHub, donde los recuadros `!!!` no se ven bien y los enlaces a títulos con tildes no coinciden con los de esta web. En la versión española, evita los dos.

## Vídeos e imágenes de la página «Ayuda»

La página `/ayuda` de la web enseña algunas tareas con un vídeo corto y con imágenes. Los hace un programa, con datos inventados y en una copia desechable de la web, así que no hay que grabar nada a mano. Cuando cambie una pantalla que sale en ellos, vuelve a hacerlos desde la raíz del repositorio (hace falta Docker):

```bash
python3 -m venv .venv-guias                                        # solo la primera vez
.venv-guias/bin/pip install -r scripts/guias/requirements.txt      # solo la primera vez
.venv-guias/bin/playwright install chromium-headless-shell         # solo la primera vez
PYTHON=.venv-guias/bin/python scripts/guias/grabar.sh
```

Los archivos quedan en `deporteca_frontend/public/ayuda/`. Míralos antes de subirlos. Lo que enseña un vídeo tiene que estar también escrito en la página.

## El manual en PDF

Para enviar o imprimir el [manual de administración](manual-administracion.md), compila los dos idiomas y ejecuta, desde la raíz del repositorio y con la misma preparación de arriba:

```bash
.venv-guias/bin/python scripts/guias/pdf_manual.py
```

Deja un PDF por idioma en `docs/site/pdf/`. No se suben al repositorio: se hacen de nuevo cuando hacen falta.

## Tema

El tema es oscuro por defecto, con un botón (arriba a la derecha) para cambiar a claro. La elección se guarda en el navegador y se comparte entre los dos idiomas. Los archivos `stylesheets/theme-toggle.css` y `javascripts/theme-toggle.js` están **duplicados** en `es/` y `en/` (cada sitio solo ve su carpeta): si cambias uno, cambia también el otro. Solo difieren en los textos del botón.
