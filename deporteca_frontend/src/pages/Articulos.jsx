import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { backendApiBase } from '../config';
import { claseBoton, claseBotonSecundario, claseCampo, claseEnlaceSuelto } from '../cuenta/ui';

const POR_PAGINA = 12; // el mismo número que PaginasDeArticulos (lugares/views.py)

// Fecha del artículo («2026-12-17») en español, sin pasar por la zona horaria del navegador.
function fechaArticulo(fecha) {
    const [anio, mes, dia] = (fecha || '').split('-').map(Number);
    if (!anio || !mes || !dia) return '';
    return new Date(anio, mes - 1, dia).toLocaleDateString('es-ES', { day: 'numeric', month: 'long', year: 'numeric' });
}

/** Línea de datos: fecha, autor y, en los externos, de dónde viene. */
export function DatosArticulo({ articulo }) {
    const { fecha, autor, tipo, fuente } = articulo;
    return (
        <p className="text-sm text-gray-600">
            <time dateTime={fecha}>{fechaArticulo(fecha)}</time>
            {autor && <span> · {autor}</span>}
            {tipo === 'externo' && (
                <span className="mt-1 block w-fit max-w-full rounded-full bg-amber-100 text-amber-900 font-semibold px-3 py-0.5">
                    Artículo externo{fuente && ` · ${fuente}`}
                </span>
            )}
        </p>
    );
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
                {articulo.categoria && <p className="text-sm font-semibold text-emerald-800">{articulo.categoria.nombre}</p>}
                <DatosArticulo articulo={articulo} />
                <h2 className="text-lg font-bold text-blue-900">{articulo.titulo}</h2>
                <p className="text-gray-700 flex-1">{articulo.resumen}</p>
                {articulo.etiquetas.length > 0 && (
                    <p className="text-sm text-gray-600">{articulo.etiquetas.map((e) => `#${e.nombre}`).join('  ')}</p>
                )}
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
            rel="noopener noreferrer nofollow"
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

function Desplegable({ etiqueta, valor, opciones, onCambiar }) {
    return (
        <label className="flex flex-col gap-1">
            <span className="font-semibold text-gray-700">{etiqueta}</span>
            <select value={valor} onChange={(e) => onCambiar(e.target.value)} className={claseCampo}>
                {opciones.map(([clave, nombre]) => <option key={clave} value={clave}>{nombre}</option>)}
            </select>
        </label>
    );
}

/** Buscador. Va aparte y con `key`: si el texto cambia desde la URL (botón atrás), se vuelve a crear. */
function Buscador({ inicial, onBuscar }) {
    const [texto, setTexto] = useState(inicial);
    return (
        <form role="search" onSubmit={(e) => { e.preventDefault(); onBuscar(texto.trim()); }} className="flex items-end gap-2">
            <label className="flex-1 min-w-0 flex flex-col gap-1">
                <span className="font-semibold text-gray-700">Buscar en los artículos</span>
                <input type="search" value={texto} onChange={(e) => setTexto(e.target.value)} maxLength={100} placeholder="Ej.: natación" className={claseCampo} />
            </label>
            <button type="submit" className={claseBoton}>Buscar</button>
        </form>
    );
}

const PARAMETROS = ['categoria', 'etiqueta', 'tipo', 'orden', 'q', 'pagina'];

/**
 * Listado de artículos (#29): lee /api/articulos/ (solo publicados). Los filtros y la página van en
 * la URL, así que se pueden compartir y el botón atrás funciona. Los filtros que se ofrecen vienen de
 * /api/articulos-filtros/. Los artículos se crean y publican en el admin (#28).
 */
function Articulos() {
    const [params, setParams] = useSearchParams();
    const [filtros, setFiltros] = useState({ categorias: [], etiquetas: [] });
    const [resultado, setResultado] = useState(null); // { consulta, datos } o { consulta, error }

    // Solo los parámetros conocidos: la URL puede traer otros (p. ej. los de una campaña).
    const consulta = new URLSearchParams(PARAMETROS.filter((p) => params.get(p)).map((p) => [p, params.get(p)])).toString();
    const valor = (nombre) => params.get(nombre) || '';
    const pagina = Number(valor('pagina')) || 1;
    const hayFiltros = ['categoria', 'etiqueta', 'tipo', 'q'].some((p) => params.get(p));

    useEffect(() => {
        document.title = 'Artículos · Deporteca';
        return () => { document.title = 'Deporteca'; };
    }, []);

    useEffect(() => {
        const control = new AbortController();
        // Si falla, el listado se ve igual, sin esos filtros.
        fetch(`${backendApiBase}/api/articulos-filtros/`, { signal: control.signal })
            .then((respuesta) => (respuesta.ok ? respuesta.json() : null))
            .then((datos) => { if (datos) setFiltros(datos); })
            .catch(() => {});
        return () => control.abort();
    }, []);

    useEffect(() => {
        const control = new AbortController();
        fetch(`${backendApiBase}/api/articulos/${consulta && `?${consulta}`}`, { signal: control.signal })
            .then((respuesta) => {
                // 404 = una página que ya no existe; 400 = un filtro mal escrito en la URL.
                if (respuesta.status === 404 || respuesta.status === 400) return { count: 0, results: [] };
                if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
                return respuesta.json();
            })
            .then((datos) => setResultado({ consulta, datos }))
            .catch((e) => { if (e.name !== 'AbortError') setResultado({ consulta, error: true }); });
        return () => control.abort();
    }, [consulta]);

    // Cambiar un filtro vuelve a la primera página.
    const cambiar = (nombre, nuevo) => {
        const siguiente = new URLSearchParams(params);
        if (nuevo) siguiente.set(nombre, nuevo); else siguiente.delete(nombre);
        if (nombre !== 'pagina') siguiente.delete('pagina');
        setParams(siguiente);
        if (nombre === 'pagina') window.scrollTo(0, 0);
    };

    const cargando = resultado?.consulta !== consulta;
    let cuerpo;
    if (cargando) {
        cuerpo = <p role="status" className="text-gray-600">Cargando artículos…</p>;
    } else if (resultado.error) {
        cuerpo = <p role="alert" className="bg-white rounded-3xl shadow-md p-6 text-red-700">No se han podido cargar los artículos. Inténtalo de nuevo en unos minutos.</p>;
    } else if (resultado.datos.results.length === 0) {
        cuerpo = (
            <div className="bg-white rounded-3xl shadow-md p-6 text-gray-700">
                {hayFiltros || pagina !== 1 || valor('orden') ? (
                    <>
                        <p>No hay artículos con esos filtros.</p>
                        <button type="button" onClick={() => setParams({})} className={claseEnlaceSuelto}>Ver todos los artículos</button>
                    </>
                ) : <p>Todavía no hay artículos publicados. ¡Vuelve pronto!</p>}
            </div>
        );
    } else {
        const { count, results } = resultado.datos;
        const paginas = Math.ceil(count / POR_PAGINA);
        cuerpo = (
            <>
                <p role="status" className="text-gray-700">{count === 1 ? '1 artículo' : `${count} artículos`}</p>
                <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
                    {results.map((articulo) => (
                        <li key={articulo.id}>
                            <TarjetaArticulo articulo={articulo} />
                        </li>
                    ))}
                </ul>
                {paginas > 1 && (
                    <nav aria-label="Páginas de artículos" className="flex items-center justify-center gap-4">
                        <button type="button" disabled={pagina <= 1} onClick={() => cambiar('pagina', pagina > 2 ? String(pagina - 1) : '')} className={claseBotonSecundario}>Anterior</button>
                        <span className="text-gray-700">Página {pagina} de {paginas}</span>
                        <button type="button" disabled={pagina >= paginas} onClick={() => cambiar('pagina', String(pagina + 1))} className={claseBotonSecundario}>Siguiente</button>
                    </nav>
                )}
            </>
        );
    }

    return (
        <main className="min-h-[calc(100vh-4.5rem)] bg-gray-100 font-sans">
            <div className="container mx-auto p-4 flex flex-col gap-6">
                <header>
                    <h1 className="text-2xl font-bold text-blue-900">Artículos</h1>
                    <p className="text-gray-700">Noticias, consejos y novedades del deporte cerca de ti.</p>
                </header>

                {filtros.categorias.length > 0 && (
                    <div role="group" aria-label="Categorías" className="flex flex-wrap gap-2">
                        {[{ slug: '', nombre: 'Todas' }, ...filtros.categorias].map(({ slug, nombre }) => {
                            const activa = valor('categoria') === slug;
                            return (
                                <button
                                    key={slug}
                                    type="button"
                                    aria-pressed={activa}
                                    onClick={() => cambiar('categoria', slug)}
                                    className={`px-4 py-2 rounded-full border font-semibold transition-colors ${activa ? 'bg-blue-700 border-blue-700 text-white' : 'bg-white border-gray-300 text-gray-800 hover:bg-gray-100'}`}
                                >
                                    {nombre}
                                </button>
                            );
                        })}
                    </div>
                )}

                <section aria-label="Filtros" className="bg-white rounded-3xl shadow-md p-4 grid gap-3 lg:grid-cols-2">
                    <Buscador key={valor('q')} inicial={valor('q')} onBuscar={(texto) => cambiar('q', texto)} />
                    <div className="grid gap-3 sm:grid-cols-3">
                        <Desplegable
                            etiqueta="Etiqueta"
                            valor={valor('etiqueta')}
                            opciones={[['', 'Todas'], ...filtros.etiquetas.map((e) => [e.slug, e.nombre])]}
                            onCambiar={(v) => cambiar('etiqueta', v)}
                        />
                        <Desplegable
                            etiqueta="Origen"
                            valor={valor('tipo')}
                            opciones={[['', 'Todos'], ['propio', 'De Deporteca'], ['externo', 'De otras webs']]}
                            onCambiar={(v) => cambiar('tipo', v)}
                        />
                        <Desplegable
                            etiqueta="Orden"
                            valor={valor('orden')}
                            opciones={[['', 'Más recientes'], ['antiguos', 'Más antiguos']]}
                            onCambiar={(v) => cambiar('orden', v)}
                        />
                    </div>
                </section>

                {cuerpo}
            </div>
        </main>
    );
}

export default Articulos;
