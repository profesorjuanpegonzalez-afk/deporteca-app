import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { auth } from './api';

// Sesión del gestor (#73), compartida por el menú y las pantallas de «Mi espacio».
const SesionContext = createContext({
    cargando: true,
    usuario: null,
    actualizar: async () => {},
    fijarDesdeRespuesta: () => {},
    salir: async () => {},
});

export function SesionProvider({ children }) {
    const [cargando, setCargando] = useState(true);
    const [usuario, setUsuario] = useState(null);

    // Las respuestas de allauth traen el estado de la sesión: 200 = dentro, 401 = fuera.
    const fijarDesdeRespuesta = useCallback(({ status, datos }) => {
        if (status === 200 && datos?.meta?.is_authenticated) setUsuario(datos.data?.user || null);
        else if (status === 401 || status === 410) setUsuario(null);
    }, []);

    // GET /auth/session también deja la cookie csrftoken para los POST siguientes.
    const actualizar = useCallback(async () => {
        try {
            const respuesta = await auth('/auth/session');
            fijarDesdeRespuesta(respuesta);
            return respuesta;
        } catch (e) {
            setUsuario(null);
            return { status: 0, datos: null };
        } finally {
            setCargando(false);
        }
    }, [fijarDesdeRespuesta]);

    const salir = useCallback(async () => {
        try {
            await auth('/auth/session', { method: 'DELETE' });
        } finally {
            setUsuario(null);
        }
    }, []);

    useEffect(() => { actualizar(); }, [actualizar]);

    const valor = useMemo(
        () => ({ cargando, usuario, actualizar, fijarDesdeRespuesta, salir }),
        [cargando, usuario, actualizar, fijarDesdeRespuesta, salir],
    );
    return <SesionContext.Provider value={valor}>{children}</SesionContext.Provider>;
}

export const useSesion = () => useContext(SesionContext);
