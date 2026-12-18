import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { backendApiBase } from '../config';
import { claseCampo } from '../cuenta/ui';

// Filtros del ranking: parámetro de la URL (el mismo que pide /api/ranking/) → etiqueta y catálogo.
const FILTROS = [
    { parametro: 'provincia_id', etiqueta: 'Provincia', catalogo: 'provincias', vacio: 'Todas' },
    { parametro: 'deporte_id', etiqueta: 'Deporte', catalogo: 'deportes', vacio: 'Todos' },
    { parametro: 'tipo_lugar', etiqueta: 'Tipo de lugar', catalogo: 'tiposLugar', vacio: 'Todos' },
    { parametro: 'tipo_servicio_oferta_id', etiqueta: 'Tipo de servicio', catalogo: 'tiposServicio', vacio: 'Todos' },
    // «Género» = público del lugar (masculino, femenino, mixto), no un dato de quien busca.
    { parametro: 'sexo_id', etiqueta: 'Género', catalogo: 'sexoOptions', vacio: 'Todos' },
];

const PERIODOS = [
    { valor: '7', nombre: 'Últimos 7 días' },
    { valor: '30', nombre: 'Últimos 30 días' },
    { valor: '90', nombre: 'Últimos 3 meses' },
    { valor: '365', nombre: 'Último año' },
    { valor: 'todo', nombre: 'Desde el principio' },
];
const PERIODO_POR_DEFECTO = '30';

const numero = (n) => n.toLocaleString('es-ES');

function Tarjeta({ titulo, children }) {
    return (
        <section className="bg-white rounded-3xl shadow-md p-4 sm:p-6 flex flex-col gap-3">
            <h2 className="text-lg font-bold text-blue-900">{titulo}</h2>
            {children}
        </section>
    );
}

function Vacio({ children }) {
    return <p className="text-gray-600">{children}</p>;
}

// Lista con barra proporcional al primero: nombre, barra y total.
function ListaConBarras({ filas, nombre, total, unidad }) {
    const maximo = Math.max(...filas.map(total), 1);
    return (
        <ol className="flex flex-col gap-3">
            {filas.map((fila, i) => (
                <li key={nombre(fila)} className="flex flex-col gap-1">
                    <div className="flex justify-between gap-3">
                        <span className="min-w-0 break-words font-semibold text-gray-800">
                            <span className="text-gray-500 mr-2">{i + 1}.</span>{nombre(fila)}
                        </span>
                        <span className="text-gray-700 whitespace-nowrap">{numero(total(fila))} {unidad(total(fila))}</span>
                    </div>
                    <div className="h-2 rounded-full bg-blue-50" aria-hidden="true">
                        <div className="h-2 rounded-full bg-blue-600" style={{ width: `${(total(fila) / maximo) * 100}%` }} />
                    </div>
                </li>
            ))}
        </ol>
    );
}

function LugaresMasVistos({ lugares }) {
    if (lugares.length === 0) {
        return <Vacio>Todavía no hay visitas a fichas con estos filtros.</Vacio>;
    }
    return (
        <ol className="flex flex-col divide-y divide-gray-100">
            {lugares.map((lugar) => (
                <li key={lugar.id} className="py-3 flex items-center gap-3">
                    <span className="w-8 h-8 shrink-0 rounded-full bg-blue-900 text-white font-bold flex items-center justify-center">
                        {lugar.posicion}
                    </span>
                    <div className="flex-1 min-w-0">
                        <Link to={`/lugar/${lugar.id}`} className="font-semibold text-blue-700 hover:underline break-words">
                            {lugar.nombre}
                        </Link>
                        {lugar.verificado && <span className="ml-2 text-sm font-semibold text-green-700">✓ Verificado</span>}
                        <p className="text-sm text-gray-600">
                            {[lugar.tipo_nombre, lugar.provincia_nombre].filter(Boolean).join(' · ')}
                        </p>
                    </div>
                    <div className="text-right text-sm text-gray-700 whitespace-nowrap">
                        <p><strong>{numero(lugar.visitas)}</strong> {lugar.visitas === 1 ? 'visita' : 'visitas'}</p>
                        <p>{numero(lugar.clics)} {lugar.clics === 1 ? 'clic' : 'clics'}</p>
                    </div>
                </li>
            ))}
        </ol>
    );
}

/**
 * Ranking público (#55): deportes y tipos de lugar más buscados y lugares más vistos, de /api/ranking/.
 * Los filtros van en la URL (/ranking?provincia_id=…&dias=90), así se puede compartir un ranking concreto.
 */
function Ranking({ catalogos }) {
    const [parametros, setParametros] = useSearchParams();
    const [datos, setDatos] = useState(null);
    const [error, setError] = useState(false);

    useEffect(() => {
        document.title = 'Ranking · Deporteca';
        return () => { document.title = 'Deporteca'; };
    }, []);

    const consulta = parametros.toString();
    useEffect(() => {
        const control = new AbortController();
        setError(false);
        fetch(`${backendApiBase}/api/ranking/${consulta ? `?${consulta}` : ''}`, { signal: control.signal })
            .then((respuesta) => {
                if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
                return respuesta.json();
            })
            .then(setDatos)
            .catch((e) => { if (e.name !== 'AbortError') setError(true); });
        return () => control.abort();
    }, [consulta]);

    const cambiar = (parametro, valor) => {
        const nuevos = new URLSearchParams(parametros);
        if (valor) nuevos.set(parametro, valor); else nuevos.delete(parametro);
        setParametros(nuevos, { replace: true });
    };
    const hayFiltros = FILTROS.some((f) => parametros.get(f.parametro));

    let cuerpo;
    if (error) {
        cuerpo = <p role="alert" className="bg-white rounded-3xl shadow-md p-6 text-red-700">No se ha podido cargar el ranking. Inténtalo de nuevo en unos minutos.</p>;
    } else if (datos === null) {
        cuerpo = <p role="status" className="text-gray-600">Cargando ranking…</p>;
    } else {
        const busquedas = (n) => (n === 1 ? 'búsqueda' : 'búsquedas');
        cuerpo = (
            <div className="grid gap-6 lg:grid-cols-3" aria-live="polite">
                <div className="min-w-0 lg:col-span-2">
                    <Tarjeta titulo="Lugares más vistos">
                        <p className="text-sm text-gray-600">Ordenados por visitas a su ficha; los clics son en teléfono, correo, web, redes y «Cómo llegar».</p>
                        <LugaresMasVistos lugares={datos.lugares_mas_vistos} />
                    </Tarjeta>
                </div>
                <div className="min-w-0 flex flex-col gap-6">
                    <Tarjeta titulo="Deportes más buscados">
                        {datos.deportes_mas_buscados.length === 0 ? (
                            <Vacio>Todavía no hay búsquedas por deporte con estos filtros.</Vacio>
                        ) : (
                            <ListaConBarras
                                filas={datos.deportes_mas_buscados}
                                nombre={(f) => f.deporte_nombre}
                                total={(f) => f.total}
                                unidad={busquedas}
                            />
                        )}
                    </Tarjeta>
                    <Tarjeta titulo="Tipos de lugar más buscados">
                        {datos.tipos_lugar_mas_buscados.length === 0 ? (
                            <Vacio>Todavía no hay búsquedas por tipo de lugar con estos filtros.</Vacio>
                        ) : (
                            <ListaConBarras
                                filas={datos.tipos_lugar_mas_buscados}
                                nombre={(f) => f.tipo_lugar_nombre}
                                total={(f) => f.total}
                                unidad={busquedas}
                            />
                        )}
                    </Tarjeta>
                    <p className="text-sm text-gray-600">
                        {numero(datos.total_busquedas)} {busquedas(datos.total_busquedas)} en total en este periodo.
                    </p>
                </div>
            </div>
        );
    }

    return (
        <main className="min-h-[calc(100vh-4.5rem)] bg-gray-100 font-sans">
            <div className="container mx-auto p-4 flex flex-col gap-6">
                <header>
                    <h1 className="text-2xl font-bold text-blue-900">Ranking</h1>
                    <p className="text-gray-700">Lo que más se busca en Deporteca y los lugares más visitados. Se actualiza solo con cada búsqueda y cada visita.</p>
                </header>

                <form className="bg-white rounded-3xl shadow-md p-4 sm:p-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-6" onSubmit={(e) => e.preventDefault()} aria-label="Filtros del ranking">
                    {FILTROS.map((filtro) => (
                        <label key={filtro.parametro} className="flex flex-col gap-1 text-sm font-semibold text-gray-700">
                            {filtro.etiqueta}
                            <select
                                className={`${claseCampo} text-base font-normal`}
                                value={parametros.get(filtro.parametro) || ''}
                                onChange={(e) => cambiar(filtro.parametro, e.target.value)}
                            >
                                <option value="">{filtro.vacio}</option>
                                {(catalogos[filtro.catalogo] || []).map((o) => (
                                    <option key={o.id} value={o.id}>{o.nombre}</option>
                                ))}
                            </select>
                        </label>
                    ))}
                    <label className="flex flex-col gap-1 text-sm font-semibold text-gray-700">
                        Periodo
                        <select
                            className={`${claseCampo} text-base font-normal`}
                            value={parametros.get('dias') || PERIODO_POR_DEFECTO}
                            onChange={(e) => cambiar('dias', e.target.value === PERIODO_POR_DEFECTO ? '' : e.target.value)}
                        >
                            {PERIODOS.map((p) => <option key={p.valor} value={p.valor}>{p.nombre}</option>)}
                        </select>
                    </label>
                    {hayFiltros && (
                        <button
                            type="button"
                            className="sm:col-span-2 lg:col-span-6 justify-self-start py-2 font-semibold text-blue-700 hover:underline"
                            onClick={() => {
                                const nuevos = new URLSearchParams();
                                if (parametros.get('dias')) nuevos.set('dias', parametros.get('dias'));
                                setParametros(nuevos, { replace: true });
                            }}
                        >
                            Quitar filtros
                        </button>
                    )}
                </form>

                {cuerpo}
            </div>
        </main>
    );
}

export default Ranking;
