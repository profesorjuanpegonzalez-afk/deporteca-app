import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import MapComponent from '../MapComponent';
import appLogo from '../assets/logo.png';
import { backendApiBase } from '../config';
import { urlComoLlegar } from '../comoLlegar';
import { registrarInteraccion } from '../interacciones';
import { SelloVerificado } from '../LugarCard';

const TIPOS_LUGAR = {
    gimnasio: 'Gimnasio',
    piscina: 'Piscina',
    centro: 'Centro deportivo',
    club_asociacion: 'Club / asociación',
    otro: 'Otro',
};

// Enlaces externos: solo http(s), para que un valor raro no se convierta en otro tipo de enlace.
const urlExterna = (valor, base) => {
    if (!valor) return null;
    const texto = String(valor).trim();
    if (/^https?:\/\//i.test(texto)) return texto;
    if (base) return `${base}${texto.replace(/^@/, '')}`;
    return `https://${texto}`;
};

const formatoFecha = (iso) => {
    if (!iso) return '';
    const fecha = new Date(iso);
    if (Number.isNaN(fecha.getTime())) return '';
    return fecha.toLocaleString('es-ES', { dateStyle: 'medium', timeStyle: 'short' });
};

function Dato({ etiqueta, children }) {
    return (
        <div className="flex flex-col sm:flex-row sm:gap-2">
            <dt className="font-semibold text-gray-700 sm:w-28 shrink-0">{etiqueta}</dt>
            <dd className="min-w-0 text-gray-900 break-words">{children}</dd>
        </div>
    );
}

/**
 * Ficha de un lugar con URL propia: /lugar/:id (#45).
 * Lee /api/lugares/:id/, que solo devuelve lugares publicables (si no, 404).
 */
function FichaLugar() {
    const { id } = useParams();
    const navigate = useNavigate();
    const [lugar, setLugar] = useState(null);
    const [estado, setEstado] = useState('cargando'); // cargando | ok | no-encontrado | error
    const [aviso, setAviso] = useState('');

    useEffect(() => {
        let cancelado = false;
        setEstado('cargando');
        fetch(`${backendApiBase}/api/lugares/${encodeURIComponent(id)}/`)
            .then(async (respuesta) => {
                if (cancelado) return;
                if (respuesta.status === 404) {
                    setEstado('no-encontrado');
                    return;
                }
                if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
                const datos = await respuesta.json();
                if (cancelado) return;
                setLugar(datos);
                setEstado('ok');
            })
            .catch(() => { if (!cancelado) setEstado('error'); });
        return () => { cancelado = true; };
    }, [id]);

    // Una visita por ficha abierta (#46). El ref evita contarla dos veces si el efecto se repite
    // (modo estricto de React en desarrollo) o si la ficha se vuelve a pintar.
    const visitaContada = useRef(null);
    useEffect(() => {
        if (!lugar || visitaContada.current === lugar.id) return;
        visitaContada.current = lugar.id;
        registrarInteraccion(lugar.id, 'visita');
    }, [lugar]);

    useEffect(() => {
        document.title = lugar ? `${lugar.nombre} · Deporteca` : 'Deporteca';
        return () => { document.title = 'Deporteca'; };
    }, [lugar]);

    // Volver a los resultados si se llegó desde la web; si se abrió el enlace directamente, a la portada.
    const volver = () => {
        if (window.history.state && window.history.state.idx > 0) navigate(-1);
        else navigate('/');
    };

    const compartir = async () => {
        const url = window.location.href;
        try {
            if (navigator.share) {
                await navigator.share({ title: lugar.nombre, url });
                return;
            }
            await navigator.clipboard.writeText(url);
            setAviso('Enlace copiado');
            setTimeout(() => setAviso(''), 3000);
        } catch (e) {
            if (e && e.name === 'AbortError') return; // el usuario cerró el menú de compartir
            setAviso(`Copia este enlace: ${url}`); // se queda a la vista: hay que poder copiarlo
        }
    };

    if (estado === 'cargando') {
        return <div className="min-h-[50vh] flex items-center justify-center text-gray-600">Cargando…</div>;
    }
    if (estado !== 'ok') {
        return (
            <div className="min-h-[50vh] flex flex-col items-center justify-center gap-4 p-8 text-center">
                <h1 className="text-2xl font-bold text-blue-900">
                    {estado === 'no-encontrado' ? 'Lugar no encontrado' : 'No se ha podido cargar el lugar'}
                </h1>
                <p className="text-gray-600">
                    {estado === 'no-encontrado'
                        ? 'Puede que el enlace no sea correcto o que el lugar ya no esté publicado.'
                        : 'Inténtalo de nuevo en unos minutos.'}
                </p>
                <Link to="/" className="py-2 text-blue-700 font-semibold hover:underline">Ir al inicio</Link>
            </div>
        );
    }

    const comoLlegar = urlComoLlegar(lugar);
    const contarClic = (tipo) => registrarInteraccion(lugar.id, tipo);

    return (
        <main className="container mx-auto max-w-4xl p-4 flex flex-col gap-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
                <button type="button" onClick={volver} className="py-2 text-blue-700 font-semibold hover:underline whitespace-nowrap">
                    ← Volver
                </button>
                <div className="flex items-center gap-2 whitespace-nowrap">
                    {comoLlegar && (
                        <a
                            href={comoLlegar}
                            target="_blank"
                            rel="noopener noreferrer"
                            onClick={() => contarClic('como_llegar')}
                            className="px-4 py-2 rounded-xl bg-blue-700 text-white font-semibold hover:bg-blue-800 transition-colors"
                        >
                            Cómo llegar
                        </a>
                    )}
                    <button type="button" onClick={compartir} className="px-4 py-2 rounded-xl bg-gray-200 text-gray-800 font-semibold hover:bg-gray-300 transition-colors">
                        Compartir
                    </button>
                </div>
                {aviso && <p role="status" className="w-full text-right text-sm text-gray-600 break-all">{aviso}</p>}
            </div>

            <FichaContenido lugar={lugar} onContacto={contarClic} />
            {!lugar.verificado && <InvitacionGestor lugar={lugar} />}
        </main>
    );
}

/**
 * Perfil básico (#40): en un lugar no verificado se invita a quien lo gestiona a hacerse cargo
 * de la ficha. Hasta que exista «reclamar perfil» (#57) se hace escribiendo desde Contacto.
 * Solo en la ficha pública, no en la vista previa de «Mi espacio».
 */
function InvitacionGestor({ lugar }) {
    return (
        <section className="bg-blue-50 border border-blue-200 rounded-3xl p-6 flex flex-col gap-3" aria-labelledby="invitacion-gestor">
            <h2 id="invitacion-gestor" className="text-lg font-bold text-blue-900">¿Gestionas este lugar?</h2>
            <p className="text-gray-800">
                Este es un perfil básico: todavía no muestra teléfono, correo ni web. Si el lugar es tuyo,
                escríbenos con el correo de tu cuenta de Deporteca y te lo asignamos. Desde «Mi espacio» podrás
                completar la ficha, publicar tu oferta y verificarla para que aparezca destacada.
            </p>
            <div className="flex flex-wrap gap-2">
                <Link
                    to="/contacto"
                    state={{ asunto: `Gestiono «${lugar.nombre}»` }}
                    className="px-4 py-2 rounded-xl bg-blue-700 text-white font-semibold hover:bg-blue-800 transition-colors"
                >
                    Es mi lugar: escribir
                </Link>
                <Link
                    to="/cuenta/registro"
                    className="px-4 py-2 rounded-xl border border-blue-700 text-blue-700 font-semibold hover:bg-blue-100 transition-colors"
                >
                    Crear una cuenta
                </Link>
            </div>
        </section>
    );
}

/**
 * Contenido de la ficha pública de un lugar. Lo usa la ficha (/lugar/:id) y la vista previa
 * de «Mi espacio» (#73), para que el gestor vea lo mismo que verá el público.
 * onContacto(tipo): se llama al pulsar un contacto, para contar el clic (#46); la vista previa
 * no lo pasa, así que ahí no se cuenta nada.
 */
export function FichaContenido({ lugar, onContacto }) {
    const clic = (tipo) => (onContacto ? () => onContacto(tipo) : undefined);
    const logo = lugar.logo_url || lugar.logo || appLogo;
    const ofertas = Array.isArray(lugar.ofertas_deportivas) ? lugar.ofertas_deportivas : [];
    const eventos = Array.isArray(lugar.eventos) ? lugar.eventos : [];
    const servicios = Array.isArray(lugar.servicios) ? lugar.servicios : [];
    const tieneCoordenadas = lugar.latitud != null && lugar.longitud != null;
    const ubicacion = [lugar.direccion, lugar.provincia?.nombre].filter(Boolean).join(' · ');
    // Borde verde y contacto directo (teléfono, correo, web) solo en verificados (#38).
    // La API pública ya no manda esos datos si no lo está; aquí se repite para la vista previa del gestor.
    const verificado = Boolean(lugar.verificado);
    const telefono = verificado ? lugar.telefono : null;
    const email = verificado ? lugar.email : null;
    const web = verificado ? urlExterna(lugar.web) : null;
    const instagram = urlExterna(lugar.instagram_link, 'https://instagram.com/');
    const x = urlExterna(lugar.x_link, 'https://x.com/');
    const tieneContacto = ubicacion || telefono || email || web || instagram || x;

    return (
        <>
            <section className={`bg-white rounded-3xl shadow-xl p-6 flex flex-col sm:flex-row gap-6 items-center sm:items-start ${verificado ? 'border-2 border-green-600' : ''}`}>
                <img
                    src={logo}
                    alt=""
                    className="h-28 w-28 rounded-full object-cover border border-gray-200 shrink-0"
                    onError={(e) => { e.target.onerror = null; e.target.src = appLogo; }}
                />
                {/* Nombres y enlaces largos se parten en vez de ensanchar la página (#53) */}
                <div className="flex flex-col gap-2 w-full min-w-0 break-words text-center sm:text-left">
                    <h1 className="text-2xl md:text-3xl font-bold text-blue-900">{lugar.nombre}</h1>
                    {verificado && (
                        <div className="flex flex-wrap items-center justify-center sm:justify-start gap-x-3">
                            <SelloVerificado />
                            {/* Solo en la ficha pública: en la vista previa, salir perdería texto sin guardar. */}
                            {onContacto && (
                                <Link to="/como-funciona#verificado" className="py-2 text-sm text-blue-700 underline">¿Qué significa?</Link>
                            )}
                        </div>
                    )}
                    <p className="text-gray-600">
                        {TIPOS_LUGAR[lugar.tipo] || 'Lugar deportivo'}
                        {lugar.accesible && <span> · Accesible</span>}
                    </p>
                    {lugar.descripcion && <p className="text-gray-800 whitespace-pre-line">{lugar.descripcion}</p>}
                </div>
            </section>

            {tieneContacto && (
            <section className="bg-white rounded-3xl shadow-xl p-6">
                <h2 className="text-lg font-bold text-blue-900 mb-3">Contacto</h2>
                <dl className="flex flex-col gap-2">
                    {ubicacion && <Dato etiqueta="Dirección">{ubicacion}</Dato>}
                    {telefono && (
                        <Dato etiqueta="Teléfono"><a className="text-blue-700 hover:underline" href={`tel:${telefono.replace(/\s+/g, '')}`} onClick={clic('telefono')}>{telefono}</a></Dato>
                    )}
                    {email && (
                        <Dato etiqueta="Correo"><a className="text-blue-700 hover:underline" href={`mailto:${email}`} onClick={clic('email')}>{email}</a></Dato>
                    )}
                    {web && (
                        <Dato etiqueta="Web"><a className="text-blue-700 hover:underline" href={web} target="_blank" rel="noopener noreferrer" onClick={clic('web')}>{lugar.web}</a></Dato>
                    )}
                    {instagram && (
                        <Dato etiqueta="Instagram"><a className="text-blue-700 hover:underline" href={instagram} target="_blank" rel="noopener noreferrer" onClick={clic('instagram')}>{lugar.instagram_link}</a></Dato>
                    )}
                    {x && (
                        <Dato etiqueta="X"><a className="text-blue-700 hover:underline" href={x} target="_blank" rel="noopener noreferrer" onClick={clic('x')}>{lugar.x_link}</a></Dato>
                    )}
                </dl>
            </section>
            )}

            {tieneCoordenadas && (
                <section className="bg-white rounded-3xl shadow-xl overflow-hidden">
                    <div className="h-72">
                        <MapComponent lugares={[lugar]} selectedPlace={lugar} alto="h-full" />
                    </div>
                </section>
            )}

            <section className="bg-white rounded-3xl shadow-xl p-6">
                <h2 className="text-lg font-bold text-blue-900 mb-3">Oferta deportiva</h2>
                {ofertas.length === 0 ? (
                    <p className="text-gray-600">Este lugar todavía no ha indicado qué deportes ofrece.</p>
                ) : (
                    <ul className="flex flex-col gap-3">
                        {ofertas.map((oferta) => (
                            <li key={oferta.id} className="border border-gray-100 rounded-xl p-3">
                                <p className="font-semibold text-gray-900">{oferta.deporte?.nombre}</p>
                                <p className="text-sm text-gray-600">
                                    {[oferta.tipo_servicio?.nombre, oferta.categoria_edad?.nombre,
                                      oferta.sexo_permitido?.opcion, oferta.tipo_competicion?.nombre]
                                        .filter(Boolean).join(' · ')}
                                </p>
                            </li>
                        ))}
                    </ul>
                )}
            </section>

            {eventos.length > 0 && (
                <section className="bg-white rounded-3xl shadow-xl p-6">
                    <h2 className="text-lg font-bold text-blue-900 mb-3">Eventos</h2>
                    <ul className="flex flex-col gap-3">
                        {eventos.map((evento) => (
                            <li key={evento.id} className="border border-gray-100 rounded-xl p-3 break-words">
                                <p className="font-semibold text-gray-900">{evento.titulo}</p>
                                <p className="text-sm text-gray-600">
                                    {[evento.tipo_evento?.nombre, formatoFecha(evento.fecha_inicio),
                                      evento.es_gratuito ? 'Gratuito' : (evento.precio ? `${evento.precio} €` : '')]
                                        .filter(Boolean).join(' · ')}
                                </p>
                                {evento.descripcion && <p className="text-sm text-gray-800 mt-1">{evento.descripcion}</p>}
                            </li>
                        ))}
                    </ul>
                </section>
            )}

            {servicios.length > 0 && (
                <section className="bg-white rounded-3xl shadow-xl p-6">
                    <h2 className="text-lg font-bold text-blue-900 mb-3">Servicios</h2>
                    <ul className="flex flex-wrap gap-2">
                        {servicios.map((servicio) => (
                            <li key={servicio.id} className="px-3 py-1 rounded-full bg-gray-100 text-gray-800 text-sm">{servicio.nombre}</li>
                        ))}
                    </ul>
                </section>
            )}
        </>
    );
}

export default FichaLugar;
