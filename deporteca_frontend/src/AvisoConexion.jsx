import React, { useEffect, useState } from 'react';

/**
 * Aviso bajo el menú cuando el dispositivo se queda sin conexión (#54). Al volver ofrece recargar,
 * sin hacerlo solo: se perdería lo escrito en un formulario.
 */
export default function AvisoConexion() {
    const [estado, setEstado] = useState(navigator.onLine ? 'normal' : 'sin-conexion');

    useEffect(() => {
        const sinConexion = () => setEstado('sin-conexion');
        const conConexion = () => setEstado((actual) => (actual === 'sin-conexion' ? 'ha-vuelto' : actual));
        window.addEventListener('offline', sinConexion);
        window.addEventListener('online', conConexion);
        return () => {
            window.removeEventListener('offline', sinConexion);
            window.removeEventListener('online', conConexion);
        };
    }, []);

    const claseAccion = 'font-semibold underline px-2 py-2.5';
    return (
        <div role="status">
            {estado === 'sin-conexion' && (
                <p className="bg-amber-100 text-amber-900 text-center text-sm py-2 px-4">
                    <strong>No hay conexión a internet.</strong> Para buscar y ver lugares hace falta conexión.
                </p>
            )}
            {estado === 'ha-vuelto' && (
                <p className="bg-emerald-50 text-emerald-800 text-center text-sm px-4">
                    Ha vuelto la conexión.
                    <button type="button" className={claseAccion} onClick={() => window.location.reload()}>Recargar la página</button>
                    <button type="button" className={claseAccion} onClick={() => setEstado('normal')}>Cerrar</button>
                </p>
            )}
        </div>
    );
}
