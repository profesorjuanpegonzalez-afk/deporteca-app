import React, { useCallback, useState } from 'react';
import { Routes, Route, Navigate, useNavigate } from 'react-router-dom';

import MainContent from './MainContent.jsx';
import EntityRegistrationModal from './EntityRegistrationModal.jsx';
import Header from './Header.jsx';
import Portada from './pages/Portada.jsx';
import Proximamente from './pages/Proximamente.jsx';
import FichaLugar from './pages/FichaLugar.jsx';
import Contacto from './pages/Contacto.jsx';
import useCatalogos from './hooks/useCatalogos';
import useBusquedaLugares from './hooks/useBusquedaLugares';
import { SesionProvider } from './cuenta/sesion';
import { Confirmar, Entrar, Recuperar, Registro } from './pages/cuenta/Acceso.jsx';
import { MisLugares, RequiereSesion } from './pages/cuenta/MisLugares.jsx';
import EditarLugar from './pages/cuenta/EditarLugar.jsx';

/**
 * Estructura de la web: menú, rutas y modal de alta de entidades.
 * - Catálogos de los filtros: hooks/useCatalogos.js
 * - Filtros y resultados de búsqueda: hooks/useBusquedaLugares.js
 * - Portada (buscador inicial): pages/Portada.jsx · Resultados (lista y mapa): MainContent.jsx
 * - Ficha de un lugar: pages/FichaLugar.jsx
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
    const [showEntityRegistrationModal, setShowEntityRegistrationModal] = useState(false);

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

    // Página de inicio: buscador inicial, error o resultados (#24: el menú va por encima de todas).
    let inicio;
    if (showLanding) {
        inicio = (
            <Portada
                tiposLugar={catalogos.tiposLugar}
                deportes={catalogos.deportes}
                onBuscar={handleLandingSearch}
                onRegistrarse={() => setShowEntityRegistrationModal(true)}
            />
        );
    } else if (busqueda.error) {
        inicio = (
            <div className="flex items-center justify-center min-h-screen bg-red-50 p-8">
                <div className="bg-white p-6 rounded-lg shadow-md text-center">
                    <p className="text-red-600 font-semibold mb-2">Ha ocurrido un error:</p>
                    <p className="text-gray-700">{busqueda.error}</p>
                </div>
            </div>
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
            <Header
                onInicio={() => setShowLanding(true)}
                onShowEntityRegistration={() => setShowEntityRegistrationModal(true)}
            />
            <Routes>
                <Route path="/" element={inicio} />
                <Route path="/lugar/:id" element={<FichaLugar />} />
                <Route path="/ranking" element={<Proximamente titulo="Ranking" />} />
                <Route path="/articulos" element={<Proximamente titulo="Artículos" />} />
                <Route path="/contacto" element={<Contacto />} />
                {/* «Mi espacio» de los gestores (#73). Las rutas de acceso coinciden con
                    HEADLESS_FRONTEND_URLS en settings.py (enlaces de los correos de allauth). */}
                <Route path="/cuenta" element={<RequiereSesion><MisLugares /></RequiereSesion>} />
                <Route path="/cuenta/lugar/:id" element={<RequiereSesion><EditarLugar catalogos={catalogos} /></RequiereSesion>} />
                <Route path="/cuenta/entrar" element={<Entrar />} />
                <Route path="/cuenta/registro" element={<Registro />} />
                <Route path="/cuenta/confirmar" element={<Confirmar />} />
                <Route path="/cuenta/confirmar/:key" element={<Confirmar />} />
                <Route path="/cuenta/recuperar" element={<Recuperar />} />
                <Route path="/cuenta/recuperar/:key" element={<Recuperar />} />
                <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
            <EntityRegistrationModal
                isOpen={showEntityRegistrationModal}
                onClose={() => setShowEntityRegistrationModal(false)}
            />
        </SesionProvider>
    );
}

export default App;
