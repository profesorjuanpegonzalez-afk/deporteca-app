import React, { useState } from 'react';

/**
 * Vídeo corto, sin sonido, que enseña cómo se hace algo, y los mismos pasos en imágenes.
 * Los archivos están en public/ayuda/ y se hacen con scripts/guias/grabar.sh. No se descargan hasta
 * que alguien los abre, para no gastar datos del móvil. Lo que enseña el vídeo tiene que estar
 * escrito también en la página: hay quien no puede verlo.
 * pasos: [{ imagen, texto }]; imagen = nombre del archivo, sin extensión.
 */
function Guia({ video, titulo, duracion, pasos }) {
    const [abierta, setAbierta] = useState(false);
    const [verVideo, setVerVideo] = useState(false);
    const claseResumen = 'cursor-pointer py-2.5 font-semibold text-blue-700 hover:underline';
    const claseMarco = 'w-full max-w-[20rem] rounded-2xl border border-gray-300 shadow-md bg-gray-100';

    return (
        <div className="flex flex-col gap-1 rounded-2xl bg-blue-50 px-4 py-2">
            <details onToggle={(e) => setVerVideo(e.currentTarget.open)}>
                <summary className={claseResumen}>Ver el vídeo: {titulo} ({duracion}, sin sonido)</summary>
                {verVideo && (
                    // Sin subtítulos a propósito: no hay sonido, y los pasos están escritos en la página.
                    <video
                        src={`/ayuda/${video}.mp4`}
                        controls
                        muted
                        playsInline
                        autoPlay
                        width="780"
                        height="1400"
                        aria-label={`Vídeo: ${titulo}`}
                        className={`${claseMarco} h-auto mb-3`}
                    />
                )}
            </details>
            <details onToggle={(e) => { if (e.currentTarget.open) setAbierta(true); }}>
                <summary className={claseResumen}>Ver los pasos en imágenes</summary>
                {abierta && (
                    <ol className="grid gap-6 sm:grid-cols-2 pb-3">
                        {pasos.map(({ imagen, texto }, i) => (
                            <li key={imagen} className="flex flex-col gap-2">
                                <p><strong>{i + 1}.</strong> {texto}</p>
                                <img
                                    src={`/ayuda/${imagen}.webp`}
                                    alt={`Pantalla del móvil: ${texto}`}
                                    width="780"
                                    height="1400"
                                    loading="lazy"
                                    className={`${claseMarco} h-auto`}
                                />
                            </li>
                        ))}
                    </ol>
                )}
            </details>
        </div>
    );
}

export default Guia;
