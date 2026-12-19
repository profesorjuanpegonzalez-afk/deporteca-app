import React, { useEffect, useRef } from 'react';
import appLogo from './assets/logo.png';
import { urlComoLlegar } from './comoLlegar';
import { formatearDistancia } from './distancia';
import { registrarInteraccion } from './interacciones';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

// Leaflet busca sus iconos por defecto junto a su CSS, y al compilar cambian de sitio.
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
    iconRetinaUrl: 'https://unpkg.com/leaflet@1.7.1/dist/images/marker-icon-2x.png',
    iconUrl: 'https://unpkg.com/leaflet@1.7.1/dist/images/marker-icon.png',
    shadowUrl: 'https://unpkg.com/leaflet@1.7.1/dist/images/marker-shadow.png',
});

// Teselas del mapa: OpenStreetMap por defecto. Para usar otro proveedor
// (por ejemplo, con clave en producción) define las variables en .env.
const MAP_TILE_URL = import.meta.env.VITE_MAP_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const MAP_TILE_ATTRIBUTION = import.meta.env.VITE_MAP_TILE_ATTRIBUTION
    || '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';

// Los marcadores se construyen como HTML: todo dato del lugar se escapa antes de insertarlo,
// para que un nombre con etiquetas (p. ej. desde el formulario de alta) se vea como texto.
const escaparHtml = (valor) => String(valor ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');

// Marcador del punto de partida (#42): un punto azul con halo, distinto de los logos de los lugares.
const iconoOrigen = L.divIcon({
    className: 'marcador-origen',
    html: '<span style="display:block;width:18px;height:18px;border-radius:50%;background:#2563eb;border:3px solid white;box-shadow:0 0 0 4px rgba(37,99,235,0.35),0 1px 4px rgba(0,0,0,0.4);"></span>',
    iconSize: [18, 18],
    iconAnchor: [9, 9],
    popupAnchor: [0, -10],
});

/**
 * Mapa de resultados (Leaflet).
 * Con punto de partida (origen = { latitude, longitude }) muestra el marcador «Estás aquí»
 * (o «Punto de partida» si es una dirección), el círculo del radio y un botón para centrar el mapa.
 */
function MapComponent({
    lugares,
    openPlaceDetail,
    selectedPlace,
    origen = null,
    origenEsMiUbicacion = false,
    origenTexto = '',
    radioKm = '',
    // En móvil la columna de resultados no tiene alto propio (el mapa quedaba a 0 px): 70vh.
    // En escritorio la columna es flex: el mapa ocupa lo que dejan libre el título y «Cargar más»
    // (con `h-full` medía lo mismo que la columna entera y se salía por debajo).
    // Dentro de una caja con alto fijo (la ficha), pasar 'h-full': si el mapa es más alto que
    // la caja, su centro, donde está el marcador, queda recortado (#53).
    alto = 'h-[70vh] lg:h-auto lg:flex-1 lg:min-h-[70vh]',
}) {

    // Función para obtener el logo igual que en la vista lista
    const getLogoSrc = lugar => {
        if (lugar.logo_url && typeof lugar.logo_url === 'string' && lugar.logo_url.startsWith('http')) return lugar.logo_url;
        if (lugar.logoUrl && typeof lugar.logoUrl === 'string' && lugar.logoUrl.startsWith('http')) return lugar.logoUrl;
        if (lugar.logo && typeof lugar.logo === 'string' && lugar.logo.startsWith('http')) return lugar.logo;
        return appLogo;
    };

    const mapRef = useRef(null);
    const tileLayerRef = useRef(null);
    const markersRef = useRef([]);
    const popupRef = useRef(null);
    const origenCapaRef = useRef(null);
    const etiquetaOrigen = origenEsMiUbicacion ? 'Estás aquí' : 'Punto de partida';

    // Inicialización del mapa (se ejecuta solo una vez)
    useEffect(() => {
        const mapContainer = document.getElementById('map-container');
        if (!mapContainer) {
            console.error("No se encontró el elemento con id 'map-container'.");
            return;
        }

        if (!mapRef.current) {
            mapRef.current = L.map('map-container').setView([40.416775, -3.703790], 6);
            tileLayerRef.current = L.tileLayer(MAP_TILE_URL, {
                attribution: MAP_TILE_ATTRIBUTION,
                maxZoom: 19
            }).addTo(mapRef.current);
        }

        return () => {
            if (popupRef.current) {
                try { popupRef.current.remove(); } catch (e) {}
                popupRef.current = null;
            }
            if (mapRef.current) {
                try { mapRef.current.remove(); } catch (e) {}
                mapRef.current = null;
            }
        };
    }, []);

    // Actualización de marcadores cuando cambian 'lugares' o 'selectedPlace'
    useEffect(() => {
        if (!mapRef.current) return;

        // Elimina marcadores previos
        markersRef.current.forEach(m => {
            try { mapRef.current.removeLayer(m); } catch (e) {}
        });
        markersRef.current = [];

        lugares.forEach(lugar => {
            if (lugar.latitud && lugar.longitud) {
                const logoSrc = getLogoSrc(lugar);
                const customIcon = L.divIcon({
                    className: 'custom-map-marker',
                    html: `
                        <div style="text-align: center; display: flex; flex-direction: column; align-items: center; width: 60px;">
                            <img src="${escaparHtml(logoSrc)}" style="width: 30px; height: 30px; border-radius: 50%; border: 2px solid #61dafb; object-fit: cover; background-color: white;" onerror="this.onerror=null;this.src='https://placehold.co/30x30/cccccc/000000?text=Logo';" />
                            <span style="font-size: 0.7em; font-weight: bold; color: #333; margin-top: 2px; text-shadow: 0 0 2px white; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 60px;">${escaparHtml(lugar.nombre)}</span>
                        </div>
                    `,
                    iconSize: [60, 60],
                    iconAnchor: [30, 60],
                    popupAnchor: [0, -60]
                });

                const marker = L.marker([lugar.latitud, lugar.longitud], {
                    icon: customIcon,
                    title: lugar.nombre,  // Leaflet lo pone como atributo, sin interpretar HTML
                    alt: lugar.nombre,
                }).addTo(mapRef.current);
                marker.on('click', () => {
                    if (popupRef.current) {
                        try { popupRef.current.remove(); } catch (e) {}
                        popupRef.current = null;
                    }
                    const comoLlegar = urlComoLlegar(lugar);
                    const enlaceComoLlegar = comoLlegar
                        ? `<br><a href="${escaparHtml(comoLlegar)}" target="_blank" rel="noopener noreferrer" data-como-llegar>Cómo llegar</a>`
                        : '';
                    const distancia = formatearDistancia(lugar.distancia_km);
                    const lineaDistancia = distancia ? `<br>${escaparHtml(distancia)}` : '';
                    // El popup se queda abierto (nombre, distancia, enlaces); la ficha se abre con
                    // «Ver ficha», no al pulsar el marcador, para que se pueda leer la distancia (#42).
                    const contenido = document.createElement('div');
                    contenido.innerHTML = `<b>${escaparHtml(lugar.nombre)}</b>${lineaDistancia}`
                        + `<br><a href="/lugar/${encodeURIComponent(lugar.id)}" data-ver-ficha>Ver ficha</a>`
                        + enlaceComoLlegar;
                    contenido.querySelector('[data-ver-ficha]').addEventListener('click', (e) => {
                        if (typeof openPlaceDetail !== 'function') return;
                        e.preventDefault();
                        try { openPlaceDetail(lugar); } catch (err) { console.error(err); }
                    });
                    // Clic en «Cómo llegar» desde el mapa de resultados (#46). El mapa de la ficha y de
                    // la vista previa de «Mi espacio» no tiene openPlaceDetail: ahí no se cuenta.
                    const enlaceRuta = contenido.querySelector('[data-como-llegar]');
                    if (enlaceRuta && typeof openPlaceDetail === 'function') {
                        enlaceRuta.addEventListener('click', () => registrarInteraccion(lugar.id, 'como_llegar'));
                    }
                    popupRef.current = L.popup({
                        closeOnClick: false,
                        autoClose: false,
                        maxWidth: 200,  // que quepa en el mapa de un móvil de 320 px (#53)
                        autoPanPaddingTopLeft: [10, 60],  // sin quedar bajo «Centrar en…»
                    })
                        .setLatLng([lugar.latitud, lugar.longitud])
                        .setContent(contenido)
                        .openOn(mapRef.current);
                });

                markersRef.current.push(marker);
            }
        });

        // El encuadre incluye el punto de partida, para ver dónde está uno respecto a los lugares.
        const latLngs = lugares.filter(l => l.latitud && l.longitud).map(l => [l.latitud, l.longitud]);
        if (origen) latLngs.push([origen.latitude, origen.longitude]);
        if (latLngs.length > 1) {
            try { const bounds = L.latLngBounds(latLngs); mapRef.current.fitBounds(bounds, { padding: [50, 50], maxZoom: 15 }); } catch (e) {}
        } else if (latLngs.length === 1) {
            try { mapRef.current.setView(latLngs[0], 14); } catch (e) {}
        }

        if (selectedPlace && selectedPlace.latitud && selectedPlace.longitud) {
            try { mapRef.current.setView([selectedPlace.latitud, selectedPlace.longitud], 14, { animate: true }); } catch (e) {}
        }
    }, [lugares, openPlaceDetail, selectedPlace, origen]);

    // Punto de partida y círculo del radio (#42).
    useEffect(() => {
        if (!mapRef.current) return;
        if (origenCapaRef.current) {
            try { mapRef.current.removeLayer(origenCapaRef.current); } catch (e) {}
            origenCapaRef.current = null;
        }
        if (!origen) return;
        const centro = [origen.latitude, origen.longitude];
        const capa = L.layerGroup();
        const radio = Number(radioKm);
        if (radio > 0) {
            L.circle(centro, {
                radius: radio * 1000,
                color: '#2563eb', weight: 1, fillColor: '#2563eb', fillOpacity: 0.06, interactive: false,
            }).addTo(capa);
        }
        const detalle = !origenEsMiUbicacion && origenTexto ? `<br>${escaparHtml(origenTexto)}` : '';
        L.marker(centro, { icon: iconoOrigen, title: etiquetaOrigen, zIndexOffset: 1000, keyboard: true })
            .bindTooltip(etiquetaOrigen, { direction: 'top', offset: [0, -10] })
            .bindPopup(`<b>${escaparHtml(etiquetaOrigen)}</b>${detalle}`)
            .addTo(capa);
        capa.addTo(mapRef.current);
        origenCapaRef.current = capa;
    }, [origen, origenEsMiUbicacion, origenTexto, radioKm, etiquetaOrigen]);

    const centrarEnOrigen = () => {
        if (!mapRef.current || !origen) return;
        try { mapRef.current.setView([origen.latitude, origen.longitude], 14, { animate: true }); } catch (e) {}
    };

    const lugaresConCoordenadas = lugares.filter(l => l.latitud && l.longitud);
    return (
        // `isolate`: las capas de Leaflet (z-index 400-1000) no tapan el menú fijo ni el botón de vista.
        <div className={`relative isolate w-full ${alto}`}>
            <div id="map-container" style={{ height: '100%', width: '100%' }}></div>
            {origen && (
                <button
                    type="button"
                    onClick={centrarEnOrigen}
                    className="absolute top-3 right-3 bg-white text-blue-700 font-semibold text-sm px-3 py-2.5 rounded-xl shadow-md border border-blue-600 hover:bg-blue-50"
                    style={{ zIndex: 1000 }}
                >
                    <span aria-hidden="true">◎ </span>
                    {origenEsMiUbicacion ? 'Centrar en mi ubicación' : 'Centrar en el punto de partida'}
                </button>
            )}
            {/* Sin lugares no se dice nada aquí: la página de resultados ya lo explica encima. */}
            {lugares.length > 0 && lugaresConCoordenadas.length === 0 && (
                <div style={{ position: 'absolute', top: '50%', left: '50%', transform: 'translate(-50%, -50%)', background: 'rgba(255,255,255,0.9)', padding: '2rem', borderRadius: '1rem', boxShadow: '0 2px 8px #0002', zIndex: 10, textAlign: 'center' }}>
                    <span className="text-gray-700 text-lg font-semibold">Estos lugares no tienen su ubicación en el mapa. Puedes verlos en la lista.</span>
                </div>
            )}
        </div>
    );
}

export default MapComponent;
