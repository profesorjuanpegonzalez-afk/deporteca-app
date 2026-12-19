import { useEffect, useState } from 'react';
import { backendApiBase } from '../config';

/**
 * Catálogos para los filtros (deportes, provincias, sexos...), cargados una vez desde Django.
 * Si falla la carga, los desplegables quedan vacíos, `falloCatalogos` es true (la portada y los
 * filtros lo dicen) y el error va a la consola.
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
        // Servicios de la instalación (vestuarios, parking…), no de la oferta deportiva.
        serviciosLugar: [],
        falloCatalogos: false,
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
                    'servicios',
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
                    serviciosData,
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
                    serviciosLugar: serviciosData || [],
                    falloCatalogos: false,
                });
            } catch (e) {
                console.error('Error cargando catálogos backend:', e);
                setCatalogos(previos => ({ ...previos, falloCatalogos: true }));
                // Sin conexión al abrir la app (#54): otra vez cuando vuelva.
                window.addEventListener('online', cargar, { once: true });
            }
        };

        cargar();
        return () => window.removeEventListener('online', cargar);
    }, []);

    return catalogos;
}
