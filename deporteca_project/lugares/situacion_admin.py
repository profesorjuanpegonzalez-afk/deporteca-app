"""Ficha de un lugar en el admin: cómo está, qué le falta y cuál es el siguiente paso.

Aquí solo están los textos. Las reglas son las de Lugar (puede_publicar_contenido y compañía).
"""
import copy
import datetime

from django import forms
from django.conf import settings
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from .models import Lugar, mostrar_no_verificados

MAX_REPETIDOS = 3


class CuotaForm(forms.Form):
    """Hasta cuándo queda pagada la cuota, al aprobar un lugar y marcarla a la vez."""
    suscripcion_hasta = forms.DateField(
        label="Cuota pagada hasta",
        required=False,
        input_formats=['%Y-%m-%d'],
        widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
        help_text="Último día cubierto por la cuota. Si lo dejas vacío, la cuota no tiene fecha de fin.",
    )

    def clean_suscripcion_hasta(self):
        fecha = self.cleaned_data['suscripcion_hasta']
        if fecha and fecha < timezone.localdate():
            raise forms.ValidationError("Esa fecha ya ha pasado: la cuota seguiría vencida.")
        return fecha


def enlace_publico(lugar):
    return f"{settings.FRONTEND_URL}/lugar/{lugar.pk}"


def _documentacion(lugar):
    mismos = Q(nombre__iexact=lugar.nombre)
    if lugar.cif:
        mismos |= Q(cif__iexact=lugar.cif)
    repetidos = list(Lugar.objects.filter(mismos).exclude(pk=lugar.pk)[:MAX_REPETIDOS])
    if not repetidos:
        return {'texto': "Estaba bloqueado porque otro lugar tenía el mismo nombre o CIF, pero ya no coincide "
                         "ninguno. Guarda la ficha y se desbloqueará."}
    return {
        'texto': "Otro lugar tiene el mismo nombre o CIF. Pide un documento que acredite a la entidad y, cuando lo "
                 "hayas visto, marca «Documentación revisada» y guarda. Coincide con:",
        'campo': 'documentacion_revisada',
        'repetidos': [{'nombre': repetido.nombre, 'enlace': reverse('admin:lugares_lugar_change', args=[repetido.pk])}
                      for repetido in repetidos],
    }


def _que_falta(lugar):
    falta = []
    if not mostrar_no_verificados():
        if not lugar.cif:
            falta.append({'texto': "Falta el CIF / NIF. Escríbelo en la ficha y guarda.", 'campo': 'cif'})
        if not lugar.verificado:
            vencida = lugar.suscripcion_activa  # marcada, pero con la fecha pasada
            texto = f"La cuota venció el {lugar.suscripcion_hasta:%d/%m/%Y}." if vencida else "Falta la cuota."
            if lugar.estado_aprobacion != 'approved':
                texto += " Si ya ha llegado el pago, puedes marcarla al aprobar."
            elif vencida:
                texto += " Cuando llegue el pago, cambia «Cuota pagada hasta» y guarda."
            else:
                texto += " Cuando llegue el pago, marca «Cuota pagada» y guarda."
            falta.append({'texto': texto, 'campo': 'suscripcion_hasta' if vencida else 'suscripcion_activa'})
    if lugar.requiere_documentacion:
        falta.append(_documentacion(lugar))
    return falta


def _siguiente_si_visible(lugar):
    if not lugar.verificado:
        if lugar.suscripcion_activa:
            return (f"Su cuota venció el {lugar.suscripcion_hasta:%d/%m/%Y}. Cuando llegue el pago, cambia «Cuota "
                    "pagada hasta» y guarda: volverá a salir como «Verificado», con su teléfono, correo y web.")
        return ("Cuando llegue el pago de la cuota, marca «Cuota pagada» y guarda: saldrá como «Verificado», con su "
                "teléfono, correo y web.")
    if lugar.suscripcion_hasta and lugar.suscripcion_hasta <= timezone.localdate() + datetime.timedelta(days=30):
        return (f"La cuota termina el {lugar.suscripcion_hasta:%d/%m/%Y}. Cuando llegue la renovación, cambia «Cuota "
                "pagada hasta» y guarda.")
    return "No tienes que hacer nada."


def situacion(lugar):
    """Lo que enseña el recuadro de la ficha. `lugar` tiene que venir de la base de datos, no del formulario."""
    if lugar.puede_publicar_contenido:
        return {
            'tono': 'bien',
            'titulo': "Este lugar sale en la web" if lugar.verificado
            else "Este lugar sale en la web, con la ficha básica",
            'falta': [],
            'siguiente': _siguiente_si_visible(lugar),
            'enlace': enlace_publico(lugar),
        }
    titulo, siguiente = {
        'pending': (
            "Este lugar está por aprobar: todavía no sale en la web",
            "Revisa los datos de la ficha. Si son correctos, apruébalo con un botón de aquí abajo. Si no, elige "
            "«Rechazado» en «Aprobación» y guarda.",
        ),
        'approved': (
            "Este lugar está aprobado, pero no sale en la web",
            "Completa lo que falta. En cuanto esté todo, saldrá en la web.",
        ),
        'rejected': (
            "Este lugar está rechazado: no sale en la web",
            "No tienes que hacer nada. Si ha cambiado algo y quieres que salga, apruébalo con un botón de aquí abajo.",
        ),
        'inactive': (
            "Este lugar está inactivo: no sale en la web",
            "No tienes que hacer nada. Si quieres que vuelva a salir, apruébalo con un botón de aquí abajo.",
        ),
    }[lugar.estado_aprobacion]
    return {
        'tono': 'parado' if lugar.estado_aprobacion in ('rejected', 'inactive') else 'atencion',
        'titulo': titulo, 'falta': _que_falta(lugar), 'siguiente': siguiente, 'enlace': None,
    }


def aplicar_aprobacion(lugar, con_cuota, hasta=None):
    """Cambia el objeto, sin guardarlo, y devuelve los campos que hay que guardar."""
    lugar.estado_aprobacion = 'approved'
    if not con_cuota:
        return ['estado_aprobacion']
    lugar.suscripcion_activa = True
    lugar.suscripcion_hasta = hasta
    return ['estado_aprobacion', 'suscripcion_activa', 'suscripcion_hasta']


def que_pasara(lugar, con_cuota):
    """Frases para la página de confirmación: lo que ocurrirá si se aprueba. No guarda nada."""
    previsto = copy.copy(lugar)
    aplicar_aprobacion(previsto, con_cuota)
    previsto._actualizar_documentacion()  # lo mismo que hará save()

    frases = ["El lugar quedará aprobado" + (" y su cuota, marcada como pagada." if con_cuota else ".")]
    correo = previsto.gestor.email if previsto.gestor else ''
    if previsto.puede_publicar_contenido:
        frases.append("Saldrá en la web al momento." if previsto.verificado
                      else "Saldrá en la web al momento, con la ficha básica: sin teléfono, correo ni web.")
        if previsto.aviso_publicacion_enviado:
            frases.append("No se enviará ningún correo: el aviso de que el lugar sale en la web ya se envió.")
        elif correo:
            frases.append(f"Su gestor recibirá un correo en {correo} para avisarle.")
        else:
            frases.append("No se avisará a nadie por correo, porque el lugar no tiene un gestor con correo.")
    else:
        frases.append(f"Todavía no saldrá en la web: {'; '.join(previsto.motivos_no_visible)}.")
        if correo and not previsto.aviso_publicacion_enviado:
            frases.append("Su gestor recibirá un correo cuando el lugar salga en la web, no ahora.")
    return frases
