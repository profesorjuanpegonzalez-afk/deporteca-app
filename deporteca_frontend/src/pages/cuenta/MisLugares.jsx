import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import appLogo from '../../assets/logo.png';
import { api } from '../../cuenta/api';
import { useSesion } from '../../cuenta/sesion';
import CompletarFicha from '../../cuenta/CompletarFicha';
import { EtiquetaEstado, EtiquetaVisible } from '../../cuenta/EstadoLugar';
import Recorrido, { marcarRecorridoVisto, recorridoVisto } from '../../cuenta/Recorrido';
import { Mensaje, claseBoton, claseBotonSecundario, claseEnlace, claseEnlaceSuelto, useTitulo } from '../../cuenta/ui';

/** Las pantallas de «Mi espacio» piden sesión: sin ella, a /cuenta/entrar y vuelta aquí después. */
export function RequiereSesion({ children }) {
    const { cargando, usuario } = useSesion();
    const location = useLocation();
    if (cargando) return <div className="min-h-[50vh] flex items-center justify-center text-gray-600">Cargando…</div>;
    if (!usuario) return <Navigate to="/cuenta/entrar" replace state={{ siguiente: location.pathname + location.hash }} />;
    return children;
}

/** Enlace a /ayuda en otra pestaña: en la página de edición puede haber texto sin guardar. */
function EnlaceAyuda({ className, children }) {
    return (
        <Link to="/ayuda" target="_blank" className={className}>
            {children}<span className="sr-only"> (se abre en otra pestaña)</span>
        </Link>
    );
}

/**
 * Cabecera común: título, correo de la cuenta, «Ayuda» y «Salir».
 * Con `alVerRecorrido`, «Ayuda» ofrece repetir el recorrido; sin él, abre la página de ayuda.
 */
export function CabeceraMiEspacio({ alVerRecorrido, refAyuda, children }) {
    const { usuario, salir } = useSesion();
    const navigate = useNavigate();
    const [ayudaAbierta, setAyudaAbierta] = useState(false);
    return (
        <div className="flex flex-col gap-3">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <div>
                    <h1 className="text-2xl md:text-3xl font-bold text-blue-900">Mi espacio</h1>
                    <p className="text-sm text-gray-600 break-all">{usuario?.email}</p>
                </div>
                <div className="flex flex-wrap items-center gap-3">
                    {children}
                    {alVerRecorrido ? (
                        <button
                            type="button"
                            ref={refAyuda}
                            data-recorrido="ayuda"
                            className={claseBotonSecundario}
                            aria-expanded={ayudaAbierta}
                            aria-controls="ayuda-mi-espacio"
                            onClick={() => setAyudaAbierta(!ayudaAbierta)}
                        >
                            Ayuda
                        </button>
                    ) : (
                        <EnlaceAyuda className={claseBotonSecundario}>Ayuda</EnlaceAyuda>
                    )}
                    <button type="button" className={claseBotonSecundario} onClick={() => { navigate('/'); salir(); }}>
                        Salir
                    </button>
                </div>
            </div>
            {alVerRecorrido && (
                <div id="ayuda-mi-espacio" hidden={!ayudaAbierta}>
                    <div className="rounded-2xl bg-white border border-blue-200 p-4 flex flex-wrap items-center gap-x-6 gap-y-2">
                        <button type="button" className={claseBoton} onClick={() => { setAyudaAbierta(false); alVerRecorrido(); }}>
                            Ver el recorrido
                        </button>
                        <EnlaceAyuda className={claseEnlaceSuelto}>Leer la página de ayuda</EnlaceAyuda>
                    </div>
                </div>
            )}
        </div>
    );
}

const TIPOS_LUGAR = {
    gimnasio: 'Gimnasio',
    piscina: 'Piscina',
    centro: 'Centro deportivo',
    club_asociacion: 'Club / asociación',
    otro: 'Otro',
};

/** /cuenta: los lugares que gestiona la cuenta (#73), con su estado. */
export function MisLugares() {
    useTitulo('Mi espacio');
    const location = useLocation();
    const aviso = location.state?.aviso; // p. ej. al terminar el alta (#32)
    const lugarNuevo = location.state?.lugarNuevo;
    const [lugares, setLugares] = useState(null);
    const [error, setError] = useState(false);

    useEffect(() => {
        let cancelado = false;
        api('/mi-lugar/')
            .then(({ status, datos }) => {
                if (cancelado) return;
                if (status !== 200) throw new Error(`HTTP ${status}`);
                const lista = Array.isArray(datos) ? datos : [];
                // El que se acaba de registrar va primero: ahí está lo que queda por hacer.
                setLugares([...lista].sort((a, b) => (b.id === lugarNuevo) - (a.id === lugarNuevo)));
            })
            .catch(() => { if (!cancelado) setError(true); });
        return () => { cancelado = true; };
    }, [lugarNuevo]);

    // El asistente de alta termina al final de una página larga.
    useEffect(() => {
        if (lugarNuevo) window.scrollTo(0, 0);
    }, [lugarNuevo]);

    // El recorrido señala partes de un lugar: sin lugares no hay nada que enseñar.
    const [recorrido, setRecorrido] = useState(0); // 0 = cerrado; al pedirlo otra vez sube y empieza de nuevo
    const refAyuda = useRef(null);
    const hayLugares = Boolean(lugares?.length);
    useEffect(() => {
        if (!hayLugares || recorridoVisto()) return;
        marcarRecorridoVisto();
        setRecorrido(1);
    }, [hayLugares]);
    const cerrarRecorrido = useCallback(() => {
        setRecorrido(0);
        refAyuda.current?.focus({ preventScroll: true });
    }, []);

    return (
        <main className="container mx-auto max-w-4xl p-4 flex flex-col gap-6">
            <CabeceraMiEspacio alVerRecorrido={hayLugares ? () => setRecorrido((n) => n + 1) : undefined} refAyuda={refAyuda}>
                <Link to="/cuenta/alta" className={claseBotonSecundario}>Registrar otro lugar</Link>
            </CabeceraMiEspacio>

            {aviso && <Mensaje mensaje={{ tipo: 'ok', texto: aviso }} />}
            {error && <p role="alert" className="rounded-lg p-3 bg-red-50 text-red-800">No se han podido cargar tus lugares. Inténtalo de nuevo en unos minutos.</p>}
            {!error && lugares === null && <p className="text-gray-600">Cargando…</p>}

            {lugares && lugares.length === 0 && (
                <section className="bg-white rounded-3xl shadow-xl p-6 flex flex-col gap-3">
                    <h2 className="text-lg font-bold text-blue-900">Todavía no gestionas ningún lugar</h2>
                    <p className="text-gray-700">
                        Si tu lugar ya está en Deporteca, escríbenos desde <Link to="/contacto" className={claseEnlace}>Contacto</Link> con
                        el correo de esta cuenta y te lo asignamos. Si es nuevo, regístralo:
                    </p>
                    <Link to="/cuenta/alta" className={`${claseBoton} self-start`}>Registrar un lugar</Link>
                </section>
            )}

            {lugares && lugares.length > 0 && (
                <ul className="flex flex-col gap-4">
                    {lugares.map((lugar) => (
                        <li key={lugar.id} className="bg-white rounded-3xl shadow-xl p-4 sm:p-6 flex flex-col gap-4">
                            <div className="flex flex-col sm:flex-row gap-4 sm:items-center">
                                <img
                                    src={lugar.logo || appLogo}
                                    alt=""
                                    className="h-16 w-16 rounded-full object-cover border border-gray-200 shrink-0"
                                    onError={(e) => { e.target.onerror = null; e.target.src = appLogo; }}
                                />
                                <div className="flex flex-col gap-1 min-w-0 grow">
                                    <h2 className="text-lg font-bold text-blue-900 break-words">{lugar.nombre}</h2>
                                    <p className="text-sm text-gray-600">
                                        {[TIPOS_LUGAR[lugar.tipo], lugar.provincia?.nombre].filter(Boolean).join(' · ')}
                                    </p>
                                    <div data-recorrido="estado" className="self-start flex flex-wrap items-center gap-3">
                                        <EtiquetaEstado lugar={lugar} />
                                        <EtiquetaVisible lugar={lugar} />
                                    </div>
                                </div>
                                <Link
                                    data-recorrido="editar"
                                    to={`/cuenta/lugar/${lugar.id}`}
                                    className="text-center px-4 py-2 rounded-xl bg-blue-700 text-white font-semibold hover:bg-blue-800 transition-colors shrink-0"
                                >
                                    Editar ficha
                                </Link>
                            </div>
                            <CompletarFicha lugar={lugar} />
                        </li>
                    ))}
                </ul>
            )}
            {recorrido > 0 && <Recorrido key={recorrido} alCerrar={cerrarRecorrido} />}
        </main>
    );
}
