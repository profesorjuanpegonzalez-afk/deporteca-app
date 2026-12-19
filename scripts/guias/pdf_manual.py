"""El manual de administración en PDF, en español e inglés, para enviarlo o imprimirlo.

Primero compila la documentación (docs/es/documentacion.md). Después, desde la raíz del repositorio:
    .venv-guias/bin/python scripts/guias/pdf_manual.py
Deja los archivos en docs/site/pdf/, que no se sube al repositorio: se hacen de nuevo cuando hacen falta.
"""
import datetime
import pathlib

from playwright.sync_api import sync_playwright

SITIO = pathlib.Path(__file__).resolve().parents[2] / 'docs/site'
PAGINAS = {
    'manual-de-administracion.pdf': ('manual-administracion', 'Deporteca · Manual de administración', 'Versión del'),
    'staff-manual.pdf': ('en/manual-administracion', 'Deporteca · Staff manual', 'Version of'),
}
ESTILO = """
  @page { size: A4; margin: 20mm 18mm 18mm; }
  html { background: #fff; color-scheme: light; }
  body { background: #fff; color: #1f2937; font: 11pt/1.5 'Noto Sans', 'Segoe UI', Arial, sans-serif; margin: 0; }
  h1 { font-size: 24pt; color: #1e3a8a; margin: 0 0 4mm; }
  h2 { font-size: 16pt; color: #1e3a8a; margin: 9mm 0 3mm; border-bottom: 1px solid #cbd5e1; padding-bottom: 1mm; }
  h3 { font-size: 12.5pt; margin: 6mm 0 2mm; }
  h1, h2, h3 { break-after: avoid; }
  li, tr, img { break-inside: avoid; }
  li { margin: 1.2mm 0; }
  li > p { margin: 1mm 0; }
  img { display: block; max-width: 100%; max-height: 110mm; border: 1px solid #cbd5e1; border-radius: 4px; margin: 3mm 0; }
  table { border-collapse: collapse; width: 100%; font-size: 10pt; }
  th, td { border: 1px solid #cbd5e1; padding: 2mm; text-align: left; vertical-align: top; }
  th { background: #eff6ff; }
  a { color: #1d4ed8; text-decoration: none; }
  code { background: #f1f5f9; padding: 0 1mm; border-radius: 2px; }
"""
# Solo el texto de la página, sin menús. Los enlaces a otras páginas no llevarían a ningún sitio desde el PDF.
LIMPIAR = """estilo => {
  const texto = document.querySelector('article');
  texto.querySelectorAll('.headerlink, .admonition, .md-content__button, script, style').forEach(e => e.remove());
  texto.querySelectorAll('a[href]').forEach(a => {
    if (a.getAttribute('href').startsWith('#') || a.protocol.startsWith('http')) return;
    a.replaceWith(...a.childNodes);
  });
  document.querySelectorAll('link[rel=stylesheet], style').forEach(e => e.remove());
  for (const e of [document.documentElement, document.body]) [...e.attributes].forEach(a => a.name !== 'lang' && e.removeAttribute(a.name));
  document.body.replaceChildren(texto);
  const hoja = document.createElement('style'); hoja.textContent = estilo; document.head.append(hoja);
  return Promise.all([...document.images].map(i => { i.loading = 'eager'; return i.decode(); }));
}"""
PIE = ('<div style="font:8px sans-serif;color:#64748b;width:100%;padding:0 18mm;display:flex;justify-content:space-between">'
       '<span>{}</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')

(SITIO / 'pdf').mkdir(exist_ok=True)
with sync_playwright() as p:
    navegador = p.chromium.launch()
    for archivo, (carpeta, titulo, version) in PAGINAS.items():
        pagina = navegador.new_page(color_scheme='light')
        pagina.goto((SITIO / carpeta / 'index.html').as_uri(), wait_until='load')
        pagina.evaluate(LIMPIAR, ESTILO)
        hoy = datetime.date.today().strftime('%d/%m/%Y')
        destino = SITIO / 'pdf' / archivo
        pagina.pdf(path=destino, prefer_css_page_size=True, print_background=True, display_header_footer=True, outline=True, tagged=True,
                   header_template='<span></span>', footer_template=PIE.format(f'{titulo} · {version} {hoy}'))
        print(destino.relative_to(SITIO.parents[1]), destino.stat().st_size // 1024, 'kB')
    navegador.close()
