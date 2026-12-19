import React, { useEffect } from 'react';
import { claseEnlace, useTitulo } from './cuenta/ui';

/**
 * Página de textos por temas, con índice arriba (/ayuda y /como-funciona).
 * secciones: [{ id, titulo, contenido }]. Se puede enlazar una con #id.
 */
function PaginaTemas({ titulo, intro, secciones }) {
    useTitulo(titulo);

    // El navegador no encuentra #estados al cargar, porque React aún no ha pintado la página.
    useEffect(() => {
        const seccion = window.location.hash && document.getElementById(window.location.hash.slice(1));
        if (seccion) seccion.scrollIntoView();
        else window.scrollTo(0, 0);
    }, []);

    return (
        <main className="container mx-auto max-w-3xl p-4 flex flex-col gap-6">
            <section className="bg-white rounded-3xl shadow-xl p-4 sm:p-6 flex flex-col gap-4">
                <h1 className="text-2xl md:text-3xl font-bold text-blue-900">{titulo}</h1>
                <p className="text-gray-700">{intro}</p>
                <nav aria-label="Temas de esta página">
                    <ul className="grid grid-cols-1 sm:grid-cols-2 sm:gap-x-6">
                        {secciones.map(({ id, titulo: tema }) => (
                            <li key={id}><a href={`#${id}`} className={`${claseEnlace} underline inline-block py-2.5`}>{tema}</a></li>
                        ))}
                    </ul>
                </nav>
            </section>

            {secciones.map(({ id, titulo: tema, contenido }) => (
                // scroll-mt: el título no queda debajo del menú fijo.
                <section key={id} id={id} aria-labelledby={`${id}-titulo`} className="scroll-mt-24 bg-white rounded-3xl shadow-xl p-4 sm:p-6 flex flex-col gap-3 text-gray-700">
                    <h2 id={`${id}-titulo`} className="text-lg font-bold text-blue-900">{tema}</h2>
                    {contenido}
                </section>
            ))}
        </main>
    );
}

export default PaginaTemas;
