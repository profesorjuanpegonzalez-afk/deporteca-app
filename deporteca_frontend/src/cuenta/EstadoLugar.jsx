import React from 'react';
import { Link } from 'react-router-dom';
import { claseEnlace } from './ui';

/**
 * Estado de un lugar para su gestor (#73): «En revisión», «Activo», «Verificado»…
 * - En revisión: el personal aún no lo ha aprobado.
 * - Activo: aprobado por el personal, sin cuota.
 * - Verificado: aprobado y con la cuota al día. Lo decide el servidor (`verificado`), que también mira la fecha.
 * - Cuota vencida: la cuota está marcada, pero ya pasó su fecha de fin (`suscripcion_hasta`).
 */
export function estadoDelLugar(lugar) {
    switch (lugar.estado_aprobacion) {
    case 'pending':
        return { texto: 'En revisión', clase: 'bg-amber-100 text-amber-900' };
    case 'rejected':
        return { texto: 'Rechazado', clase: 'bg-red-100 text-red-800' };
    case 'inactive':
        return { texto: 'Inactivo', clase: 'bg-gray-200 text-gray-800' };
    case 'approved':
        if (lugar.requiere_documentacion) return { texto: 'Documentación pendiente', clase: 'bg-amber-100 text-amber-900' };
        if (lugar.verificado) return { texto: 'Verificado', clase: 'bg-emerald-100 text-emerald-800' };
        if (lugar.suscripcion_activa) return { texto: 'Cuota vencida', clase: 'bg-amber-100 text-amber-900' };
        return { texto: 'Activo', clase: 'bg-blue-100 text-blue-900' };
    default:
        return { texto: lugar.estado_aprobacion || 'Desconocido', clase: 'bg-gray-200 text-gray-800' };
    }
}

export function EtiquetaEstado({ lugar }) {
    const { texto, clase } = estadoDelLugar(lugar);
    return <span className={`inline-block px-3 py-1 rounded-full text-sm font-semibold ${clase}`}>{texto}</span>;
}

export function EtiquetaVisible({ lugar }) {
    return lugar.puede_publicar_contenido ? (
        <span className="text-sm text-emerald-700 font-semibold">Visible en la web</span>
    ) : (
        <span className="text-sm text-gray-600">No visible en la web</span>
    );
}

/** Estado en la página de edición. Qué falta para salir en la web lo dice «Completa tu ficha», justo debajo. */
export function BloqueEstado({ lugar }) {
    return (
        <div className="flex flex-col gap-2">
            <div className="flex flex-wrap items-center gap-3">
                <EtiquetaEstado lugar={lugar} />
                <EtiquetaVisible lugar={lugar} />
            </div>
            {!lugar.puede_publicar_contenido && (
                <p className="text-sm text-gray-700">
                    ¿Tienes dudas?{' '}
                    <Link to="/contacto" state={{ asunto: `Mi lugar «${lugar.nombre}»` }} className={claseEnlace}>
                        Escríbenos desde Contacto
                    </Link>
                </p>
            )}
        </div>
    );
}
