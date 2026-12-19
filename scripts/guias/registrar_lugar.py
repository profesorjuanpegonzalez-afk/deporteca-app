"""Guía «Registrar un lugar»: un vídeo y una imagen por paso. Se lanza con scripts/guias/grabar.sh."""
import pathlib
import re
import subprocess
import time

from pelicula import VISTA, Pelicula
from playwright.sync_api import expect, sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parents[2]
WEB = 'http://localhost:8090'
CORREO = 'ana@example.org'
CLAVE = 'Guia-inventada-2026'
DIRECCION = {'address': 'Calle Inventada 12, Oviedo, Asturias, España', 'latitude': 43.3614, 'longitude': -5.8494}


def codigo_del_correo():
    """El código que la web ha «enviado»: en esta copia los correos salen en la consola."""
    for _ in range(40):
        registro = subprocess.run(
            ['docker', 'compose', '-p', 'deporteca-guias', '-f', 'scripts/guias/compose.yaml', 'logs', '--no-log-prefix', 'api'],
            cwd=RAIZ, capture_output=True, text=True, check=True).stdout
        codigos = re.findall(r'\b[A-Z0-9]{4}-[A-Z0-9]{4}\b', registro.split(f'To: {CORREO}')[-1]) if CORREO in registro else []
        if codigos:
            return codigos[-1]
        time.sleep(0.5)
    raise SystemExit('No ha llegado el código a la consola.')


with sync_playwright() as p:
    navegador = p.chromium.launch()
    contexto = navegador.new_context(viewport=VISTA, device_scale_factor=2, locale='es-ES', is_mobile=True, has_touch=True, service_workers='block')
    contexto.add_init_script("localStorage.setItem('deporteca-recorrido-visto', '1')")  # sin el recorrido encima
    # La dirección es inventada: no se pregunta al buscador de direcciones de verdad.
    contexto.route('**/api/address-suggestions/**', lambda ruta: ruta.fulfill(json=[DIRECCION]))
    pagina = contexto.new_page()
    boton = lambda nombre: pagina.get_by_role('button', name=nombre, exact=True)
    campo = lambda nombre: pagina.get_by_label(re.compile('^' + re.escape(nombre)))

    pagina.goto(WEB, wait_until='networkidle')
    peli = Pelicula(pagina, RAIZ / 'deporteca_frontend/public/ayuda')

    peli.foto(3)  # los controles del reproductor tapan el botón hasta que se esconden
    peli.tocar(pagina.get_by_role('main').get_by_role('link', name='Registrar entidad'))

    # Paso 1: la cuenta
    expect(pagina.get_by_text('Paso 1 de 3')).to_be_visible()
    pagina.wait_for_timeout(300)
    peli.foto(0.8)
    peli.escribir(campo('Correo'), CORREO)
    peli.escribir(campo('Contraseña'), CLAVE, trozo=6)
    peli.escribir(campo('Repite la contraseña'), CLAVE, trozo=6)
    peli.imagen('registrar-1-cuenta')
    peli.tocar(boton('Crear cuenta y seguir'))
    expect(campo('Código')).to_be_visible()
    pagina.wait_for_timeout(200)
    peli.foto(1)
    peli.escribir(campo('Código'), codigo_del_correo(), trozo=2)
    peli.imagen('registrar-2-codigo')
    peli.tocar(boton('Confirmar y seguir'))

    # Paso 2: el lugar
    expect(pagina.get_by_text('Paso 2 de 3')).to_be_visible()
    pagina.wait_for_timeout(300)
    peli.foto(0.8)
    peli.escribir(campo('Nombre del lugar'), 'Club Natación Río Claro', trozo=4)
    peli.escribir(campo('CIF / NIF'), 'G00000001', trozo=4)
    tipo = campo('Tipo de lugar')
    peli.acercar(tipo)
    tipo.select_option(label='Club / asociación')
    peli.foto(0.6)
    peli.escribir(campo('Persona de contacto'), 'Ana García', trozo=4)
    peli.tocar(pagina.locator('label', has_text='Natación'))
    peli.foto(0.6)
    peli.imagen('registrar-3-lugar')
    peli.tocar(boton('Siguiente'))

    # Paso 3: la dirección
    expect(pagina.get_by_text('Paso 3 de 3')).to_be_visible()
    pagina.wait_for_timeout(300)
    peli.foto(0.8)
    peli.escribir(campo('Dirección de las instalaciones'), 'Calle Inventada 12, Oviedo', trozo=4)
    peli.tocar(boton('Buscar'))
    direccion = boton(DIRECCION['address'])
    expect(direccion).to_be_visible()
    peli.foto(0.8)
    peli.imagen('registrar-4-direccion')
    peli.tocar(direccion)
    expect(pagina.get_by_text('Ubicación encontrada')).to_be_visible()
    expect(campo('Provincia').locator('option:checked')).to_have_text('Asturias')
    peli.foto(1)
    peli.tocar(boton('Terminar el alta'))

    # «Mi espacio»
    expect(pagina.get_by_text('Hemos recibido el alta')).to_be_visible()
    pagina.wait_for_load_state('networkidle')
    pagina.evaluate('scrollTo(0, 0)')
    peli.foto(2.5)
    peli.imagen('registrar-5-mi-espacio')
    peli.guardar('registrar')
    navegador.close()
