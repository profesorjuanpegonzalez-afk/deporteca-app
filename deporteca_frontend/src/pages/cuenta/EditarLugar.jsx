import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import appLogo from '../../assets/logo.png';
import { api, erroresPorCampo, textoError } from '../../cuenta/api';
import CompletarFicha from '../../cuenta/CompletarFicha';
import { BloqueEstado } from '../../cuenta/EstadoLugar';
import { Campo, Mensaje, NotaObligatorios, claseBoton, claseBotonSecundario, claseCampo, claseEnlace, claseEnlaceSuelto, useTitulo } from '../../cuenta/ui';
import { FichaContenido } from '../FichaLugar';
import { CabeceraMiEspacio } from './MisLugares';

// Campos de la ficha que el gestor puede cambiar (el resto los lleva el personal desde el admin).
const CAMPOS_TEXTO = ['descripcion', 'telefono', 'email', 'web', 'instagram_link', 'x_link'];

const OFERTA_VACIA = { deporte: '', sexo_permitido: '', categoria_edad: '', tipo_competicion: '', tipo_servicio: '' };

function formularioDesde(lugar) {
    const datos = {};
    CAMPOS_TEXTO.forEach((campo) => { datos[campo] = lugar[campo] || ''; });
    datos.accesible = Boolean(lugar.accesible);
    datos.servicios = Array.isArray(lugar.servicios) ? lugar.servicios : [];
    return datos;
}

function Seccion({ titulo, children }) {
    return (
        <section className="bg-white rounded-3xl shadow-xl p-4 sm:p-6 flex flex-col gap-4">
            <h2 className="text-lg font-bold text-blue-900">{titulo}</h2>
            {children}
        </section>
    );
}

function DatoFijo({ etiqueta, valor }) {
    if (!valor) return null;
    return (
        <div className="flex flex-col sm:flex-row sm:gap-2">
            <dt className="font-semibold text-gray-700 sm:w-28 shrink-0">{etiqueta}</dt>
            <dd className="min-w-0 text-gray-900 break-words">{valor}</dd>
        </div>
    );
}

/**
 * /cuenta/lugar/:id: el gestor edita la ficha de su lugar, su logo y sus ofertas (#73),
 * con /api/mi-lugar/. Los cambios se publican al momento (sin nueva revisión).
 */
function EditarLugar({ catalogos }) {
    const { id } = useParams();
    const location = useLocation();
    const [lugar, setLugar] = useState(null);
    const [estado, setEstado] = useState('cargando'); // cargando | ok | no-encontrado | error
    const [form, setForm] = useState(null);
    const [errores, setErrores] = useState({});
    const [mensaje, setMensaje] = useState(null);
    const [guardando, setGuardando] = useState(false);
    const [serviciosCatalogo, setServiciosCatalogo] = useState([]);
    const [ofertas, setOfertas] = useState([]);
    const [verPrevia, setVerPrevia] = useState(false);

    useTitulo(lugar ? `${lugar.nombre} · Mi espacio` : 'Mi espacio');

    const cargarOfertas = useCallback(async () => {
        const { status, datos } = await api(`/mi-lugar/${encodeURIComponent(id)}/ofertas/`);
        if (status === 200 && Array.isArray(datos)) {
            setOfertas(datos);
            // «Completa tu ficha» cuenta las ofertas activas.
            setLugar((previo) => previo && { ...previo, ofertas_activas: datos.filter((o) => o.activa).length });
        }
    }, [id]);

    useEffect(() => {
        let cancelado = false;
        setEstado('cargando');
        api(`/mi-lugar/${encodeURIComponent(id)}/`)
            .then(({ status, datos }) => {
                if (cancelado) return;
                if (status === 404) { setEstado('no-encontrado'); return; }
                if (status !== 200) throw new Error(`HTTP ${status}`);
                setLugar(datos);
                setForm(formularioDesde(datos));
                setEstado('ok');
            })
            .catch(() => { if (!cancelado) setEstado('error'); });
        api('/servicios/').then(({ status, datos }) => {
            if (!cancelado && status === 200 && Array.isArray(datos)) setServiciosCatalogo(datos);
        }).catch(() => {});
        cargarOfertas().catch(() => {});
        return () => { cancelado = true; };
    }, [id, cargarOfertas]);

    // Los pasos de «Completa tu ficha» enlazan a un campo (#descripcion, #logo…): se deja el cursor
    // en él. `location.key` cambia en cada clic, así que funciona también al repetir el mismo enlace.
    useEffect(() => {
        if (estado !== 'ok' || !location.hash) return;
        const campo = document.getElementById(location.hash.slice(1));
        if (!campo) return;
        campo.scrollIntoView({ block: 'center' }); // centrado: arriba lo taparía el menú fijo
        campo.focus({ preventScroll: true });
    }, [estado, location.hash, location.key]);

    // Vista previa: la ficha pública con lo que hay en el formulario (aunque no esté guardado).
    const previa = useMemo(() => {
        if (!lugar || !form) return null;
        const nombre = (lista, valor) => lista.find((x) => x.id === valor)?.nombre;
        return {
            ...lugar,
            ...form,
            servicios: serviciosCatalogo.filter((s) => form.servicios.includes(s.id)),
            ofertas_deportivas: ofertas.filter((o) => o.activa).map((o) => ({
                id: o.id,
                deporte: { nombre: o.deporte_nombre || nombre(catalogos.deportes, o.deporte) },
                tipo_servicio: o.tipo_servicio_nombre ? { nombre: o.tipo_servicio_nombre } : null,
                categoria_edad: o.categoria_edad_nombre ? { nombre: o.categoria_edad_nombre } : null,
                sexo_permitido: o.sexo_permitido_nombre ? { opcion: o.sexo_permitido_nombre } : null,
                tipo_competicion: o.tipo_competicion_nombre ? { nombre: o.tipo_competicion_nombre } : null,
            })),
            eventos: [],
        };
    }, [lugar, form, serviciosCatalogo, ofertas, catalogos.deportes]);

    if (estado === 'cargando') {
        return <div className="min-h-[50vh] flex items-center justify-center text-gray-600">Cargando…</div>;
    }
    if (estado !== 'ok') {
        return (
            <main className="container mx-auto max-w-4xl p-4 flex flex-col gap-4">
                <h1 className="text-2xl font-bold text-blue-900">
                    {estado === 'no-encontrado' ? 'Lugar no encontrado' : 'No se ha podido cargar el lugar'}
                </h1>
                <p className="text-gray-700">
                    {estado === 'no-encontrado'
                        ? 'Este lugar no existe o no lo gestiona tu cuenta.'
                        : 'Inténtalo de nuevo en unos minutos.'}
                </p>
                <Link to="/cuenta" className={claseEnlace}>Volver a mis lugares</Link>
            </main>
        );
    }

    const cambiar = (e) => {
        const { name, value, type, checked } = e.target;
        setForm((previo) => ({ ...previo, [name]: type === 'checkbox' ? checked : value }));
    };

    const cambiarServicio = (servicioId) => {
        setForm((previo) => ({
            ...previo,
            servicios: previo.servicios.includes(servicioId)
                ? previo.servicios.filter((s) => s !== servicioId)
                : [...previo.servicios, servicioId],
        }));
    };

    const tomarRespuesta = (datos) => {
        setLugar(datos);
        setForm(formularioDesde(datos));
    };

    const guardar = async (e) => {
        e.preventDefault();
        setGuardando(true);
        setMensaje(null);
        setErrores({});
        try {
            const cuerpo = { accesible: form.accesible, servicios: form.servicios };
            // Vacío = null (así se borra un dato); los campos con formato (web, correo…) no aceptan ''.
            CAMPOS_TEXTO.forEach((campo) => { cuerpo[campo] = form[campo].trim() || null; });
            const respuesta = await api(`/mi-lugar/${lugar.id}/`, { method: 'PATCH', body: cuerpo });
            if (respuesta.status === 200) {
                tomarRespuesta(respuesta.datos);
                setMensaje({
                    tipo: 'ok',
                    texto: respuesta.datos.puede_publicar_contenido
                        ? 'Cambios guardados. Ya se ven en tu ficha pública.'
                        : 'Cambios guardados. Se verán cuando tu lugar salga en la web.',
                });
            } else if (respuesta.status === 400) {
                setErrores(erroresPorCampo(respuesta.datos));
                setMensaje({ tipo: 'error', texto: 'Revisa los campos marcados.' });
            } else {
                setMensaje({ tipo: 'error', texto: textoError(respuesta, 'No se han podido guardar los cambios.') });
            }
        } catch (error) {
            setMensaje({ tipo: 'error', texto: 'No se ha podido conectar. Inténtalo de nuevo en unos minutos.' });
        } finally {
            setGuardando(false);
        }
    };

    return (
        <main className="container mx-auto max-w-4xl p-4 flex flex-col gap-6">
            <CabeceraMiEspacio>
                <Link to="/cuenta" className={claseEnlaceSuelto}>← Mis lugares</Link>
            </CabeceraMiEspacio>

            <Seccion titulo={lugar.nombre}>
                <BloqueEstado lugar={lugar} />
                <CompletarFicha lugar={lugar} />
                <dl className="flex flex-col gap-2 text-sm">
                    <DatoFijo etiqueta="CIF / NIF" valor={lugar.cif} />
                    <DatoFijo etiqueta="Dirección" valor={[lugar.direccion, lugar.provincia?.nombre].filter(Boolean).join(' · ')} />
                </dl>
                <p className="text-sm text-gray-600">
                    El nombre, el CIF / NIF, el tipo y la dirección los cambia el equipo de Deporteca:
                    pídelo desde <Link to="/contacto" className={claseEnlace}>Contacto</Link>.
                </p>
                <div className="flex flex-wrap gap-3">
                    <button type="button" className={claseBotonSecundario} onClick={() => setVerPrevia(!verPrevia)} aria-expanded={verPrevia}>
                        {verPrevia ? 'Ocultar vista previa' : 'Vista previa de la ficha'}
                    </button>
                    {lugar.puede_publicar_contenido && (
                        <Link to={`/lugar/${lugar.id}`} className={`${claseEnlaceSuelto} self-center`}>Ver ficha publicada</Link>
                    )}
                </div>
            </Seccion>

            {verPrevia && previa && (
                <div className="flex flex-col gap-6 border-2 border-dashed border-blue-200 rounded-3xl p-2 sm:p-4">
                    <p className="text-sm text-gray-600 text-center">
                        Vista previa: así verá el público tu ficha con los datos de este formulario
                        {lugar.puede_publicar_contenido ? '.' : ', cuando el lugar esté visible.'}
                        {!lugar.verificado && ' El teléfono, el correo y la web solo se muestran cuando el lugar está verificado (cuota al día).'}
                    </p>
                    <FichaContenido lugar={previa} />
                </div>
            )}

            <Seccion titulo="Datos de la ficha">
                <form onSubmit={guardar} className="flex flex-col gap-3">
                    <p className="text-sm text-gray-600">Todos los campos son opcionales, pero cuanto más completa esté la ficha, mejor.</p>
                    <Campo etiqueta="Descripción" ayuda="Qué ofrecéis, horarios, instalaciones…" error={errores.descripcion}>
                        <textarea id="descripcion" name="descripcion" value={form.descripcion} onChange={cambiar} rows={6} placeholder="Ej.: Club de baloncesto con equipos desde los 6 años. Entrenamos de lunes a jueves por la tarde." className={claseCampo} />
                    </Campo>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <Campo etiqueta="Teléfono" error={errores.telefono}>
                            <input id="telefono" name="telefono" type="tel" value={form.telefono} onChange={cambiar} maxLength={20} autoComplete="tel" placeholder="Ej.: 600 123 456" className={claseCampo} />
                        </Campo>
                        <Campo etiqueta="Correo de contacto" error={errores.email}>
                            <input name="email" type="email" value={form.email} onChange={cambiar} placeholder="info@tuclub.es" className={claseCampo} />
                        </Campo>
                        <Campo etiqueta="Web" error={errores.web}>
                            <input name="web" type="url" value={form.web} onChange={cambiar} placeholder="https://www.tuclub.es" className={claseCampo} />
                        </Campo>
                        <Campo etiqueta="Instagram" error={errores.instagram_link}>
                            <input name="instagram_link" type="url" value={form.instagram_link} onChange={cambiar} placeholder="https://instagram.com/tuclub" className={claseCampo} />
                        </Campo>
                        <Campo etiqueta="X (Twitter)" error={errores.x_link}>
                            <input name="x_link" type="url" value={form.x_link} onChange={cambiar} placeholder="https://x.com/tuclub" className={claseCampo} />
                        </Campo>
                    </div>
                    <label className="flex items-center gap-2 py-2">
                        <input type="checkbox" name="accesible" checked={form.accesible} onChange={cambiar} className="h-5 w-5" />
                        <span className="font-semibold text-gray-700">Instalaciones accesibles</span>
                    </label>
                    {serviciosCatalogo.length > 0 && (
                        <fieldset className="flex flex-col gap-2">
                            <legend className="font-semibold text-gray-700 mb-1">Servicios</legend>
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                                {serviciosCatalogo.map((servicio) => (
                                    <label key={servicio.id} className="flex items-center gap-2 py-2">
                                        <input type="checkbox" checked={form.servicios.includes(servicio.id)} onChange={() => cambiarServicio(servicio.id)} className="h-5 w-5" />
                                        <span>{servicio.nombre}</span>
                                    </label>
                                ))}
                            </div>
                            {errores.servicios && <span className="text-sm text-red-700">{errores.servicios}</span>}
                        </fieldset>
                    )}
                    <Mensaje mensaje={mensaje} />
                    <button type="submit" disabled={guardando} className={`${claseBoton} self-start`}>
                        {guardando ? 'Guardando…' : 'Guardar cambios'}
                    </button>
                </form>
            </Seccion>

            {/* Solo cambia el lugar: el formulario puede tener texto sin guardar. */}
            <Logo lugar={lugar} alCambiar={setLugar} />

            <Ofertas lugarId={lugar.id} ofertas={ofertas} recargar={cargarOfertas} catalogos={catalogos} />
        </main>
    );
}

function Logo({ lugar, alCambiar }) {
    const [archivo, setArchivo] = useState(null);
    const [mensaje, setMensaje] = useState(null);
    const [enviando, setEnviando] = useState(false);

    const enviar = async (cuerpo, textoOk) => {
        setEnviando(true);
        setMensaje(null);
        try {
            const respuesta = await api(`/mi-lugar/${lugar.id}/`, { method: 'PATCH', body: cuerpo });
            if (respuesta.status === 200) {
                alCambiar(respuesta.datos);
                setArchivo(null);
                setMensaje({ tipo: 'ok', texto: textoOk });
            } else {
                setMensaje({ tipo: 'error', texto: textoError(respuesta, 'No se ha podido cambiar el logo.') });
            }
        } catch (error) {
            setMensaje({ tipo: 'error', texto: 'No se ha podido conectar. Inténtalo de nuevo en unos minutos.' });
        } finally {
            setEnviando(false);
        }
    };

    const subir = (e) => {
        e.preventDefault();
        if (!archivo) return;
        if (archivo.size > 2 * 1024 * 1024) {
            setMensaje({ tipo: 'error', texto: 'El logo no puede pasar de 2 MB.' });
            return;
        }
        const datos = new FormData();
        datos.append('logo', archivo);
        enviar(datos, 'Logo actualizado.');
    };

    return (
        <Seccion titulo="Logo">
            <form onSubmit={subir} className="flex flex-col sm:flex-row gap-4 sm:items-center">
                <img
                    src={lugar.logo || appLogo}
                    alt=""
                    className="h-24 w-24 rounded-full object-cover border border-gray-200 shrink-0 self-center"
                    onError={(e) => { e.target.onerror = null; e.target.src = appLogo; }}
                />
                <div className="flex flex-col gap-2 min-w-0">
                    {lugar.tiene_logo && !lugar.logo && (
                        <p className="text-sm text-gray-700">Tu ficha ya tiene un logo, puesto por el equipo de Deporteca. Si subes otro, lo sustituye.</p>
                    )}
                    <input
                        id="logo"
                        type="file"
                        accept="image/png,image/jpeg,image/webp,image/gif"
                        onChange={(e) => setArchivo(e.target.files[0] || null)}
                        className="text-sm max-w-full p-2 rounded-lg focus:outline focus:outline-2 focus:outline-blue-700"
                        aria-label="Elegir imagen del logo"
                    />
                    <span className="text-sm text-gray-500">Imagen PNG, JPG, WebP o GIF de hasta 2 MB. Mejor cuadrada.</span>
                    <div className="flex flex-wrap gap-3">
                        <button type="submit" disabled={!archivo || enviando} className={claseBoton}>Subir logo</button>
                        {lugar.logo && (
                            <button type="button" disabled={enviando} className={claseBotonSecundario} onClick={() => enviar({ logo: null }, 'Logo quitado.')}>
                                Quitar logo
                            </button>
                        )}
                    </div>
                </div>
            </form>
            <Mensaje mensaje={mensaje} />
        </Seccion>
    );
}

function Selector({ id, etiqueta, name, valor, opciones, onChange, requerido = false, textoVacio = 'Cualquiera' }) {
    return (
        <Campo etiqueta={etiqueta} requerido={requerido}>
            <select id={id} name={name} value={valor} onChange={onChange} required={requerido} className={claseCampo}>
                <option value="">{requerido ? 'Elige…' : textoVacio}</option>
                {opciones.map((o) => <option key={o.id} value={o.id}>{o.nombre}</option>)}
            </select>
        </Campo>
    );
}

function Ofertas({ lugarId, ofertas, recargar, catalogos }) {
    const [nueva, setNueva] = useState(OFERTA_VACIA);
    const [mensaje, setMensaje] = useState(null);
    const [ocupado, setOcupado] = useState(false);

    const ejecutar = async (accion, textoOk) => {
        setOcupado(true);
        setMensaje(null);
        try {
            const respuesta = await accion();
            if (respuesta.status >= 200 && respuesta.status < 300) {
                await recargar();
                if (textoOk) setMensaje({ tipo: 'ok', texto: textoOk });
                return true;
            }
            setMensaje({ tipo: 'error', texto: textoError(respuesta, 'No se ha podido guardar la oferta.') });
        } catch (error) {
            setMensaje({ tipo: 'error', texto: 'No se ha podido conectar. Inténtalo de nuevo en unos minutos.' });
        } finally {
            setOcupado(false);
        }
        return false;
    };

    const cambiar = (e) => setNueva((previo) => ({ ...previo, [e.target.name]: e.target.value }));

    const crear = async (e) => {
        e.preventDefault();
        const cuerpo = {};
        Object.entries(nueva).forEach(([campo, valor]) => { cuerpo[campo] = valor ? Number(valor) : null; });
        const ok = await ejecutar(
            () => api(`/mi-lugar/${lugarId}/ofertas/`, { method: 'POST', body: cuerpo }),
            'Oferta añadida.',
        );
        if (ok) setNueva(OFERTA_VACIA);
    };

    const alternar = (oferta) => ejecutar(
        () => api(`/mi-lugar/${lugarId}/ofertas/${oferta.id}/`, { method: 'PATCH', body: { activa: !oferta.activa } }),
        oferta.activa ? 'Oferta pausada: ya no se muestra.' : 'Oferta activada.',
    );

    const borrar = (oferta) => {
        if (!window.confirm(`¿Borrar la oferta de ${oferta.deporte_nombre}?`)) return;
        ejecutar(() => api(`/mi-lugar/${lugarId}/ofertas/${oferta.id}/`, { method: 'DELETE' }), 'Oferta borrada.');
    };

    return (
        <Seccion titulo="Oferta deportiva">
            {ofertas.length === 0 ? (
                <p className="text-gray-600">Todavía no hay ofertas. Añade la primera abajo.</p>
            ) : (
                <ul className="flex flex-col gap-3">
                    {ofertas.map((oferta) => (
                        <li key={oferta.id} className="border border-gray-100 rounded-xl p-3 flex flex-col sm:flex-row sm:items-center gap-3">
                            <div className="grow min-w-0">
                                <p className="font-semibold text-gray-900">
                                    {oferta.deporte_nombre}
                                    {!oferta.activa && <span className="ml-2 text-sm font-normal text-gray-500">(pausada)</span>}
                                </p>
                                <p className="text-sm text-gray-600">
                                    {[oferta.tipo_servicio_nombre, oferta.categoria_edad_nombre, oferta.sexo_permitido_nombre,
                                        oferta.tipo_competicion_nombre].filter(Boolean).join(' · ') || 'Para todos'}
                                </p>
                            </div>
                            <div className="flex gap-2 shrink-0">
                                <button type="button" disabled={ocupado} className={claseBotonSecundario} onClick={() => alternar(oferta)}>
                                    {oferta.activa ? 'Pausar' : 'Activar'}
                                </button>
                                <button type="button" disabled={ocupado} className="px-4 py-2 rounded-xl bg-red-50 text-red-800 font-semibold hover:bg-red-100 transition-colors disabled:opacity-60" onClick={() => borrar(oferta)}>
                                    Borrar
                                </button>
                            </div>
                        </li>
                    ))}
                </ul>
            )}

            <form onSubmit={crear} className="flex flex-col gap-3 border-t border-gray-100 pt-4">
                <h3 className="font-semibold text-blue-900">Añadir una oferta</h3>
                <NotaObligatorios />
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <Selector id="oferta" etiqueta="Deporte" name="deporte" valor={nueva.deporte} opciones={catalogos.deportes} onChange={cambiar} requerido />
                    <Selector etiqueta="Tipo de servicio" name="tipo_servicio" valor={nueva.tipo_servicio} opciones={catalogos.tiposServicio} onChange={cambiar} />
                    <Selector etiqueta="Edad" name="categoria_edad" valor={nueva.categoria_edad} opciones={catalogos.edadOptions} onChange={cambiar} />
                    <Selector etiqueta="Sexo" name="sexo_permitido" valor={nueva.sexo_permitido} opciones={catalogos.sexoOptions} onChange={cambiar} />
                    <Selector etiqueta="Competición" name="tipo_competicion" valor={nueva.tipo_competicion} opciones={catalogos.tipoCompeticionOptions} onChange={cambiar} />
                </div>
                <Mensaje mensaje={mensaje} />
                <button type="submit" disabled={ocupado} className={`${claseBoton} self-start`}>Añadir oferta</button>
            </form>
        </Seccion>
    );
}

export default EditarLugar;
