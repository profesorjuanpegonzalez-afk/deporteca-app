import React, { useState } from 'react';
import { Link, Navigate, useLocation, useNavigate, useParams } from 'react-router-dom';
import { auth, pasoPendiente, textoError } from '../../cuenta/api';
import { useSesion } from '../../cuenta/sesion';
import { Campo, Mensaje, NotaObligatorios, NotaPrivacidad, TarjetaCuenta, claseBoton, claseCampo, claseEnlace, claseEnlaceSuelto, useTitulo } from '../../cuenta/ui';

/**
 * Pantallas de acceso de los gestores (#73), sobre la API de allauth (/api/auth/browser/v1):
 * entrar, registro, confirmar el correo con código y cambiar la contraseña con código.
 * Las rutas coinciden con HEADLESS_FRONTEND_URLS de settings.py (enlaces de los correos).
 */

const ERROR_RED = 'No se ha podido conectar. Inténtalo de nuevo en unos minutos.';

// Destino tras entrar: la página que pidió entrar (si es de «Mi espacio») o la lista de lugares.
function destino(location) {
    const siguiente = location.state?.siguiente;
    return typeof siguiente === 'string' && siguiente.startsWith('/cuenta') ? siguiente : '/cuenta';
}

export function Entrar() {
    useTitulo('Entrar');
    const { usuario, fijarDesdeRespuesta, actualizar } = useSesion();
    const navigate = useNavigate();
    const location = useLocation();
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [enviando, setEnviando] = useState(false);
    const [mensaje, setMensaje] = useState(location.state?.aviso ? { tipo: 'ok', texto: location.state.aviso } : null);

    if (usuario) return <Navigate to={destino(location)} replace />;

    const enviar = async (e) => {
        e.preventDefault();
        setEnviando(true);
        setMensaje(null);
        try {
            await actualizar(); // cookie csrftoken
            const respuesta = await auth('/auth/login', { method: 'POST', body: { email, password } });
            if (respuesta.status === 200) {
                fijarDesdeRespuesta(respuesta);
                navigate(destino(location), { replace: true });
            } else if (respuesta.status === 401 && pasoPendiente(respuesta.datos, 'verify_email')) {
                navigate('/cuenta/confirmar', { state: { email, siguiente: location.state?.siguiente } });
            } else if (respuesta.status === 401 && pasoPendiente(respuesta.datos, 'mfa_authenticate')) {
                // Cuenta con doble factor: es del personal, que entra por /admin/ (#68)
                setMensaje({ tipo: 'error', texto: 'Esta cuenta es del personal de Deporteca y entra por el panel de administración. Para gestionar un lugar, usa una cuenta con otro correo.' });
            } else if (respuesta.status === 409) {
                await actualizar();
                navigate('/cuenta', { replace: true });
            } else {
                setMensaje({ tipo: 'error', texto: textoError(respuesta, 'El correo o la contraseña no son correctos.') });
            }
        } catch (error) {
            setMensaje({ tipo: 'error', texto: ERROR_RED });
        } finally {
            setEnviando(false);
        }
    };

    return (
        <TarjetaCuenta titulo="Entrar en Mi espacio">
            <p className="text-gray-700">Para gestionar la ficha de tu lugar en Deporteca.</p>
            <form onSubmit={enviar} className="flex flex-col gap-3">
                <NotaObligatorios />
                <Campo etiqueta="Correo" requerido>
                    <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" placeholder="nombre@ejemplo.es" className={claseCampo} />
                </Campo>
                <Campo etiqueta="Contraseña" requerido>
                    <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" className={claseCampo} />
                </Campo>
                <Mensaje mensaje={mensaje} />
                <button type="submit" disabled={enviando} className={claseBoton}>{enviando ? 'Entrando…' : 'Entrar'}</button>
            </form>
            <div className="flex flex-col gap-2 text-sm">
                <Link to="/cuenta/recuperar" className={claseEnlaceSuelto}>¿Has olvidado la contraseña?</Link>
                <span className="text-gray-700">¿No tienes cuenta? <Link to="/cuenta/registro" className={claseEnlace}>Crear una cuenta</Link></span>
            </div>
        </TarjetaCuenta>
    );
}

export function Registro() {
    useTitulo('Crear cuenta');
    const { usuario, actualizar, fijarDesdeRespuesta } = useSesion();
    const navigate = useNavigate();
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [repetida, setRepetida] = useState('');
    const [enviando, setEnviando] = useState(false);
    const [mensaje, setMensaje] = useState(null);

    if (usuario) return <Navigate to="/cuenta" replace />;

    const enviar = async (e) => {
        e.preventDefault();
        if (password !== repetida) {
            setMensaje({ tipo: 'error', texto: 'Las dos contraseñas no coinciden.' });
            return;
        }
        setEnviando(true);
        setMensaje(null);
        try {
            await actualizar();
            const respuesta = await auth('/auth/signup', { method: 'POST', body: { email, password } });
            if (respuesta.status === 401 && pasoPendiente(respuesta.datos, 'verify_email')) {
                navigate('/cuenta/confirmar', { state: { email } });
            } else if (respuesta.status === 200) {
                fijarDesdeRespuesta(respuesta);
                navigate('/cuenta', { replace: true });
            } else {
                setMensaje({ tipo: 'error', texto: textoError(respuesta) });
            }
        } catch (error) {
            setMensaje({ tipo: 'error', texto: ERROR_RED });
        } finally {
            setEnviando(false);
        }
    };

    return (
        <TarjetaCuenta titulo="Crear una cuenta">
            <p className="text-gray-700">
                La cuenta es para quien gestiona un lugar deportivo (club, gimnasio, piscina…).
                Te enviaremos un código al correo para confirmarlo.
            </p>
            <p className="text-gray-700">
                ¿Tu lugar aún no está en Deporteca? <Link to="/cuenta/alta" className={claseEnlace}>Regístralo paso a paso</Link>: la cuenta se crea en el primer paso.
            </p>
            <form onSubmit={enviar} className="flex flex-col gap-3">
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
                <button type="submit" disabled={enviando} className={claseBoton}>{enviando ? 'Creando…' : 'Crear cuenta'}</button>
            </form>
            <span className="text-sm text-gray-700">¿Ya tienes cuenta? <Link to="/cuenta/entrar" className={claseEnlace}>Entrar</Link></span>
        </TarjetaCuenta>
    );
}

export function Confirmar() {
    useTitulo('Confirmar correo');
    const { usuario, actualizar, fijarDesdeRespuesta } = useSesion();
    const navigate = useNavigate();
    const location = useLocation();
    const { key } = useParams();
    const [codigo, setCodigo] = useState(key || '');
    const [enviando, setEnviando] = useState(false);
    const [mensaje, setMensaje] = useState(null);
    const email = location.state?.email;

    if (usuario) return <Navigate to={destino(location)} replace />;

    const enviar = async (e) => {
        e.preventDefault();
        setEnviando(true);
        setMensaje(null);
        try {
            await actualizar();
            const respuesta = await auth('/auth/email/verify', { method: 'POST', body: { key: codigo.trim() } });
            if (respuesta.status === 200) {
                fijarDesdeRespuesta(respuesta);
                navigate(destino(location), { replace: true });
            } else if (respuesta.status === 401) {
                navigate('/cuenta/entrar', { replace: true, state: { aviso: 'Correo confirmado. Ya puedes entrar.' } });
            } else if (respuesta.status === 409) {
                setMensaje({
                    tipo: 'error',
                    texto: 'No hay ningún correo esperando confirmación en este navegador. Entra con tu correo y contraseña para recibir un código nuevo.',
                });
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
            else setMensaje({ tipo: 'error', texto: textoError(respuesta, 'No se ha podido reenviar el código. Vuelve a entrar para recibir uno nuevo.') });
        } catch (error) {
            setMensaje({ tipo: 'error', texto: ERROR_RED });
        }
    };

    return (
        <TarjetaCuenta titulo="Confirma tu correo">
            <p className="text-gray-700">
                {email ? <>Hemos enviado un código a <strong className="break-all">{email}</strong>.</> : 'Te hemos enviado un código por correo.'}
                {' '}Escríbelo aquí, en este mismo navegador.
            </p>
            <form onSubmit={enviar} className="flex flex-col gap-3">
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
                <button type="submit" disabled={enviando} className={claseBoton}>{enviando ? 'Comprobando…' : 'Confirmar'}</button>
            </form>
            <button type="button" onClick={reenviar} className={`${claseEnlaceSuelto} self-start text-sm`}>Enviar otro código</button>
        </TarjetaCuenta>
    );
}

export function Recuperar() {
    useTitulo('Cambiar contraseña');
    const navigate = useNavigate();
    const { key } = useParams();
    const { actualizar, fijarDesdeRespuesta } = useSesion();
    const [paso, setPaso] = useState(key ? 'codigo' : 'correo');
    const [email, setEmail] = useState('');
    const [codigo, setCodigo] = useState(key || '');
    const [password, setPassword] = useState('');
    const [enviando, setEnviando] = useState(false);
    const [mensaje, setMensaje] = useState(null);

    const pedirCodigo = async (e) => {
        e.preventDefault();
        setEnviando(true);
        setMensaje(null);
        try {
            await actualizar();
            const respuesta = await auth('/auth/password/request', { method: 'POST', body: { email } });
            if (respuesta.status === 200 || respuesta.status === 401) {
                setPaso('codigo');
                setMensaje({ tipo: 'info', texto: 'Si hay una cuenta con ese correo, te llegará un código. Úsalo enseguida: dura 3 minutos.' });
            } else {
                setMensaje({ tipo: 'error', texto: textoError(respuesta) });
            }
        } catch (error) {
            setMensaje({ tipo: 'error', texto: ERROR_RED });
        } finally {
            setEnviando(false);
        }
    };

    const cambiar = async (e) => {
        e.preventDefault();
        setEnviando(true);
        setMensaje(null);
        try {
            const respuesta = await auth('/auth/password/reset', {
                method: 'POST',
                body: { key: codigo.trim(), password },
            });
            if (respuesta.status === 200) {
                fijarDesdeRespuesta(respuesta);
                navigate('/cuenta', { replace: true });
            } else if (respuesta.status === 401) {
                navigate('/cuenta/entrar', { replace: true, state: { aviso: 'Contraseña cambiada. Ya puedes entrar con la nueva.' } });
            } else if (respuesta.status === 409) {
                setMensaje({ tipo: 'error', texto: 'El código no vale en este navegador. Pide uno nuevo desde aquí.' });
                setPaso('correo');
            } else {
                setMensaje({ tipo: 'error', texto: textoError(respuesta, 'El código no es correcto o ha caducado.') });
            }
        } catch (error) {
            setMensaje({ tipo: 'error', texto: ERROR_RED });
        } finally {
            setEnviando(false);
        }
    };

    return (
        <TarjetaCuenta titulo="Cambiar la contraseña">
            {paso === 'correo' ? (
                <form onSubmit={pedirCodigo} className="flex flex-col gap-3">
                    <p className="text-gray-700">Escribe el correo de tu cuenta y te enviaremos un código.</p>
                    <Campo etiqueta="Correo">
                        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" placeholder="nombre@ejemplo.es" className={claseCampo} />
                    </Campo>
                    <Mensaje mensaje={mensaje} />
                    <button type="submit" disabled={enviando} className={claseBoton}>{enviando ? 'Enviando…' : 'Enviar código'}</button>
                </form>
            ) : (
                <form onSubmit={cambiar} className="flex flex-col gap-3">
                    <Mensaje mensaje={mensaje} />
                    <NotaObligatorios />
                    <Campo etiqueta="Código" requerido>
                        <input value={codigo} onChange={(e) => setCodigo(e.target.value)} required autoComplete="one-time-code" autoCapitalize="characters" className={`${claseCampo} tracking-widest text-lg`} />
                    </Campo>
                    <Campo etiqueta="Contraseña nueva" requerido ayuda="Al menos 8 caracteres, que no sea solo números ni una contraseña muy común.">
                        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} autoComplete="new-password" className={claseCampo} />
                    </Campo>
                    <button type="submit" disabled={enviando} className={claseBoton}>{enviando ? 'Guardando…' : 'Cambiar contraseña'}</button>
                    <button type="button" onClick={() => { setPaso('correo'); setMensaje(null); }} className={`${claseEnlaceSuelto} self-start text-sm`}>
                        Pedir otro código
                    </button>
                </form>
            )}
            <Link to="/cuenta/entrar" className={`${claseEnlaceSuelto} text-sm`}>Volver a entrar</Link>
        </TarjetaCuenta>
    );
}
