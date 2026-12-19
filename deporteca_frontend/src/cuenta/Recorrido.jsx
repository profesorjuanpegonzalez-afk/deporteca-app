import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { claseBoton, claseBotonSecundario, claseEnlaceSuelto } from './ui';

/**
 * Recorrido de «Mi espacio»: unos pocos pasos que señalan partes reales de la página.
 * Cada parte lleva el atributo data-recorrido="…"; la que no esté en la página se salta.
 */
const PASOS = [
    {
        parte: 'estado',
        titulo: 'Cómo va tu lugar',
        texto: 'Aquí ves en qué punto está tu lugar y si ya sale en la web.',
    },
    {
        parte: 'lista',
        titulo: 'Qué falta en la ficha',
        texto: 'Esta lista te dice qué te queda por hacer y qué hace el equipo de Deporteca. Pulsa un paso para ir directamente a él.',
    },
    {
        parte: 'editar',
        titulo: 'Cambia tu ficha',
        texto: 'Desde aquí cambias la descripción, el contacto, el logo y las ofertas. Lo que guardas no necesita otra revisión.',
    },
    {
        parte: 'ayuda',
        titulo: '¿Te pierdes?',
        texto: 'En «Ayuda» puedes repetir este recorrido y leer las respuestas a las dudas más comunes.',
    },
];

// Única marca que se guarda en el navegador: que el recorrido ya se enseñó. Sin datos personales.
const CLAVE = 'deporteca-recorrido-visto';
// Si el navegador no deja guardar, al menos no se repite hasta recargar la página.
let vistoEnEstaVisita = false;

export function recorridoVisto() {
    try {
        return vistoEnEstaVisita || window.localStorage.getItem(CLAVE) !== null;
    } catch (error) {
        return vistoEnEstaVisita;
    }
}

export function marcarRecorridoVisto() {
    vistoEnEstaVisita = true;
    try {
        window.localStorage.setItem(CLAVE, '1');
    } catch (error) {
        // Almacenamiento bloqueado: basta con vistoEnEstaVisita.
    }
}

const buscarParte = (parte) => document.querySelector(`[data-recorrido="${parte}"]`);

const MARGEN = 16; // entre la tarjeta y los bordes de la pantalla
const SEPARACION = 18; // entre la parte señalada y la tarjeta: aquí va la flecha
const ANCHO_MAXIMO = 360;

/** Posición en la página (no en la pantalla): la tarjeta va siempre debajo, así nunca tapa lo que explica. */
function medir(elemento) {
    const caja = elemento.getBoundingClientRect();
    const anchoPagina = document.documentElement.clientWidth;
    const ancho = Math.min(ANCHO_MAXIMO, anchoPagina - 2 * MARGEN);
    const centro = caja.left + caja.width / 2;
    const izquierda = Math.max(MARGEN, Math.min(centro - ancho / 2, anchoPagina - ancho - MARGEN));
    return {
        marco: {
            top: caja.top + window.scrollY - 6,
            left: caja.left + window.scrollX - 6,
            width: caja.width + 12,
            height: caja.height + 12,
        },
        tarjeta: { top: caja.bottom + window.scrollY + SEPARACION, left: izquierda + window.scrollX, width: ancho },
        flecha: Math.max(20, Math.min(centro - izquierda, ancho - 20)) - 8,
    };
}

export default function Recorrido({ alCerrar }) {
    const [pasos] = useState(() => PASOS.filter(({ parte }) => buscarParte(parte)));
    const [indice, setIndice] = useState(0);
    const [posicion, setPosicion] = useState(null);
    const tarjeta = useRef(null);
    const paso = pasos[indice];
    const colocado = posicion?.paso; // el paso para el que la tarjeta ya está en su sitio

    // Sigue a la parte señalada si la página cambia de tamaño (giro del móvil, letra, menú abierto…).
    useLayoutEffect(() => {
        const colocar = () => {
            const elemento = buscarParte(paso.parte);
            if (elemento) setPosicion({ ...medir(elemento), paso });
        };
        colocar();
        const observador = new ResizeObserver(colocar);
        observador.observe(document.body);
        window.addEventListener('resize', colocar);
        return () => {
            observador.disconnect();
            window.removeEventListener('resize', colocar);
        };
    }, [paso]);

    // En cada paso: foco en la tarjeta (el lector de pantalla la lee) y a la vista junto a lo que
    // señala. Si no caben las dos, manda la tarjeta, que lleva los botones.
    useEffect(() => {
        if (!colocado) return;
        const elemento = buscarParte(colocado.parte);
        if (!elemento || !tarjeta.current) return;
        tarjeta.current.focus({ preventScroll: true });
        const menu = document.querySelector('header')?.offsetHeight || 0;
        const arriba = elemento.getBoundingClientRect().top - menu - MARGEN;
        const abajo = tarjeta.current.getBoundingClientRect().bottom - window.innerHeight + MARGEN;
        // Solo lo necesario: tras el alta, arriba está el aviso de que se ha recibido.
        if (arriba < 0 || abajo > 0) window.scrollBy(0, Math.max(Math.min(arriba, 0), abajo));
    }, [colocado]);

    useEffect(() => {
        const alPulsar = (e) => { if (e.key === 'Escape') alCerrar(); };
        document.addEventListener('keydown', alPulsar);
        return () => document.removeEventListener('keydown', alPulsar);
    }, [alCerrar]);

    if (!posicion) return null;
    const ultimo = indice === pasos.length - 1;

    return createPortal(
        <>
            <div aria-hidden="true" style={posicion.marco} className="absolute z-30 pointer-events-none rounded-2xl border-4 border-blue-700" />
            <div
                ref={tarjeta}
                role="dialog"
                aria-labelledby="recorrido-titulo"
                aria-describedby="recorrido-texto"
                tabIndex={-1}
                style={posicion.tarjeta}
                className="absolute z-30 rounded-2xl border-2 border-blue-700 bg-white p-4 shadow-2xl flex flex-col gap-2 focus:outline-none"
            >
                <span aria-hidden="true" style={{ left: posicion.flecha }} className="absolute -top-[10px] h-4 w-4 rotate-45 border-l-2 border-t-2 border-blue-700 bg-white" />
                <p className="text-sm text-gray-700">Paso {indice + 1} de {pasos.length}</p>
                <h2 id="recorrido-titulo" className="text-lg font-bold text-blue-900">{paso.titulo}</h2>
                <p id="recorrido-texto" className="text-gray-700">{paso.texto}</p>
                <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <button type="button" className={claseEnlaceSuelto} onClick={alCerrar}>Saltar</button>
                    <div className="flex gap-2">
                        {indice > 0 && (
                            <button type="button" className={claseBotonSecundario} onClick={() => setIndice(indice - 1)}>Atrás</button>
                        )}
                        <button type="button" className={claseBoton} onClick={ultimo ? alCerrar : () => setIndice(indice + 1)}>
                            {ultimo ? 'Terminar' : 'Siguiente'}
                        </button>
                    </div>
                </div>
            </div>
        </>,
        document.body,
    );
}
