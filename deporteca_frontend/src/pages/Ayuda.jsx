import React, { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { claseBoton, claseEnlace, useTitulo } from '../cuenta/ui';

const enlace = `${claseEnlace} underline`;

const ESTADOS = [
    ['En revisión', 'Hemos recibido tu lugar y lo estamos mirando. No tienes que hacer nada.'],
    ['Activo', 'Tu lugar está aprobado, pero la cuota no está pagada.'],
    ['Verificado', 'Tu lugar está aprobado y la cuota está al día. Tu ficha enseña el teléfono, el correo y la web.'],
    ['Cuota vencida', 'La cuota ha terminado. Escríbenos para renovarla.'],
    ['Documentación pendiente', 'Otro lugar tiene el mismo nombre o CIF. Escríbenos y te diremos qué documento enviar.'],
    ['Rechazado', 'No hemos aprobado tu lugar. Escríbenos para saber por qué.'],
    ['Inactivo', 'Tu lugar ya no sale en la web. Escríbenos si quieres que vuelva a salir.'],
];

const SECCIONES = [
    {
        id: 'registrar',
        titulo: 'Registrar un lugar',
        contenido: (
            <>
                <ol className="list-decimal pl-5 flex flex-col gap-2">
                    <li>Pulsa <Link to="/cuenta/alta" className={enlace}>Registrar entidad</Link>, en el menú.</li>
                    <li>Crea tu cuenta con un correo y una contraseña. Te enviamos un código a ese correo: escríbelo en la página.</li>
                    <li>Cuéntanos qué lugar es y qué deportes ofrece. Ten a mano el CIF o NIF, el identificador fiscal de la entidad o del autónomo.</li>
                    <li>Busca la dirección y elige la tuya en la lista. Así sabemos dónde va en el mapa.</li>
                </ol>
                <p>Después lo revisa el equipo de Deporteca. Mientras tanto ya puedes completar la ficha en «Mi espacio».</p>
                <p>
                    ¿Tu lugar ya sale en Deporteca y quieres gestionarlo? <Link to="/cuenta/registro" className={enlace}>Crea una cuenta</Link> y
                    escríbenos desde <Link to="/contacto" className={enlace}>Contacto</Link> con ese mismo correo.
                </p>
            </>
        ),
    },
    {
        id: 'estados',
        titulo: 'Qué significa cada estado',
        contenido: (
            <>
                <p>En «Mi espacio», cada lugar lleva una etiqueta con su estado:</p>
                <dl className="flex flex-col gap-3">
                    {ESTADOS.map(([estado, significado]) => (
                        <div key={estado}>
                            <dt className="font-semibold text-gray-900">{estado}</dt>
                            <dd>{significado}</dd>
                        </div>
                    ))}
                </dl>
                <p>
                    Al lado pone si tu lugar está «Visible en la web». Si todavía no lo está, pulsa «Editar ficha»: arriba te
                    explicamos qué falta. La primera vez que salga en la web, te avisaremos por correo.
                </p>
            </>
        ),
    },
    {
        id: 'ficha',
        titulo: 'Cambiar la ficha',
        contenido: (
            <>
                <ol className="list-decimal pl-5 flex flex-col gap-2">
                    <li>Entra en <Link to="/cuenta" className={enlace}>Mi espacio</Link> y pulsa «Editar ficha».</li>
                    <li>Cambia la descripción, el contacto o las redes y pulsa «Guardar cambios».</li>
                    <li>El logo va aparte: elige la imagen y pulsa «Subir logo».</li>
                </ol>
                <p>Los cambios no necesitan otra revisión. Si tu lugar ya sale en la web, se ven al momento.</p>
                <p>
                    El nombre, el CIF o NIF, el tipo de lugar y la dirección los cambiamos nosotros: pídelo
                    desde <Link to="/contacto" className={enlace}>Contacto</Link>.
                </p>
            </>
        ),
    },
    {
        id: 'ofertas',
        titulo: 'Las ofertas',
        contenido: (
            <>
                <p>
                    Una oferta es un deporte que se puede practicar en tu lugar. Puedes indicar también para qué edad es,
                    si es de competición y más detalles. Gracias a las ofertas te encuentra quien busca por deporte.
                </p>
                <ul className="list-disc pl-5 flex flex-col gap-2">
                    <li><strong>Añadir:</strong> en «Editar ficha», baja hasta «Oferta deportiva», elige el deporte y pulsa «Añadir oferta».</li>
                    <li><strong>Pausar:</strong> la oferta deja de verse, pero no se borra. Pulsa «Activar» para que vuelva.</li>
                    <li><strong>Borrar:</strong> la quita del todo.</li>
                </ul>
            </>
        ),
    },
    {
        id: 'acceso',
        titulo: 'La contraseña y los códigos',
        contenido: (
            <ul className="list-disc pl-5 flex flex-col gap-2">
                <li>
                    <strong>Has olvidado la contraseña o quieres cambiarla:</strong> <Link to="/cuenta/recuperar" className={enlace}>pide
                    un código</Link> con el correo de tu cuenta y elige una nueva.
                </li>
                <li>
                    <strong>No te llega el código:</strong> mira en el correo no deseado y comprueba que has escrito bien la
                    dirección. Si sigue sin llegar, pide otro.
                </li>
                <li>
                    <strong>El código no funciona:</strong> caduca pronto y solo vale en el navegador donde lo pediste. Usa el último que te haya llegado.
                </li>
            </ul>
        ),
    },
    {
        id: 'preguntar',
        titulo: 'A quién preguntar',
        contenido: (
            <>
                <p>
                    Escríbenos desde Contacto. Si es sobre tu lugar, dinos su nombre y usa el correo de tu cuenta:
                    así lo encontramos antes.
                </p>
                <Link to="/contacto" className={`${claseBoton} self-start`}>Ir a Contacto</Link>
            </>
        ),
    },
];

/** /ayuda: dudas comunes de quien gestiona un lugar. Pública: también la lee quien no puede entrar. */
function Ayuda() {
    useTitulo('Ayuda');

    // El navegador no encuentra #estados al cargar, porque React aún no ha pintado la página.
    useEffect(() => {
        const seccion = window.location.hash && document.getElementById(window.location.hash.slice(1));
        if (seccion) seccion.scrollIntoView();
        else window.scrollTo(0, 0);
    }, []);

    return (
        <main className="container mx-auto max-w-3xl p-4 flex flex-col gap-6">
            <section className="bg-white rounded-3xl shadow-xl p-4 sm:p-6 flex flex-col gap-4">
                <h1 className="text-2xl md:text-3xl font-bold text-blue-900">Ayuda</h1>
                <p className="text-gray-700">Para quien gestiona un club, un gimnasio, una piscina u otro lugar deportivo.</p>
                <nav aria-label="Temas de ayuda">
                    <ul className="grid grid-cols-1 sm:grid-cols-2 sm:gap-x-6">
                        {SECCIONES.map(({ id, titulo }) => (
                            <li key={id}><a href={`#${id}`} className={`${enlace} inline-block py-2.5`}>{titulo}</a></li>
                        ))}
                    </ul>
                </nav>
            </section>

            {SECCIONES.map(({ id, titulo, contenido }) => (
                // scroll-mt: el título no queda debajo del menú fijo.
                <section key={id} id={id} aria-labelledby={`${id}-titulo`} className="scroll-mt-24 bg-white rounded-3xl shadow-xl p-4 sm:p-6 flex flex-col gap-3 text-gray-700">
                    <h2 id={`${id}-titulo`} className="text-lg font-bold text-blue-900">{titulo}</h2>
                    {contenido}
                </section>
            ))}
        </main>
    );
}

export default Ayuda;
