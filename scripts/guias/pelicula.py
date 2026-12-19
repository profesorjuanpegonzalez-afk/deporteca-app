"""Graba una web, fotograma a fotograma, para hacer vídeos cortos y nítidos.

Cada fotograma es una captura al doble de resolución. La grabación propia de Playwright sale borrosa
y solo en WebM, que no funciona en todos los iPhone; aquí sale un MP4 (H.264).
"""
import io
import pathlib
import subprocess

import imageio_ffmpeg
from PIL import Image

FPS = 10
VISTA = {'width': 390, 'height': 700}
MARCA = """([x, y]) => { const m = document.createElement('div'); m.id = 'marca-toque';
  m.style.cssText = `position:fixed;left:${x - 22}px;top:${y - 22}px;width:44px;height:44px;border-radius:50%;`
    + 'background:rgba(234,88,12,.35);border:3px solid rgb(234,88,12);z-index:99999;pointer-events:none';
  document.body.append(m); }"""


class Pelicula:
    def __init__(self, pagina, destino):
        self.pagina = pagina
        self.destino = pathlib.Path(destino)
        self.destino.mkdir(parents=True, exist_ok=True)
        self.fotogramas = []  # [png, veces]

    def foto(self, segundos=0.1):
        """La pantalla de ahora, durante `segundos`."""
        self.fotogramas.append([self.pagina.screenshot(), max(1, round(segundos * FPS))])

    def imagen(self, nombre):
        """Además del vídeo, guarda la pantalla como imagen suelta."""
        captura = Image.open(io.BytesIO(self.pagina.screenshot())).convert('RGB')
        captura.save(self.destino / f'{nombre}.webp', quality=80, method=6)

    def acercar(self, elemento):
        """Baja o sube poco a poco hasta dejar el elemento a media altura."""
        salto = elemento.evaluate('e => { const r = e.getBoundingClientRect(); return r.top + r.height / 2 - innerHeight * .45; }')
        inicio = self.pagina.evaluate('scrollY')
        maximo = self.pagina.evaluate('document.documentElement.scrollHeight - innerHeight')
        fin = min(max(inicio + salto, 0), maximo)
        if abs(fin - inicio) < 60:
            return
        for parte in (0.1, 0.35, 0.65, 0.9, 1):
            self.pagina.evaluate('y => scrollTo({top: y, behavior: "instant"})', inicio + (fin - inicio) * parte)
            self.foto()

    def tocar(self, elemento):
        """Enseña dónde se pulsa, y pulsa."""
        self.acercar(elemento)
        caja = elemento.bounding_box()
        self.pagina.evaluate(MARCA, [caja['x'] + caja['width'] / 2, caja['y'] + caja['height'] / 2])
        self.foto(0.5)
        self.pagina.evaluate('document.getElementById("marca-toque").remove()')
        elemento.click()

    def escribir(self, elemento, texto, trozo=3):
        self.acercar(elemento)
        elemento.focus()
        for i in range(0, len(texto), trozo):
            self.pagina.keyboard.insert_text(texto[i:i + trozo])
            self.foto()
        self.foto(0.3)

    def guardar(self, nombre):
        ancho, alto = (VISTA[lado] * 2 for lado in ('width', 'height'))
        video = self.destino / f'{nombre}.mp4'
        proceso = subprocess.Popen([
            imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-loglevel', 'error',
            '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'png', '-i', '-',
            '-vf', f'scale={ancho}:{alto}', '-c:v', 'libx264', '-preset', 'veryslow', '-tune', 'animation',
            '-crf', '27', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-map_metadata', '-1', str(video),
        ], stdin=subprocess.PIPE)
        for png, veces in self.fotogramas:
            for _ in range(veces):
                proceso.stdin.write(png)
        proceso.stdin.close()
        if proceso.wait():
            raise SystemExit('ffmpeg ha fallado')
        segundos = sum(veces for _, veces in self.fotogramas) / FPS
        print(f'{video.name}: {segundos:.0f} s, {video.stat().st_size // 1024} kB')
