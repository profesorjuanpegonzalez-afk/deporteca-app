import React from 'react';
import { Link } from 'react-router-dom';
import { claseEnlace } from './ui';

/** La revisión la hace el equipo: el gestor espera, salvo que haya que hablar con él. */
function pasoRevision(lugar) {
    const paso = { id: 'revision', texto: 'Revisión del equipo de Deporteca', deEquipo: true };
    if (lugar.estado_aprobacion === 'rejected') {
        return { ...paso, contacto: true, detalle: 'No hemos aprobado tu lugar. Escríbenos para saber por qué.' };
    }
    if (lugar.estado_aprobacion === 'inactive') {
        return { ...paso, contacto: true, detalle: 'Tu lugar está inactivo. Escríbenos si quieres que vuelva a salir.' };
    }
    if (lugar.requiere_documentacion) {
        return { ...paso, contacto: true, detalle: 'Otro lugar tiene el mismo nombre o CIF. Escríbenos y te diremos qué documento enviar.' };
    }
    if (lugar.estado_aprobacion !== 'approved') {
        if (!lugar.cif) {
            return { ...paso, contacto: true, detalle: 'Lo estamos revisando, pero no tenemos tu CIF o NIF. Escríbenos y lo añadimos.' };
        }
        return { ...paso, detalle: 'Lo estamos revisando. No tienes que hacer nada.' };
    }
    // Aprobado, pero sin CIF no sale en la web (salvo que se muestren los lugares sin cuota).
    if (!lugar.cif && !lugar.puede_publicar_contenido) {
        return { ...paso, contacto: true, detalle: 'Falta el CIF o NIF. Escríbenos y lo añadimos.' };
    }
    return { ...paso, hecho: true };
}

function pasoCuota(lugar) {
    const paso = { id: 'cuota', texto: 'Cuota', deEquipo: true };
    if (lugar.verificado) return { ...paso, hecho: true };
    if (lugar.suscripcion_activa) {
        return { ...paso, contacto: true, detalle: 'Tu cuota ha vencido. Escríbenos para renovarla.' };
    }
    if (['rejected', 'inactive'].includes(lugar.estado_aprobacion)) {
        return { ...paso, detalle: 'Antes, el lugar tiene que estar aprobado.' };
    }
    return { ...paso, detalle: 'Te diremos cómo pagarla. La marcamos nosotros cuando llegue el pago.' };
}

/** Pasos para tener la ficha lista, con lo que hay guardado en /api/mi-lugar/. */
function pasosDeLaFicha(lugar) {
    return [
        {
            id: 'descripcion',
            texto: 'Escribe una descripción',
            detalle: 'Qué ofreces, horarios, instalaciones…',
            hecho: Boolean(lugar.descripcion?.trim()),
        },
        {
            id: 'logo',
            texto: 'Sube tu logo',
            detalle: 'Así te reconocen en los resultados.',
            hecho: lugar.tiene_logo,
        },
        {
            id: 'telefono',
            texto: 'Pon un dato de contacto',
            detalle: 'Con un teléfono, un correo o una web basta.',
            hecho: Boolean(lugar.telefono || lugar.email || lugar.web),
        },
        {
            id: 'oferta',
            texto: 'Ten al menos una oferta activa',
            detalle: 'Así te encuentra quien busca por deporte.',
            hecho: lugar.ofertas_activas > 0,
        },
        pasoRevision(lugar),
        pasoCuota(lugar),
    ];
}

function Marca({ hecho, numero, siguiente }) {
    let clase = 'bg-white border-gray-400 text-gray-700';
    if (hecho) clase = 'bg-emerald-700 border-emerald-700 text-white';
    else if (siguiente) clase = 'bg-blue-700 border-blue-700 text-white';
    return (
        <span aria-hidden="true" className={`h-6 w-6 shrink-0 rounded-full border flex items-center justify-center text-sm font-semibold ${clase}`}>
            {hecho ? '✓' : numero}
        </span>
    );
}

/**
 * «Completa tu ficha»: qué está hecho, qué le falta al gestor (con enlace al campo de
 * /cuenta/lugar/:id) y qué hace el equipo. Con todo hecho se queda en una línea.
 */
export default function CompletarFicha({ lugar }) {
    const pasos = pasosDeLaFicha(lugar);
    const hechos = pasos.filter((paso) => paso.hecho).length;
    if (hechos === pasos.length) {
        return <p className="text-sm font-semibold text-emerald-700">✓ Ficha completa: no te falta nada.</p>;
    }
    const suyo = pasos.find((paso) => !paso.hecho && !paso.deEquipo);
    // En un lugar rechazado o inactivo lo primero es hablar con el equipo, no subir el logo.
    const siguiente = ['rejected', 'inactive'].includes(lugar.estado_aprobacion) ? undefined : suyo;
    const idTitulo = `completar-${lugar.id}`;

    return (
        <section data-recorrido="lista" aria-labelledby={idTitulo} className="rounded-2xl border border-blue-200 bg-blue-50 p-3 sm:p-4 flex flex-col gap-2">
            <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                <h3 id={idTitulo} className="font-bold text-blue-900">Completa tu ficha</h3>
                <p className="text-sm text-gray-700">{hechos} de {pasos.length} pasos hechos</p>
            </div>
            {!suyo && <p className="text-sm text-gray-700">Tu parte de la ficha ya está. Esto es lo que queda:</p>}
            <ol className="flex flex-col gap-1">
                {pasos.map((paso, i) => {
                    const esSiguiente = paso === siguiente;
                    return (
                        <li key={paso.id} className={`flex gap-3 rounded-xl px-2 py-1.5 ${esSiguiente ? 'bg-white border border-blue-300' : ''}`}>
                            <Marca hecho={paso.hecho} numero={i + 1} siguiente={esSiguiente} />
                            <div className="min-w-0 text-sm">
                                {paso.hecho && <p className="text-gray-700"><span className="sr-only">Hecho: </span>{paso.texto}</p>}
                                {!paso.hecho && !paso.deEquipo && (
                                    <Link to={`/cuenta/lugar/${lugar.id}#${paso.id}`} className={`${claseEnlace} block py-0.5 underline`}>
                                        {esSiguiente && 'Siguiente: '}{paso.texto}
                                    </Link>
                                )}
                                {!paso.hecho && paso.deEquipo && <p className="font-semibold text-gray-800">{paso.texto}</p>}
                                {!paso.hecho && (
                                    <p className="text-gray-700">
                                        {paso.detalle}
                                        {paso.contacto && (
                                            <>
                                                {' '}
                                                <Link to="/contacto" state={{ asunto: `Mi lugar «${lugar.nombre}»` }} className={`${claseEnlace} underline`}>
                                                    Ir a Contacto
                                                </Link>
                                            </>
                                        )}
                                    </p>
                                )}
                            </div>
                        </li>
                    );
                })}
            </ol>
        </section>
    );
}
