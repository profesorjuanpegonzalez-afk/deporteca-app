"""Carga de lugares desde una hoja de cálculo (#64): leer el archivo, revisar cada fila y crearlos.

Las páginas del admin están en carga_admin.py. Aquí no se guarda nada hasta `crear_lugares`.
"""
import csv
import difflib
import io
import re
import unicodedata
import zipfile
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.worksheet.datavalidation import DataValidation

from .models import TIPO_LUGAR_CHOICES, Deporte, Lugar, OfertaDeportiva, Provincia
from .situacion_admin import aplicar_aprobacion

MAX_FILAS = 300
MAX_BYTES = 2 * 1024 * 1024
MAX_BYTES_DESCOMPRIMIDO = 50 * 1024 * 1024  # un .xlsx es un zip: que uno pequeño no llene la memoria
MAX_COLUMNAS = 60
CANDADO = 640064  # número cualquiera, solo para esta carga

# clave → (título en la plantilla, obligatoria, otros títulos que también valen)
COLUMNAS = {
    'nombre': ('Nombre', True, ('entidad', 'club', 'nombre del lugar')),
    'tipo': ('Tipo de lugar', True, ('tipo',)),
    'direccion': ('Dirección', True, ('direccion completa', 'domicilio')),
    'provincia': ('Provincia', True, ()),
    'cif': ('CIF / NIF', False, ('cif', 'nif', 'cif/nif')),
    'deportes': ('Deportes', False, ('deporte',)),
    'telefono': ('Teléfono', False, ('tel', 'telefono de contacto', 'movil')),
    'email': ('Correo', False, ('email', 'e-mail', 'correo electronico')),
    'web': ('Página web', False, ('web', 'sitio web')),
    'instagram_link': ('Instagram', False, ('enlace a instagram',)),
    'x_link': ('X (Twitter)', False, ('x', 'twitter', 'enlace a x (twitter)')),
    'descripcion': ('Descripción', False, ()),
    'accesible': ('Accesible', False, ('instalaciones accesibles',)),
    'latitud': ('Latitud', False, ('lat',)),
    'longitud': ('Longitud', False, ('lon', 'lng')),
}
OBLIGATORIAS = [clave for clave, (_, obligatoria, _) in COLUMNAS.items() if obligatoria]

OTROS_TIPOS = {
    'club': 'club_asociacion', 'club deportivo': 'club_asociacion', 'asociacion': 'club_asociacion',
    'club/asociacion': 'club_asociacion', 'polideportivo': 'centro', 'centro': 'centro', 'otros': 'otro',
}
# Nombres habituales que no coinciden con los del catálogo.
OTRAS_PROVINCIAS = {
    'la coruna': 'a coruna', 'coruna': 'a coruna', 'vizcaya': 'bizkaia', 'guipuzcoa': 'gipuzkoa',
    'gerona': 'girona', 'lerida': 'lleida', 'orense': 'ourense', 'baleares': 'illes balears',
    'islas baleares': 'illes balears', 'tenerife': 'santa cruz de tenerife',
}


class ArchivoNoValido(Exception):
    """El archivo entero no se puede usar. El mensaje es para quien lo sube."""


@dataclass
class Fila:
    numero: int  # el de la hoja de cálculo, para encontrarla
    nombre: str
    lugar: Lugar | None = None
    deportes: list = field(default_factory=list)
    errores: list = field(default_factory=list)
    avisos: list = field(default_factory=list)
    repetido: bool = False

    @property
    def se_carga(self):
        return not self.errores and not self.repetido

    @property
    def que_falta(self):
        """Por qué no saldrá en la web después de cargarlo; vacío si saldrá."""
        return "; ".join(self.lugar.motivos_no_visible) if self.se_carga else ""


def normalizar(texto):
    """Sin tildes, mayúsculas ni espacios de más: para comparar lo que escribe la gente."""
    sin_tildes = ''.join(c for c in unicodedata.normalize('NFKD', str(texto)) if not unicodedata.combining(c))
    return re.sub(r'\s*/\s*', '/', ' '.join(sin_tildes.lower().split()))


def _texto(valor):
    if valor is None:
        return ''
    if isinstance(valor, bool):
        return 'sí' if valor else 'no'
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)  # Excel guarda los teléfonos como 912345678.0
    # PostgreSQL no admite el carácter nulo.
    return str(valor).replace('\x00', '').strip()


# --- Leer el archivo ---

def _filas_xlsx(contenido):
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as comprimido:
            if sum(parte.file_size for parte in comprimido.infolist()) > MAX_BYTES_DESCOMPRIMIDO:
                raise ArchivoNoValido("El archivo es demasiado grande.")
        libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
        hoja = libro.worksheets[0]
        hoja.reset_dimensions()  # algunos programas guardan mal el tamaño de la hoja
        for fila in hoja.iter_rows(max_col=MAX_COLUMNAS, values_only=True):
            yield [_texto(valor) for valor in fila]
    except ArchivoNoValido:
        raise
    except Exception as error:  # openpyxl lanza errores muy distintos con un archivo dañado
        raise ArchivoNoValido(
            "No se ha podido leer el archivo. Ábrelo en tu programa de hojas de cálculo y guárdalo otra vez "
            "como .xlsx."
        ) from error


def _filas_csv(contenido):
    try:
        texto = contenido.decode('utf-8-sig')
    except UnicodeDecodeError:
        texto = contenido.decode('cp1252', errors='replace')  # Excel en Windows
    # El separador que más sale en la primera línea con texto (Excel en español usa «;»).
    primera = next((linea for linea in texto.splitlines() if linea.strip()), '')
    separador = max(';,\t', key=primera.count)
    try:
        for fila in csv.reader(io.StringIO(texto, newline=''), delimiter=separador):
            yield [_texto(valor) for valor in fila[:MAX_COLUMNAS]]
    except csv.Error as error:
        raise ArchivoNoValido("No se ha podido leer el archivo CSV. Prueba a guardarlo como .xlsx.") from error


def _columnas_por_titulo():
    titulos = {}
    for clave, (titulo, _, otros) in COLUMNAS.items():
        for texto in (titulo, *otros):
            titulos[normalizar(texto)] = clave
    return titulos


def leer_archivo(nombre, contenido):
    """Devuelve ([{'numero': 2, 'datos': {clave: texto}}…], [títulos de columnas que no se usan])."""
    if len(contenido) > MAX_BYTES:
        raise ArchivoNoValido("El archivo es demasiado grande: como máximo, 2 MB.")
    extension = nombre.lower().rsplit('.', 1)[-1]
    if extension == 'xlsx':
        filas = _filas_xlsx(contenido)
    elif extension == 'csv':
        filas = _filas_csv(contenido)
    else:
        raise ArchivoNoValido("El archivo tiene que ser .xlsx o .csv.")

    titulos = _columnas_por_titulo()
    columnas, sin_usar, resultado = None, [], []
    for numero, valores in enumerate(filas, start=1):
        if not any(valores):
            continue
        if columnas is None:
            encontradas = [titulos.get(normalizar(valor.replace('*', ''))) for valor in valores]
            if 'nombre' not in encontradas:
                if numero >= 10:
                    break
                continue  # puede haber un título encima de la tabla
            repetidas = {clave for clave in encontradas if clave and encontradas.count(clave) > 1}
            if repetidas:
                nombres = ", ".join(f"«{COLUMNAS[clave][0]}»" for clave in COLUMNAS if clave in repetidas)
                raise ArchivoNoValido(f"Hay más de una columna para {nombres}. Deja solo una.")
            faltan = [f"«{COLUMNAS[clave][0]}»" for clave in OBLIGATORIAS if clave not in encontradas]
            if faltan:
                raise ArchivoNoValido(f"Faltan columnas obligatorias: {', '.join(faltan)}.")
            columnas = encontradas
            sin_usar = [valor for valor, clave in zip(valores, encontradas) if valor and not clave]
            continue
        if len(resultado) >= MAX_FILAS:
            raise ArchivoNoValido(f"Hay más de {MAX_FILAS} lugares. Divide la lista en varios archivos.")
        datos = {clave: valor for clave, valor in zip(columnas, valores) if clave and valor}
        if datos:
            resultado.append({'numero': numero, 'datos': datos})

    if columnas is None:
        raise ArchivoNoValido("No se encuentra la fila con los títulos de las columnas. Tiene que haber una "
                              "columna «Nombre» en la primera hoja.")
    if not resultado:
        raise ArchivoNoValido("La lista está vacía: solo tiene los títulos de las columnas.")
    return resultado, sin_usar


# --- Revisar las filas ---

def _coordenada(texto, limite):
    try:
        numero = Decimal(texto.replace(',', '.'))
        if not numero.is_finite() or abs(numero) > limite:
            return None
        return round(numero, 6)
    except InvalidOperation:
        return None


def _con_https(enlace):
    return enlace if re.match(r'^[a-z][a-z0-9+.-]*://', enlace, re.IGNORECASE) else f'https://{enlace}'


def _red_social(valor, dominio):
    """Vale el enlace entero o solo el usuario (@club)."""
    if re.fullmatch(r'@[\w.]+', valor):
        return f'https://{dominio}/{valor[1:]}'
    return _con_https(valor)


def _clave_repetido(nombre, provincia_id):
    return normalizar(nombre), provincia_id


class Revision:
    """Convierte cada fila en un Lugar sin guardar y dice qué está mal."""

    def __init__(self, estado='pending', hasta=None):
        self.estado = estado
        self.hasta = hasta
        self.tipos = {normalizar(texto): clave for clave, texto in TIPO_LUGAR_CHOICES} | OTROS_TIPOS
        self.provincias = {}
        for provincia in Provincia.objects.select_related('comunidad_autonoma'):
            for nombre in (provincia.nombre, *provincia.nombre.split('/')):
                self.provincias[normalizar(nombre)] = provincia
        for otro, nombre in OTRAS_PROVINCIAS.items():
            if nombre in self.provincias:
                self.provincias.setdefault(otro, self.provincias[nombre])
        self.deportes = {normalizar(deporte.nombre): deporte for deporte in Deporte.objects.all()}
        self.repetidos, self.nombres, self.cifs = set(), set(), set()
        for nombre, provincia_id, cif in Lugar.objects.values_list('nombre', 'provincia_id', 'cif'):
            self._anotar(nombre, provincia_id, cif)

    def _anotar(self, nombre, provincia_id, cif):
        self.repetidos.add(_clave_repetido(nombre, provincia_id))
        self.nombres.add(nombre.lower())
        if cif:
            self.cifs.add(cif.lower())

    def fila(self, numero, datos):
        fila = Fila(numero=numero, nombre=datos.get('nombre', ''))
        for clave in OBLIGATORIAS:
            if not datos.get(clave):
                fila.errores.append(f"Falta «{COLUMNAS[clave][0]}».")

        danadas = [f"«{COLUMNAS[clave][0]}»" for clave in COLUMNAS if '\ufffd' in datos.get(clave, '')]
        if danadas:
            # Tildes y eñes perdidas al guardar el archivo con otro programa: no se pueden recuperar aquí.
            fila.errores.append(f"Hay letras dañadas (\ufffd) en {', '.join(danadas)}. Escríbelas otra vez.")

        # En una sola línea, como si se escribiera en la ficha.
        lugar = Lugar(nombre=' '.join(fila.nombre.split()), direccion=' '.join(datos.get('direccion', '').split()))
        fila.lugar = lugar
        self._tipo_y_provincia(fila, datos)
        self._deportes(fila, datos)
        self._coordenadas(fila, datos)

        lugar.cif = re.sub(r'[\s.-]', '', datos.get('cif', '')).upper() or None
        lugar.telefono = datos.get('telefono') or None
        lugar.email = datos.get('email') or None
        lugar.descripcion = datos.get('descripcion') or None
        lugar.web = _con_https(datos['web']) if datos.get('web') else None
        lugar.instagram_link = _red_social(datos['instagram_link'], 'www.instagram.com') if datos.get('instagram_link') else None
        lugar.x_link = _red_social(datos['x_link'], 'x.com') if datos.get('x_link') else None
        accesible = normalizar(datos.get('accesible', ''))
        if accesible in ('si', 's', 'x', '1', 'true', 'verdadero'):
            lugar.accesible = True
        elif accesible not in ('', 'no', 'n', '0', 'false', 'falso'):
            fila.errores.append("«Accesible» tiene que ser «sí» o «no».")

        try:
            lugar.clean_fields(exclude=['nombre', 'direccion', 'tipo', 'provincia', 'comunidad_autonoma'])
        except ValidationError as error:
            self._errores_de_campos(fila, error)
        for clave in ('nombre', 'direccion'):
            maximo = Lugar._meta.get_field(clave).max_length
            if len(getattr(lugar, clave)) > maximo:
                fila.errores.append(f"«{COLUMNAS[clave][0]}» es demasiado largo: como máximo, {maximo} caracteres.")

        if not fila.errores:
            self._comparar_con_los_demas(fila)
        if fila.se_carga:
            if self.estado != 'pending':
                aplicar_aprobacion(lugar, con_cuota=self.estado == 'approved_paid', hasta=self.hasta)
            self._anotar(lugar.nombre, lugar.provincia_id, lugar.cif)
        return fila

    def _tipo_y_provincia(self, fila, datos):
        if datos.get('tipo'):
            tipo = self.tipos.get(normalizar(datos['tipo']))
            if tipo:
                fila.lugar.tipo = tipo
            else:
                validos = ", ".join(texto for _, texto in TIPO_LUGAR_CHOICES)
                fila.errores.append(f"«{datos['tipo']}» no es un tipo de lugar. Valen: {validos}.")
        if datos.get('provincia'):
            provincia = self.provincias.get(normalizar(datos['provincia']))
            if provincia:
                fila.lugar.provincia = provincia
                fila.lugar.comunidad_autonoma = provincia.comunidad_autonoma
            else:
                fila.errores.append(f"«{datos['provincia']}» no está en la lista de provincias."
                                    + self._parecidos(datos['provincia'], self.provincias, 'nombre'))

    def _deportes(self, fila, datos):
        for nombre in re.split(r'[,;\n]', datos.get('deportes', '')):
            if not nombre.strip():
                continue
            deporte = self.deportes.get(normalizar(nombre))
            if deporte is None:
                fila.errores.append(f"«{nombre.strip()}» no está en la lista de deportes."
                                    + self._parecidos(nombre, self.deportes, 'nombre'))
            elif deporte not in fila.deportes:
                fila.deportes.append(deporte)

    @staticmethod
    def _parecidos(texto, catalogo, atributo):
        buscado = normalizar(texto)
        claves = [clave for clave in catalogo if buscado in clave] or difflib.get_close_matches(buscado, catalogo, n=3)
        nombres = list(dict.fromkeys(getattr(catalogo[clave], atributo) for clave in claves))[:3]
        return f" ¿Querías decir {' o '.join(f'«{nombre}»' for nombre in nombres)}?" if nombres else ""

    @staticmethod
    def _coordenadas(fila, datos):
        if not datos.get('latitud') and not datos.get('longitud'):
            return
        latitud = _coordenada(datos.get('latitud', ''), 90)
        longitud = _coordenada(datos.get('longitud', ''), 180)
        if latitud is None or longitud is None:
            fila.errores.append("La latitud y la longitud tienen que ser dos números, como 40,4168 y -3,7038. "
                                "También puedes dejar las dos vacías.")
            return
        fila.lugar.latitud, fila.lugar.longitud = latitud, longitud

    @staticmethod
    def _errores_de_campos(fila, error):
        for campo, mensajes in error.message_dict.items():
            titulo = COLUMNAS[campo][0] if campo in COLUMNAS else campo
            fila.errores += [f"«{titulo}»: {mensaje}" for mensaje in mensajes]

    def _comparar_con_los_demas(self, fila):
        lugar = fila.lugar
        if _clave_repetido(lugar.nombre, lugar.provincia_id) in self.repetidos:
            fila.repetido = True
            return
        # La misma regla que Lugar._calcular_motivos_documentacion, contando también las filas de antes.
        motivos = []
        if lugar.nombre.lower() in self.nombres:
            motivos.append("otro lugar tiene el mismo nombre")
        if lugar.cif and lugar.cif.lower() in self.cifs:
            motivos.append("otro lugar tiene el mismo CIF")
        if motivos:
            lugar.requiere_documentacion = True  # save() lo vuelve a calcular
            lugar.motivo_documentacion = " y ".join(motivos)
            fila.avisos.append(f"Habrá que revisar su documentación: {lugar.motivo_documentacion}.")


def revisar(filas, estado='pending', hasta=None):
    revision = Revision(estado, hasta)
    return [revision.fila(fila['numero'], fila['datos']) for fila in filas]


@transaction.atomic
def crear_lugares(filas, estado='pending', hasta=None):
    """Vuelve a revisar y crea los lugares de las filas buenas: o todos o ninguno.

    No busca las direcciones en el mapa: con muchos lugares tardaría más de lo que espera el
    servidor web. Eso se hace después, por tandas (carga_admin.py).
    """
    with connection.cursor() as cursor:
        # Un doble clic, u otra persona a la vez, espera aquí y luego ve los lugares ya creados.
        cursor.execute('SELECT pg_advisory_xact_lock(%s)', [CANDADO])
    revisadas = revisar(filas, estado, hasta)
    for fila in revisadas:
        if not fila.se_carga:
            continue
        fila.lugar.save(geocodificar=False)
        for deporte in fila.deportes:
            OfertaDeportiva.objects.create(lugar=fila.lugar, deporte=deporte)
    return revisadas


# --- Plantilla ---

def plantilla_xlsx():
    libro = Workbook()
    hoja = libro.active
    hoja.title = 'Lugares'
    letras = {}
    for numero, (clave, (titulo, obligatoria, _)) in enumerate(COLUMNAS.items(), start=1):
        celda = hoja.cell(row=1, column=numero, value=f'{titulo} *' if obligatoria else titulo)
        celda.font = Font(bold=True)
        letras[clave] = celda.column_letter
        hoja.column_dimensions[celda.column_letter].width = 32 if clave in ('nombre', 'direccion', 'descripcion') else 18
    hoja.freeze_panes = 'A2'
    # Como texto, para que Excel no quite ceros ni cambie los números.
    for clave in ('cif', 'telefono'):
        for fila in range(2, MAX_FILAS + 2):
            hoja[f'{letras[clave]}{fila}'].number_format = '@'

    valores = libro.create_sheet('Valores')
    listas = {
        'tipo': [texto for _, texto in TIPO_LUGAR_CHOICES],
        'provincia': list(Provincia.objects.values_list('nombre', flat=True)),
        'deportes': list(Deporte.objects.values_list('nombre', flat=True)),
        'accesible': ['sí', 'no'],
    }
    for numero, (clave, opciones) in enumerate(listas.items(), start=1):
        titulo = valores.cell(row=1, column=numero, value=COLUMNAS[clave][0])
        titulo.font = Font(bold=True)
        valores.column_dimensions[titulo.column_letter].width = 26
        for fila, opcion in enumerate(opciones, start=2):
            valores.cell(row=fila, column=numero, value=opcion)
        if clave == 'deportes' or not opciones:
            continue  # se pueden escribir varios deportes: una lista desplegable no lo dejaría
        lista = DataValidation(
            type='list', allow_blank=True,
            formula1=f"Valores!${titulo.column_letter}$2:${titulo.column_letter}${len(opciones) + 1}")
        hoja.add_data_validation(lista)
        lista.add(f'{letras[clave]}2:{letras[clave]}{MAX_FILAS + 1}')

    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()
