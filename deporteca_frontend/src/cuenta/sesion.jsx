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
    const [sinComprobar, setSinComprobar] = useState(false);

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
            setSinComprobar(false);
            return respuesta;
        } catch (e) {
            setUsuario(null);
            setSinComprobar(true);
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

    // Si no se pudo preguntar por la sesión, se pregunta al volver la conexión (#54). Solo entonces:
    // repetirlo con la sesión abierta podría sacar al gestor de un formulario a medias.
    useEffect(() => {
        if (!sinComprobar) return undefined;
        window.addEventListener('online', actualizar);
        return () => window.removeEventListener('online', actualizar);
    }, [sinComprobar, actualizar]);

    const valor = useMemo(
        () => ({ cargando, usuario, actualizar, fijarDesdeRespuesta, salir }),
        [cargando, usuario, actualizar, fijarDesdeRespuesta, salir],
    );
    return <SesionContext.Provider value={valor}>{children}</SesionContext.Provider>;
}

export const useSesion = () => useContext(SesionContext);
