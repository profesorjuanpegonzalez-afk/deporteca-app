import { useEffect, useState } from 'react';

const backendApiBase = process.env.REACT_APP_BACKEND_API_BASE ?? 'http://127.0.0.1:8000';

/**
 * Catálogos para los filtros (deportes, provincias, sexos...), cargados una vez desde Django.
 * Si falla la carga, los desplegables quedan vacíos y el error va a la consola.
 */
export default function useCatalogos() {
    const [catalogos, setCatalogos] = useState({
        deportes: [],
        provincias: [],
        comunidadesAutonomas: [],
        sexoOptions: [],
        edadOptions: [],
        tipoEventoOptions: [],
        tipoCompeticionOptions: [],
        tiposLugar: [],
        tiposServicio: [],
    });

    useEffect(() => {
        const cargar = async () => {
            try {
                const endpoints = [
                    'deportes',
                    'provincias',
                    'comunidades-autonomas',
                    'sexos',
                    'categorias-edad',
                    'tipos-evento',
                    'tipos-competicion',
                    'tipos-servicio-oferta',
                    'lugares/tipos-lugar',
                ];

                const responses = await Promise.all(
                    endpoints.map(ep => fetch(`${backendApiBase}/api/${ep}/`))
                );

                const failed = responses.find(r => !r.ok);
                if (failed) {
                    throw new Error(`Error cargando catalogos (HTTP ${failed.status})`);
                }

                const [
                    deportesData,
                    provinciasData,
                    comunidadesData,
                    sexosData,
                    categoriasData,
                    tiposEventoData,
                    tiposCompeticionData,
                    tiposServicioData,
                    tiposLugarData,
                ] = await Promise.all(responses.map(r => r.json()));

                setCatalogos({
                    deportes: deportesData || [],
                    provincias: (provinciasData || []).map(p => ({
                        id: p.id,
                        nombre: p.nombre,
                        comunidad_autonoma_id: p.comunidad_autonoma?.id ?? '',
                    })),
                    comunidadesAutonomas: comunidadesData || [],
                    sexoOptions: (sexosData || []).map(s => ({ id: s.id, nombre: s.opcion || s.nombre || '' })),
                    edadOptions: categoriasData || [],
                    tipoEventoOptions: tiposEventoData || [],
                    tipoCompeticionOptions: tiposCompeticionData || [],
                    tiposServicio: tiposServicioData || [],
                    tiposLugar: tiposLugarData || [],
                });
            } catch (e) {
                console.error('Error cargando catálogos backend:', e);
            }
        };

        cargar();
    }, []);

    return catalogos;
}
