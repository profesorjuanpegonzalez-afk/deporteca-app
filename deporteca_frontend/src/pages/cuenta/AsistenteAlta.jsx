import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api, auth, erroresPorCampo, pasoPendiente, textoError } from '../../cuenta/api';
import { useSesion } from '../../cuenta/sesion';
import { Asterisco, Campo, Mensaje, NotaObligatorios, NotaPrivacidad, claseBoton, claseBotonSecundario, claseCampo, claseEnlace, claseEnlaceSuelto, useTitulo } from '../../cuenta/ui';

/**
 * Alta guiada de un lugar en 3 pasos (#32): cuenta del gestor → información deportiva → ubicación.
 * El paso 1 crea la cuenta (allauth, código por correo) o usa la sesión abierta; al terminar,
 * POST /api/altas/ crea el lugar pendiente de revisión y lleva al gestor a «Mi espacio».
 */

const ERROR_RED = 'No se ha podido conectar. Inténtalo de nuevo en unos minutos.';
const PASOS = ['Tu cuenta', 'Información deportiva', 'Ubicación'];

// Campos de cada paso, para volver al paso correcto si el servidor rechaza alguno.
const CAMPOS_PASO_2 = ['nombre_contacto', 'entidad', 'cif', 'tipo', 'deportes', 'descripcion', 'telefono', 'web', 'instagram_link', 'x_link'];

const DATOS_INICIALES = {
    nombre_contacto: '',
    entidad: '',
    cif: '',
    tipo: '', // se elige: después solo lo puede cambiar el equipo
    deportes: [],
    descripcion: '',
    telefono: '',
    web: '',
    instagram_link: '',
    x_link: '',
    direccion: '',
    comunidad_autonoma: '',
    provincia: '',
    latitud: null,
    longitud: null,
};

const normalizar = (texto) => (texto || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();

/** Busca en la dirección de Nominatim («…, Madrid, Comunidad de Madrid, 28013, España») una provincia del catálogo. */
export function provinciaDeDireccion(direccion, provincias) {
    const trozos = (direccion || '').split(',').map(normalizar);
    return provincias.find((p) => {
        const nombres = (p.nombre || '').split('/').map(normalizar).filter(Boolean);
        return nombres.some((n) => trozos.includes(n));
    }) || null;
}

function Progreso({ paso }) {
    return (
        <ol className="grid grid-cols-3 gap-2" aria-label="Pasos del alta">
            {PASOS.map((titulo, i) => {
                const numero = i + 1;
                const estado = numero < paso ? 'hecho' : numero === paso ? 'actual' : 'pendiente';
                const colorBarra = estado === 'pendiente' ? 'bg-gray-300' : 'bg-blue-700';
                return (
                    <li key={titulo} className="flex flex-col gap-1" aria-current={estado === 'actual' ? 'step' : undefined}>
                        <span className={`h-2 rounded-full ${colorBarra}`} />
                        <span className={`text-xs sm:text-sm ${estado === 'actual' ? 'font-bold text-blue-900' : 'text-gray-600'}`}>
                            {numero}. {titulo}
                        </span>
                    </li>
                );
            })}
        </ol>
    );
}

/** Paso 1: crear la cuenta y confirmar el correo con el código, o seguir con la sesión abierta. */
function PasoCuenta({ onSiguiente }) {
    const { usuario, actualizar, fijarDesdeRespuesta } = useSesion();
    const [fase, setFase] = useState('datos'); // 'datos' | 'codigo'
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [repetida, setRepetida] = useState('');
    const [codigo, setCodigo] = useState('');
    const [enviando, setEnviando] = useState(false);
    const [mensaje, setMensaje] = useState(null);

    // Si se recarga la página con el código pendiente, allauth lo recuerda en la sesión: seguir ahí.
    useEffect(() => {
        if (usuario) return undefined;
        let cancelado = false;
        auth('/auth/session')
            .then((respuesta) => {
                if (!cancelado && respuesta.status === 401 && pasoPendiente(respuesta.datos, 'verify_email')) setFase('codigo');
            })
            .catch(() => {});
        return () => { cancelado = true; };
    }, [usuario]);

    if (usuario) {
        return (
            <div className="flex flex-col gap-4">
                <p className="text-gray-700">
                    Vas a registrar el lugar con la cuenta <strong className="break-all">{usuario.email}</strong>.
                    Desde ella podrás editar la ficha en «Mi espacio».
                </p>
                <div className="flex justify-end">
                    <button type="button" className={claseBoton} onClick={onSiguiente}>Siguiente</button>
                </div>
            </div>
        );
    }

    const crear = async (e) => {
        e.preventDefault();
        if (password !== repetida) {
            setMensaje({ tipo: 'error', texto: 'Las dos contraseñas no coinciden.' });
            return;
        }
        setEnviando(true);
        setMensaje(null);
        try {
            await actualizar(); // cookie csrftoken
            const respuesta = await auth('/auth/signup', { method: 'POST', body: { email, password } });
            if (respuesta.status === 401 && pasoPendiente(respuesta.datos, 'verify_email')) {
                setFase('codigo');
            } else if (respuesta.status === 200) {
                fijarDesdeRespuesta(respuesta);
                onSiguiente();
            } else {
                setMensaje({ tipo: 'error', texto: textoError(respuesta) });
            }
        } catch (error) {
            setMensaje({ tipo: 'error', texto: ERROR_RED });
        } finally {
            setEnviando(false);
        }
    };

    const confirmar = async (e) => {
        e.preventDefault();
        setEnviando(true);
        setMensaje(null);
        try {
            const respuesta = await auth('/auth/email/verify', { method: 'POST', body: { key: codigo.trim() } });
            if (respuesta.status === 200) {
                fijarDesdeRespuesta(respuesta);
                onSiguiente();
            } else if (respuesta.status === 401 || respuesta.status === 409) {
                // Correo confirmado pero sin sesión (o código de otro navegador): entrar y volver aquí.
                setMensaje({ tipo: 'error', texto: 'No se ha podido abrir la sesión. Entra con tu correo y contraseña para seguir con el alta.' });
            } else {
                setMensaje({ tipo: 'error', texto: textoError(respuesta, 'El código no es correcto o ha caducado.') });
            }
        } catch (error) {
            setMensaje({ tipo: 'error', texto: ERROR_RED });
        } finally {
            setEnviando(false);
        }
    };

    const reenviar = async () => {
        setMensaje(null);
        try {
            const respuesta = await auth('/auth/email/verify/resend', { method: 'POST' });
            if (respuesta.status === 200) setMensaje({ tipo: 'ok', texto: 'Te hemos enviado un código nuevo.' });
            else setMensaje({ tipo: 'error', texto: textoError(respuesta, 'No se ha podido reenviar el código.') });
        } catch (error) {
            setMensaje({ tipo: 'error', texto: ERROR_RED });
        }
    };

    const enlaceEntrar = (
        <span className="text-sm text-gray-700">
            ¿Ya tienes cuenta? <Link to="/cuenta/entrar" state={{ siguiente: '/cuenta/alta' }} className={claseEnlace}>Entra</Link> y vuelve aquí.
        </span>
    );

    if (fase === 'codigo') {
        return (
            <form onSubmit={confirmar} className="flex flex-col gap-3">
                <p className="text-gray-700">
                    {email ? <>Hemos enviado un código a <strong className="break-all">{email}</strong>.</> : 'Te hemos enviado un código por correo.'}
                    {' '}Escríbelo aquí para confirmar el correo.
                </p>
                <Campo etiqueta="Código">
                    <input
                        value={codigo}
                        onChange={(e) => setCodigo(e.target.value)}
                        required
                        autoComplete="one-time-code"
                        autoCapitalize="characters"
                        className={`${claseCampo} tracking-widest text-lg`}
                    />
                </Campo>
                <Mensaje mensaje={mensaje} />
                <div className="flex flex-col-reverse sm:flex-row sm:justify-between gap-3">
                    <button type="button" onClick={reenviar} className={`${claseEnlaceSuelto} self-start text-sm`}>Enviar otro código</button>
                    <button type="submit" disabled={enviando} className={claseBoton}>{enviando ? 'Comprobando…' : 'Confirmar y seguir'}</button>
                </div>
                {enlaceEntrar}
            </form>
        );
    }

    return (
        <form onSubmit={crear} className="flex flex-col gap-3">
            <p className="text-gray-700">
                Primero, la cuenta con la que gestionarás la ficha. Te enviaremos un código al correo para confirmarlo.
            </p>
            <NotaObligatorios />
            <Campo etiqueta="Correo" requerido>
                <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" placeholder="nombre@ejemplo.es" className={claseCampo} />
            </Campo>
            <Campo etiqueta="Contraseña" requerido ayuda="Al menos 8 caracteres, que no sea solo números ni una contraseña muy común.">
                <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} autoComplete="new-password" className={claseCampo} />
            </Campo>
            <Campo etiqueta="Repite la contraseña" requerido>
                <input type="password" value={repetida} onChange={(e) => setRepetida(e.target.value)} required minLength={8} autoComplete="new-password" className={claseCampo} />
            </Campo>
            <NotaPrivacidad cuenta />
            <Mensaje mensaje={mensaje} />
            <div className="flex justify-end">
                <button type="submit" disabled={enviando} className={claseBoton}>{enviando ? 'Creando…' : 'Crear cuenta y seguir'}</button>
            </div>
            {enlaceEntrar}
        </form>
    );
}

/** Paso 2: quién sois y qué deportes ofrecéis. */
function PasoDeportes({ datos, cambiar, errores, catalogos, onAtras, onSiguiente }) {
    const [faltaDeporte, setFaltaDeporte] = useState(false);
    const grupoDeportes = useRef(null);
    const tipos = catalogos.tiposLugar.length ? catalogos.tiposLugar : [{ id: 'otro', nombre: 'Otro' }];

    const alternarDeporte = (id) => {
        const lista = datos.deportes.includes(id) ? datos.deportes.filter((d) => d !== id) : [...datos.deportes, id];
        cambiar({ deportes: lista });
        setFaltaDeporte(false);
    };

    const seguir = (e) => {
        e.preventDefault();
        if (!datos.deportes.length) {
            setFaltaDeporte(true);
            grupoDeportes.current?.scrollIntoView({ block: 'center' });
            return;
        }
        onSiguiente();
    };

    const campoTexto = (name, etiqueta, props = {}) => (
        <Campo etiqueta={etiqueta} error={errores[name]} ayuda={props.ayuda} requerido={props.required}>
            <input
                name={name}
                value={datos[name]}
                onChange={(e) => cambiar({ [name]: e.target.value })}
                className={claseCampo}
                type={props.type || 'text'}
                required={props.required}
                maxLength={props.maxLength}
                placeholder={props.placeholder}
                autoComplete={props.autoComplete}
            />
        </Campo>
    );

    return (
        <form onSubmit={seguir} className="flex flex-col gap-4">
            <NotaObligatorios />
            <div className="grid gap-3 sm:grid-cols-2">
                {campoTexto('entidad', 'Nombre del lugar o entidad', { required: true, maxLength: 200, autoComplete: 'organization', placeholder: 'Ej.: Club Deportivo Norte' })}
                {campoTexto('cif', 'CIF / NIF', { required: true, maxLength: 20, placeholder: 'Ej.: B12345678', ayuda: 'El identificador fiscal de la entidad o del autónomo.' })}
                <Campo etiqueta="Tipo de lugar" requerido error={errores.tipo}>
                    <select value={datos.tipo} onChange={(e) => cambiar({ tipo: e.target.value })} required className={claseCampo}>
                        <option value="">Elige el tipo de lugar</option>
                        {tipos.map((t) => <option key={t.id} value={t.id}>{t.nombre}</option>)}
                    </select>
                </Campo>
                {campoTexto('nombre_contacto', 'Persona de contacto', { required: true, maxLength: 100, autoComplete: 'name', placeholder: 'Ej.: Ana García' })}
                {campoTexto('telefono', 'Teléfono (opcional)', { type: 'tel', maxLength: 20, autoComplete: 'tel', placeholder: 'Ej.: 600 123 456' })}
                {campoTexto('web', 'Web (opcional)', { type: 'url', maxLength: 200, placeholder: 'https://www.tuclub.es' })}
                {campoTexto('instagram_link', 'Instagram (opcional)', { type: 'url', maxLength: 200, placeholder: 'https://instagram.com/tuclub' })}
                {campoTexto('x_link', 'X / Twitter (opcional)', { type: 'url', maxLength: 200, placeholder: 'https://x.com/tuclub' })}
            </div>

            <fieldset ref={grupoDeportes} className="flex flex-col gap-2">
                <legend className="font-semibold text-gray-700 mb-1">Deportes que ofrecéis<Asterisco /><span className="sr-only"> (elige al menos uno)</span></legend>
                {catalogos.deportes.length === 0 && <p className="text-sm text-gray-500">Cargando deportes…</p>}
                <div className="flex flex-wrap gap-2">
                    {catalogos.deportes.map((d) => {
                        const marcado = datos.deportes.includes(d.id);
                        return (
                            <label
                                key={d.id}
                                className={`cursor-pointer select-none rounded-full border px-4 py-2.5 text-sm ${marcado ? 'bg-blue-700 border-blue-700 text-white' : 'bg-white border-gray-300 text-gray-800 hover:border-blue-700'}`}
                            >
                                <input type="checkbox" className="sr-only" checked={marcado} onChange={() => alternarDeporte(d.id)} />
                                {d.nombre}
                            </label>
                        );
                    })}
                </div>
                <span className="text-sm text-gray-500">Luego, en «Mi espacio», puedes detallar cada oferta (edad, sexo, competición…).</span>
                {(errores.deportes || faltaDeporte) && (
                    <span role="alert" className="text-sm text-red-700">{errores.deportes || 'Elige al menos un deporte.'}</span>
                )}
            </fieldset>

            <Campo etiqueta="Presentación (opcional)" error={errores.descripcion} ayuda={`${datos.descripcion.length}/2000 · Qué hacéis, horarios, instalaciones…`}>
                <textarea
                    value={datos.descripcion}
                    onChange={(e) => cambiar({ descripcion: e.target.value })}
                    maxLength={2000}
                    rows={4}
                    placeholder="Ej.: Club de baloncesto con equipos desde los 6 años. Entrenamos de lunes a jueves por la tarde."
                    className={claseCampo}
                />
            </Campo>

            <div className="flex justify-between gap-3">
                <button type="button" className={claseBotonSecundario} onClick={onAtras}>Atrás</button>
                <button type="submit" className={claseBoton}>Siguiente</button>
            </div>
        </form>
    );
}

/** Paso 3: dirección, con sugerencias que rellenan las coordenadas y, si coincide, la provincia. */
function PasoUbicacion({ datos, cambiar, errores, catalogos, enviando, mensaje, onAtras, onTerminar }) {
    const [busqueda, setBusqueda] = useState(datos.direccion);
    const [sugerencias, setSugerencias] = useState(null);
    const [buscando, setBuscando] = useState(false);
    const [aviso, setAviso] = useState(null);
    const [faltan, setFaltan] = useState({}); // { direccion, provincia }: lo que falta para terminar

    const provincias = useMemo(
        () => (datos.comunidad_autonoma
            ? catalogos.provincias.filter((p) => String(p.comunidad_autonoma_id) === String(datos.comunidad_autonoma))
            : catalogos.provincias),
        [catalogos.provincias, datos.comunidad_autonoma],
    );

    const buscar = async () => {
        const texto = busqueda.trim();
        if (texto.length < 4) {
            setAviso({ tipo: 'error', texto: 'Escribe la dirección completa: calle, número y localidad.' });
            return;
        }
        setBuscando(true);
        setAviso(null);
        setSugerencias(null);
        try {
            const { status, datos: lista } = await api(`/address-suggestions/search/?query=${encodeURIComponent(texto)}`);
            if (status === 200 && Array.isArray(lista)) {
                setSugerencias(lista);
                if (!lista.length) setAviso({ tipo: 'info', texto: 'No hemos encontrado esa dirección. Prueba a escribirla de otra forma (sin piso ni puerta).' });
            } else {
                setAviso({ tipo: 'error', texto: textoError({ status, datos: lista }, 'No se ha podido buscar la dirección. Inténtalo de nuevo en unos minutos.') });
            }
        } catch (error) {
            setAviso({ tipo: 'error', texto: ERROR_RED });
        } finally {
            setBuscando(false);
        }
    };

    const elegir = (s) => {
        const provincia = provinciaDeDireccion(s.address, catalogos.provincias);
        cambiar({
            direccion: s.address.slice(0, 255),
            latitud: Number(Number(s.latitude).toFixed(6)),
            longitud: Number(Number(s.longitude).toFixed(6)),
            ...(provincia ? { provincia: String(provincia.id), comunidad_autonoma: String(provincia.comunidad_autonoma_id) } : {}),
        });
        setBusqueda(s.address);
        setSugerencias(null);
        setAviso(null);
        setFaltan({});
    };

    const escribir = (valor) => {
        setBusqueda(valor);
        setFaltan({});
        // Otra dirección: las coordenadas anteriores ya no valen.
        cambiar({ direccion: valor, latitud: null, longitud: null });
    };

    const terminar = (e) => {
        e.preventDefault();
        setAviso(null);
        if (!datos.direccion.trim()) {
            setFaltan({ direccion: 'Escribe la dirección del lugar.' });
            return;
        }
        if (datos.latitud === null) {
            setFaltan({ direccion: 'Pulsa «Buscar» y elige tu dirección en la lista para situar el lugar en el mapa.' });
            return;
        }
        if (!datos.provincia) {
            setFaltan({ provincia: 'Elige la provincia.' });
            return;
        }
        setFaltan({});
        onTerminar();
    };

    return (
        <form onSubmit={terminar} className="flex flex-col gap-4">
            <NotaObligatorios />
            <Campo etiqueta="Dirección de las instalaciones" requerido error={faltan.direccion || errores.direccion || errores.latitud} ayuda="Calle, número y localidad. Pulsa «Buscar» y elige la tuya.">
                <div className="flex gap-2">
                    <input
                        value={busqueda}
                        onChange={(e) => escribir(e.target.value)}
                        onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); buscar(); } }}
                        maxLength={255}
                        aria-required="true"
                        placeholder="Ej.: Calle Mayor 1, Madrid"
                        autoComplete="street-address"
                        className={claseCampo}
                    />
                    <button type="button" onClick={buscar} disabled={buscando} className={`${claseBotonSecundario} shrink-0`}>
                        {buscando ? 'Buscando…' : 'Buscar'}
                    </button>
                </div>
            </Campo>

            {sugerencias && sugerencias.length > 0 && (
                <ul className="flex flex-col gap-2" aria-label="Direcciones encontradas">
                    {sugerencias.map((s) => (
                        <li key={`${s.latitude},${s.longitude},${s.address}`}>
                            <button
                                type="button"
                                onClick={() => elegir(s)}
                                className="w-full text-left rounded-lg border border-gray-300 bg-white px-3 py-2.5 text-sm hover:border-blue-700 hover:bg-blue-50"
                            >
                                {s.address}
                            </button>
                        </li>
                    ))}
                </ul>
            )}

            {datos.latitud !== null && (
                <p className="rounded-lg p-3 text-sm bg-emerald-50 text-emerald-800" role="status">
                    Ubicación encontrada. Ya sabemos dónde va tu lugar en el mapa.
                </p>
            )}

            <div className="grid gap-3 sm:grid-cols-2">
                <Campo etiqueta="Comunidad autónoma (opcional)" error={errores.comunidad_autonoma}>
                    <select
                        value={datos.comunidad_autonoma}
                        onChange={(e) => cambiar({ comunidad_autonoma: e.target.value, provincia: '' })}
                        className={claseCampo}
                    >
                        <option value="">Todas</option>
                        {catalogos.comunidadesAutonomas.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
                    </select>
                </Campo>
                <Campo etiqueta="Provincia" requerido error={faltan.provincia || errores.provincia}>
                    <select
                        aria-required="true"
                        value={datos.provincia}
                        onChange={(e) => {
                            const p = catalogos.provincias.find((x) => String(x.id) === e.target.value);
                            setFaltan({});
                            cambiar({ provincia: e.target.value, ...(p ? { comunidad_autonoma: String(p.comunidad_autonoma_id) } : {}) });
                        }}
                        className={claseCampo}
                    >
                        <option value="">Elige la provincia</option>
                        {provincias.map((p) => <option key={p.id} value={p.id}>{p.nombre}</option>)}
                    </select>
                </Campo>
            </div>

            <Mensaje mensaje={aviso || mensaje} />
            <p className="text-sm text-gray-600">
                Al terminar, el equipo de Deporteca revisará el alta. Mientras tanto el lugar no sale en el buscador, pero ya puedes completar su ficha.
            </p>
            <div className="flex justify-between gap-3">
                <button type="button" className={claseBotonSecundario} onClick={onAtras} disabled={enviando}>Atrás</button>
                <button type="submit" className={claseBoton} disabled={enviando}>{enviando ? 'Enviando…' : 'Terminar el alta'}</button>
            </div>
        </form>
    );
}

/** /cuenta/alta: el asistente completo. */
export default function AsistenteAlta({ catalogos }) {
    useTitulo('Registrar un lugar');
    const navigate = useNavigate();
    const { cargando, usuario } = useSesion();
    const [paso, setPaso] = useState(1);
    const [datos, setDatos] = useState(DATOS_INICIALES);
    const [errores, setErrores] = useState({});
    const [enviando, setEnviando] = useState(false);
    const [mensaje, setMensaje] = useState(null);
    const arriba = useRef(null);

    // En móvil, cada paso empieza arriba.
    useEffect(() => {
        if (arriba.current?.scrollIntoView) arriba.current.scrollIntoView({ block: 'start' });
    }, [paso]);

    // Sin sesión no se puede pasar del paso 1 (p. ej. si se cierra la sesión en otra pestaña).
    useEffect(() => {
        if (!cargando && !usuario && paso > 1) setPaso(1);
    }, [cargando, usuario, paso]);

    const cambiar = (cambios) => {
        setDatos((prev) => ({ ...prev, ...cambios }));
        setErrores((prev) => {
            const siguiente = { ...prev };
            Object.keys(cambios).forEach((k) => { delete siguiente[k]; });
            return siguiente;
        });
    };

    const terminar = async () => {
        setEnviando(true);
        setMensaje(null);
        const cuerpo = {
            ...datos,
            nombre_contacto: datos.nombre_contacto.trim(),
            entidad: datos.entidad.trim(),
            cif: datos.cif.trim(),
            comunidad_autonoma: datos.comunidad_autonoma ? Number(datos.comunidad_autonoma) : null,
            provincia: datos.provincia ? Number(datos.provincia) : null,
        };
        try {
            const respuesta = await api('/altas/', { method: 'POST', body: cuerpo });
            if (respuesta.status === 201) {
                navigate('/cuenta', {
                    replace: true,
                    state: {
                        aviso: `Hemos recibido el alta de «${respuesta.datos?.nombre || cuerpo.entidad}». Está en revisión: te avisaremos cuando salga en Deporteca.`,
                        lugarNuevo: respuesta.datos?.id,
                    },
                });
                return;
            }
            if (respuesta.status === 400) {
                const porCampo = erroresPorCampo(respuesta.datos);
                setErrores(porCampo);
                if (Object.keys(porCampo).some((c) => CAMPOS_PASO_2.includes(c))) setPaso(2);
                setMensaje({ tipo: 'error', texto: 'Revisa los campos marcados.' });
            } else if (respuesta.status === 401 || respuesta.status === 403) {
                setPaso(1);
            } else {
                setMensaje({ tipo: 'error', texto: textoError(respuesta) });
            }
        } catch (error) {
            setMensaje({ tipo: 'error', texto: ERROR_RED });
        } finally {
            setEnviando(false);
        }
    };

    let contenido;
    if (cargando) {
        contenido = <p className="text-gray-600">Cargando…</p>;
    } else if (paso === 1) {
        contenido = <PasoCuenta onSiguiente={() => setPaso(2)} />;
    } else if (paso === 2) {
        contenido = (
            <PasoDeportes
                datos={datos}
                cambiar={cambiar}
                errores={errores}
                catalogos={catalogos}
                onAtras={() => setPaso(1)}
                onSiguiente={() => setPaso(3)}
            />
        );
    } else {
        contenido = (
            <PasoUbicacion
                datos={datos}
                cambiar={cambiar}
                errores={errores}
                catalogos={catalogos}
                enviando={enviando}
                mensaje={mensaje}
                onAtras={() => { setMensaje(null); setPaso(2); }}
                onTerminar={terminar}
            />
        );
    }

    return (
        // scroll-mt: al cambiar de paso, el título no queda debajo del menú fijo (#53)
        <main className="container mx-auto max-w-2xl p-4 scroll-mt-20" ref={arriba}>
            <section className="bg-white rounded-3xl shadow-xl p-5 sm:p-6 flex flex-col gap-5">
                <div className="flex flex-col gap-1">
                    <h1 className="text-2xl font-bold text-blue-900">Registrar un lugar</h1>
                    <p className="text-sm text-gray-600">Paso {paso} de 3 · {PASOS[paso - 1]}</p>
                </div>
                <Progreso paso={paso} />
                {paso === 2 && mensaje && <Mensaje mensaje={mensaje} />}
                {contenido}
            </section>
        </main>
    );
}
