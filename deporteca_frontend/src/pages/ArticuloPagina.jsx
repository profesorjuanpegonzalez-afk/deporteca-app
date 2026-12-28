import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { backendApiBase } from '../config';
import { DatosArticulo } from './Articulos.jsx';

// El contenido es texto plano: una línea en blanco separa párrafos y los saltos de línea se respetan.
function parrafos(texto) {
    return (texto || '').split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean);
}

/**
 * Página de un artículo con URL propia y compartible: /articulos/:slug (#30).
 * Lee /api/articulos/:slug/, que solo devuelve artículos publicados (si no, 404).
 * Si el enlace es de un artículo externo, enseña el resumen y el enlace a la web original.
 */
function ArticuloPagina() {
    const { slug } = useParams();
    const [articulo, setArticulo] = useState(null);
    const [estado, setEstado] = useState('cargando'); // cargando | ok | no-encontrado | error
    const [aviso, setAviso] = useState('');

    useEffect(() => {
        const control = new AbortController();
        setEstado('cargando');
        fetch(`${backendApiBase}/api/articulos/${encodeURIComponent(slug)}/`, { signal: control.signal })
            .then(async (respuesta) => {
                if (respuesta.status === 404) {
                    setEstado('no-encontrado');
                    return;
                }
                if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
                setArticulo(await respuesta.json());
                setEstado('ok');
            })
            .catch((e) => { if (e.name !== 'AbortError') setEstado('error'); });
        return () => control.abort();
    }, [slug]);

    useEffect(() => {
        document.title = articulo ? `${articulo.titulo} · Deporteca` : 'Artículo · Deporteca';
        return () => { document.title = 'Deporteca'; };
    }, [articulo]);

    const compartir = async () => {
        const url = window.location.href;
        try {
            if (navigator.share) {
                await navigator.share({ title: articulo.titulo, url });
                return;
            }
            await navigator.clipboard.writeText(url);
            setAviso('Enlace copiado');
        } catch (e) {
            if (e && e.name === 'AbortError') return; // el usuario cerró el menú de compartir
            setAviso(url);
        }
        setTimeout(() => setAviso(''), 3000);
    };

    const volver = (
        <Link to="/articulos" className="py-2 text-blue-700 font-semibold hover:underline">← Todos los artículos</Link>
    );

    if (estado === 'cargando') {
        return <p role="status" className="min-h-[50vh] flex items-center justify-center text-gray-600">Cargando artículo…</p>;
    }
    if (estado !== 'ok') {
        return (
            <main className="min-h-[50vh] flex flex-col items-center justify-center gap-4 p-8 text-center">
                <h1 className="text-2xl font-bold text-blue-900">
                    {estado === 'no-encontrado' ? 'Artículo no encontrado' : 'No se ha podido cargar el artículo'}
                </h1>
                <p className="text-gray-600">
                    {estado === 'no-encontrado'
                        ? 'Puede que el enlace no sea correcto o que el artículo ya no esté publicado.'
                        : 'Inténtalo de nuevo en unos minutos.'}
                </p>
                {volver}
            </main>
        );
    }

    const externo = articulo.tipo === 'externo';

    return (
        <main className="min-h-[calc(100vh-4.5rem)] bg-gray-100 font-sans">
            <div className="container mx-auto max-w-3xl p-4 flex flex-col gap-4">
                <div className="flex items-center justify-between gap-2">
                    {volver}
                    <button type="button" onClick={compartir} className="py-2 text-blue-700 font-semibold hover:underline">
                        Compartir
                    </button>
                </div>
                {aviso && <p role="status" className="text-sm text-gray-600 break-all">{aviso}</p>}

                <article className="bg-white rounded-3xl shadow-md overflow-hidden">
                    {articulo.imagen && (
                        <img src={articulo.imagen} alt="" className="w-full max-h-96 object-cover" />
                    )}
                    <div className="p-5 sm:p-8 flex flex-col gap-4">
                        <header className="flex flex-col gap-2">
                            {articulo.categoria && (
                                <Link to={`/articulos?categoria=${articulo.categoria.slug}`} className="self-start text-sm font-semibold text-emerald-800 hover:underline">
                                    {articulo.categoria.nombre}
                                </Link>
                            )}
                            <DatosArticulo articulo={articulo} />
                            <h1 className="text-2xl sm:text-3xl font-bold text-blue-900 break-words">{articulo.titulo}</h1>
                            {articulo.resumen && <p className="text-lg text-gray-700 break-words">{articulo.resumen}</p>}
                        </header>
                        {externo ? (
                            <a
                                href={articulo.url_externa}
                                target="_blank"
                                rel="noopener noreferrer nofollow"
                                className="self-start bg-blue-600 text-white font-bold py-2 px-4 rounded-xl hover:bg-blue-700 transition-colors"
                            >
                                Leer en la web original {'\u2197\uFE0E'}
                            </a>
                        ) : (
                            <div className="flex flex-col gap-4 text-gray-800 leading-relaxed break-words">
                                {parrafos(articulo.contenido).map((parrafo, i) => (
                                    <p key={i} className="whitespace-pre-line">{parrafo}</p>
                                ))}
                            </div>
                        )}
                        {articulo.etiquetas.length > 0 && (
                            <ul aria-label="Etiquetas" className="flex flex-wrap gap-2 text-sm">
                                {articulo.etiquetas.map((e) => (
                                    <li key={e.slug}>
                                        <Link to={`/articulos?etiqueta=${e.slug}`} className="inline-block rounded-full bg-blue-50 text-blue-900 px-3 py-2 hover:underline">#{e.nombre}</Link>
                                    </li>
                                ))}
                            </ul>
                        )}
                    </div>
                </article>
            </div>
        </main>
    );
}

export default ArticuloPagina;
