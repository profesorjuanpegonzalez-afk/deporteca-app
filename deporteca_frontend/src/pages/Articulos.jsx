import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { backendApiBase } from '../config';

// Fecha del artículo («2026-12-17») en español, sin pasar por la zona horaria del navegador.
export function fechaArticulo(fecha) {
    const [anio, mes, dia] = (fecha || '').split('-').map(Number);
    if (!anio || !mes || !dia) return '';
    return new Date(anio, mes - 1, dia).toLocaleDateString('es-ES', { day: 'numeric', month: 'long', year: 'numeric' });
}

/**
 * Tarjeta de un artículo (#29). Igual para los dos tipos: la propia lleva a su página
 * (/articulos/:slug, pages/ArticuloPagina.jsx, #30) y la externa abre la otra web en una pestaña nueva.
 */
function TarjetaArticulo({ articulo }) {
    const externo = articulo.tipo === 'externo';
    const contenido = (
        <>
            {articulo.imagen ? (
                <img src={articulo.imagen} alt="" className="w-full h-44 object-cover" loading="lazy" />
            ) : (
                <div className="w-full h-44 bg-blue-50 flex items-center justify-center text-blue-900 text-4xl font-bold" aria-hidden="true">
                    {articulo.titulo.charAt(0).toUpperCase()}
                </div>
            )}
            <div className="p-4 flex flex-col gap-2 flex-1 break-words">
                <p className="text-sm text-gray-500">
                    <time dateTime={articulo.fecha}>{fechaArticulo(articulo.fecha)}</time>
                    {externo && <span> · Enlace externo</span>}
                </p>
                <h2 className="text-lg font-bold text-blue-900">{articulo.titulo}</h2>
                <p className="text-gray-700 flex-1">{articulo.resumen}</p>
                <span className="font-semibold text-blue-700">
                    {externo ? 'Leer en la web original \u2197\uFE0E' : 'Leer artículo →'}
                </span>
            </div>
        </>
    );
    const clase = 'h-full bg-white rounded-3xl shadow-md overflow-hidden flex flex-col hover:shadow-xl focus:outline-none focus-visible:ring-4 focus-visible:ring-blue-300 transition-shadow';

    return externo ? (
        <a
            href={articulo.url_externa}
            target="_blank"
            rel="noopener noreferrer"
            className={clase}
            aria-label={`${articulo.titulo} (se abre en una pestaña nueva)`}
        >
            {contenido}
        </a>
    ) : (
        <Link to={`/articulos/${articulo.slug}`} className={clase}>
            {contenido}
        </Link>
    );
}

/**
 * Listado de artículos (#29): lee /api/articulos/ (solo publicados, del más reciente al más antiguo).
 * Los artículos se crean y publican en el admin (#28).
 */
function Articulos() {
    const [articulos, setArticulos] = useState(null);
    const [error, setError] = useState(false);

    useEffect(() => {
        document.title = 'Artículos · Deporteca';
        return () => { document.title = 'Deporteca'; };
    }, []);

    useEffect(() => {
        const control = new AbortController();
        fetch(`${backendApiBase}/api/articulos/`, { signal: control.signal })
            .then((respuesta) => {
                if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
                return respuesta.json();
            })
            .then(setArticulos)
            .catch((e) => { if (e.name !== 'AbortError') setError(true); });
        return () => control.abort();
    }, []);

    let cuerpo;
    if (error) {
        cuerpo = <p role="alert" className="bg-white rounded-3xl shadow-md p-6 text-red-700">No se han podido cargar los artículos. Inténtalo de nuevo en unos minutos.</p>;
    } else if (articulos === null) {
        cuerpo = <p role="status" className="text-gray-600">Cargando artículos…</p>;
    } else if (articulos.length === 0) {
        cuerpo = <p className="bg-white rounded-3xl shadow-md p-6 text-gray-700">Todavía no hay artículos publicados. ¡Vuelve pronto!</p>;
    } else {
        cuerpo = (
            <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
                {articulos.map((articulo) => (
                    <li key={articulo.id}>
                        <TarjetaArticulo articulo={articulo} />
                    </li>
                ))}
            </ul>
        );
    }

    return (
        <main className="min-h-[calc(100vh-4.5rem)] bg-gray-100 font-sans">
            <div className="container mx-auto p-4 flex flex-col gap-6">
                <header>
                    <h1 className="text-2xl font-bold text-blue-900">Artículos</h1>
                    <p className="text-gray-700">Noticias, consejos y novedades del deporte cerca de ti.</p>
                </header>
                {cuerpo}
            </div>
        </main>
    );
}

export default Articulos;
