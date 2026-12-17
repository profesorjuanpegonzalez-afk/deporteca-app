import React, { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { backendApiBase } from '../config';

const VACIO = { name: '', email: '', subject: '', message: '' };

/**
 * Página de contacto (#25). Envía POST /api/contactos/ con tipo=consulta:
 * el mensaje aparece en el admin, en «Mensajes de Contacto», y se avisa por correo.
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
            const respuesta = await fetch(`${backendApiBase}/api/contactos/`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ tipo: 'consulta', ...datos }),
            });
            if (respuesta.status === 429) {
                setEstado({ tipo: 'error', texto: 'Has enviado varios mensajes seguidos. Espera un poco e inténtalo de nuevo.' });
                return;
            }
            if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
            setEstado({ tipo: 'ok', texto: 'Mensaje enviado. Te responderemos al correo que has indicado.' });
            setDatos(VACIO);
        } catch (error) {
            setEstado({ tipo: 'error', texto: 'No se ha podido enviar el mensaje. Inténtalo de nuevo en unos minutos.' });
        } finally {
            setEnviando(false);
        }
    };

    const campo = 'w-full rounded-lg border border-gray-300 px-3 py-2';

    return (
        <main className="container mx-auto max-w-xl p-4">
            <section className="bg-white rounded-3xl shadow-xl p-6 flex flex-col gap-4">
                <h1 className="text-2xl font-bold text-blue-900">Contacto</h1>
                <p className="text-gray-700">
                    ¿Tienes una duda, una sugerencia o has visto algún error? Escríbenos.
                    Si quieres dar de alta tu entidad, usa «Registrar entidad» en el menú.
                </p>

                <form onSubmit={enviar} className="flex flex-col gap-3">
                    <label className="flex flex-col gap-1">
                        <span className="font-semibold text-gray-700">Nombre</span>
                        <input name="name" value={datos.name} onChange={cambiar} required maxLength={100} autoComplete="name" className={campo} />
                    </label>
                    <label className="flex flex-col gap-1">
                        <span className="font-semibold text-gray-700">Correo</span>
                        <input type="email" name="email" value={datos.email} onChange={cambiar} required autoComplete="email" className={campo} />
                    </label>
                    <label className="flex flex-col gap-1">
                        <span className="font-semibold text-gray-700">Asunto</span>
                        <input name="subject" value={datos.subject} onChange={cambiar} required maxLength={200} className={campo} />
                    </label>
                    <label className="flex flex-col gap-1">
                        <span className="font-semibold text-gray-700">Mensaje</span>
                        <textarea name="message" value={datos.message} onChange={cambiar} required rows={6} className={campo} />
                    </label>

                    {estado && (
                        <p
                            role={estado.tipo === 'error' ? 'alert' : 'status'}
                            className={`rounded-lg p-3 text-sm ${estado.tipo === 'ok' ? 'bg-green-50 text-green-800' : 'bg-red-50 text-red-800'}`}
                        >
                            {estado.texto}
                        </p>
                    )}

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
