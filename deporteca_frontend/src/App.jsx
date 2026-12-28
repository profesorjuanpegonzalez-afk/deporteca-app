import React, { useCallback, useState } from 'react';
import { Routes, Route, Navigate, useNavigate } from 'react-router-dom';

import MainContent from './MainContent.jsx';
import Header from './Header.jsx';
import Pie from './Pie.jsx';
import Portada from './pages/Portada.jsx';
import Ranking from './pages/Ranking.jsx';
import FichaLugar from './pages/FichaLugar.jsx';
import Contacto from './pages/Contacto.jsx';
import Ayuda from './pages/Ayuda.jsx';
import ComoFunciona from './pages/ComoFunciona.jsx';
import { AvisoLegal, Cookies, Privacidad, Terminos } from './pages/Legal.jsx';
import Articulos from './pages/Articulos.jsx';
import ArticuloPagina from './pages/ArticuloPagina.jsx';
import useCatalogos from './hooks/useCatalogos';
import useBusquedaLugares from './hooks/useBusquedaLugares';
import { SesionProvider } from './cuenta/sesion';
import { Confirmar, Entrar, Recuperar, Registro } from './pages/cuenta/Acceso.jsx';
import { MisLugares, RequiereSesion } from './pages/cuenta/MisLugares.jsx';
import EditarLugar from './pages/cuenta/EditarLugar.jsx';
import AsistenteAlta from './pages/cuenta/AsistenteAlta.jsx';

/**
 * Estructura de la web: menú y rutas.
 * - Alta de un lugar (asistente en 3 pasos con cuenta de gestor): pages/cuenta/AsistenteAlta.jsx
 * - Catálogos de los filtros: hooks/useCatalogos.js
 * - Filtros y resultados de búsqueda: hooks/useBusquedaLugares.js
 * - Portada (buscador inicial): pages/Portada.jsx · Resultados (lista y mapa): MainContent.jsx
 * - Ficha de un lugar: pages/FichaLugar.jsx
 * - Listado de artículos: pages/Articulos.jsx · Página de un artículo: pages/ArticuloPagina.jsx
 * - Ayuda para quien gestiona un lugar: pages/Ayuda.jsx · Para visitantes: pages/ComoFunciona.jsx
 * - Textos legales: pages/Legal.jsx · Enlaces a ellos, en el pie: Pie.jsx
 * - Ranking (lo más buscado y los lugares más vistos): pages/Ranking.jsx
 */
function App() {
    const navigate = useNavigate();
    const catalogos = useCatalogos();
    const busqueda = useBusquedaLugares({
        comunidadesAutonomas: catalogos.comunidadesAutonomas,
        provincias: catalogos.provincias,
    });

    const [showLanding, setShowLanding] = useState(true);
    const [activeView, setActiveView] = useState('list');

    // Cada lugar tiene su ficha con URL propia (#45).
    const handlePlaceClick = useCallback((place) => {
        navigate(`/lugar/${place.id}`);
    }, [navigate]);

    const { buscarDesdePortada } = busqueda;
    const handleLandingSearch = useCallback(({ tipoLugar, deporte, ubicacion, modoMapa }) => {
        buscarDesdePortada({ tipoLugar, deporte, ubicacion });
        setShowLanding(false);
        setActiveView(modoMapa ? 'map' : 'list');
    }, [buscarDesdePortada]);

    // Página de inicio: buscador inicial o resultados (#24: el menú va por encima de todas).
    let inicio;
    if (showLanding) {
        inicio = (
            <Portada
                tiposLugar={catalogos.tiposLugar}
                deportes={catalogos.deportes}
                falloCatalogos={catalogos.falloCatalogos}
                onBuscar={handleLandingSearch}
            />
        );
    } else {
        inicio = (
            <MainContent
                {...catalogos}
                {...busqueda}
                activeView={activeView}
                setActiveView={setActiveView}
                handlePlaceClick={handlePlaceClick}
            />
        );
    }

    return (
        <SesionProvider>
            <Header onInicio={() => setShowLanding(true)} />
            <Routes>
                <Route path="/" element={inicio} />
                <Route path="/lugar/:id" element={<FichaLugar />} />
                <Route path="/ranking" element={<Ranking catalogos={catalogos} />} />
                <Route path="/articulos" element={<Articulos />} />
                <Route path="/articulos/:slug" element={<ArticuloPagina />} />
                <Route path="/contacto" element={<Contacto />} />
                <Route path="/ayuda" element={<Ayuda />} />
                <Route path="/como-funciona" element={<ComoFunciona />} />
                <Route path="/aviso-legal" element={<AvisoLegal />} />
                <Route path="/privacidad" element={<Privacidad />} />
                <Route path="/cookies" element={<Cookies />} />
                <Route path="/terminos" element={<Terminos />} />
                {/* «Mi espacio» de los gestores (#73). Las rutas de acceso coinciden con
                    HEADLESS_FRONTEND_URLS en settings.py (enlaces de los correos de allauth). */}
                <Route path="/cuenta" element={<RequiereSesion><MisLugares /></RequiereSesion>} />
                <Route path="/cuenta/lugar/:id" element={<RequiereSesion><EditarLugar catalogos={catalogos} /></RequiereSesion>} />
                {/* Alta guiada (#32): el paso 1 crea la cuenta, así que no pide sesión. */}
                <Route path="/cuenta/alta" element={<AsistenteAlta catalogos={catalogos} />} />
                <Route path="/cuenta/entrar" element={<Entrar />} />
                <Route path="/cuenta/registro" element={<Registro />} />
                <Route path="/cuenta/confirmar" element={<Confirmar />} />
                <Route path="/cuenta/confirmar/:key" element={<Confirmar />} />
                <Route path="/cuenta/recuperar" element={<Recuperar />} />
                <Route path="/cuenta/recuperar/:key" element={<Recuperar />} />
                <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
            <Pie />
        </SesionProvider>
    );
}

export default App;
