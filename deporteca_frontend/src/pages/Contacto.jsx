import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { api } from '../cuenta/api';
import { Campo, Mensaje, NotaObligatorios, NotaPrivacidad, claseCampo, claseEnlace } from '../cuenta/ui';

const VACIO = { name: '', email: '', subject: '', message: '' };

/**
 * Página de contacto (#25). Envía POST /api/contactos/ con tipo=consulta:
 * el mensaje aparece en el admin, en «Mensajes y solicitudes», y se avisa por correo.
 * Las solicitudes de alta de entidades usan el mismo endpoint con tipo=alta.
 */
function Contacto() {
    // La ficha de un lugar no verificado (#40) llega con el asunto ya escrito.
    const location = useLocation();
    const asuntoInicial = typeof location.state?.asunto === 'string' ? location.state.asunto.slice(0, 200) : '';
    const [datos, setDatos] = useState({ ...VACIO, subject: asuntoInicial });
    const [enviando, setEnviando] = useState(false);
    const [estado, setEstado] = useState(null); // { tipo: 'ok' | 'error', texto }

    useEffect(() => {
        document.title = 'Contacto · Deporteca';
        return () => { document.title = 'Deporteca'; };
    }, []);

    const cambiar = (e) => setDatos((previo) => ({ ...previo, [e.target.name]: e.target.value }));

    const enviar = async (e) => {
        e.preventDefault();
        setEnviando(true);
        setEstado(null);
        try {
            // Con sesión iniciada la API pide el token CSRF, que `api` añade; sin sesión no hace falta.
            const { status } = await api('/contactos/', { method: 'POST', body: { tipo: 'consulta', ...datos } });
            if (status === 429) {
                setEstado({ tipo: 'error', texto: 'Has enviado varios mensajes seguidos. Espera un poco e inténtalo de nuevo.' });
                return;
            }
            if (status !== 201) throw new Error(`HTTP ${status}`);
            setEstado({ tipo: 'ok', texto: 'Mensaje enviado. Te responderemos al correo que has indicado.' });
            setDatos(VACIO);
        } catch (error) {
            setEstado({ tipo: 'error', texto: 'No se ha podido enviar el mensaje. Inténtalo de nuevo en unos minutos.' });
        } finally {
            setEnviando(false);
        }
    };

    return (
        <main className="container mx-auto max-w-xl p-4">
            <section className="bg-white rounded-3xl shadow-xl p-6 flex flex-col gap-4">
                <h1 className="text-2xl font-bold text-blue-900">Contacto</h1>
                <p className="text-gray-700">
                    ¿Tienes una duda sobre Deporteca, una sugerencia o has visto algún error? Escríbenos.
                </p>
                <ul className="list-disc pl-5 flex flex-col gap-2 text-gray-700">
                    <li>
                        Este mensaje llega al equipo de Deporteca, no a los lugares. Para preguntar a un club o a un
                        gimnasio por horarios, precios o plazas, usa los datos de contacto de su ficha.
                    </li>
                    <li>
                        Si quieres que tu club, gimnasio o piscina salga en la web,{' '}
                        <Link to="/cuenta/alta" className={`${claseEnlace} underline`}>registra tu entidad</Link>.
                    </li>
                </ul>

                <form onSubmit={enviar} className="flex flex-col gap-3">
                    <NotaObligatorios />
                    <Campo etiqueta="Nombre" requerido>
                        <input name="name" value={datos.name} onChange={cambiar} required maxLength={100} autoComplete="name" placeholder="Ej.: Ana García" className={claseCampo} />
                    </Campo>
                    <Campo etiqueta="Correo" requerido>
                        <input type="email" name="email" value={datos.email} onChange={cambiar} required autoComplete="email" placeholder="nombre@ejemplo.es" className={claseCampo} />
                    </Campo>
                    <Campo etiqueta="Asunto" requerido>
                        <input name="subject" value={datos.subject} onChange={cambiar} required maxLength={200} placeholder="Ej.: Un dato de una ficha está mal" className={claseCampo} />
                    </Campo>
                    <Campo etiqueta="Mensaje" requerido>
                        <textarea name="message" value={datos.message} onChange={cambiar} required rows={6} className={claseCampo} />
                    </Campo>

                    <NotaPrivacidad />
                    <Mensaje mensaje={estado} />

                    <button
                        type="submit"
                        disabled={enviando}
                        className="self-start px-4 py-2 rounded-xl bg-blue-700 text-white font-semibold hover:bg-blue-800 transition-colors disabled:opacity-60"
                    >
                        {enviando ? 'Enviando…' : 'Enviar'}
                    </button>
                </form>
            </section>
        </main>
    );
}

export default Contacto;
