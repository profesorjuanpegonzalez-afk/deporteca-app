import React from 'react';
import { Link } from 'react-router-dom';
import PaginaTemas from '../PaginaTemas.jsx';
import { SelloVerificado } from '../LugarCard';
import { claseBoton, claseEnlace } from '../cuenta/ui';

const enlace = `${claseEnlace} underline`;

// Los textos valen con los dos valores de DEPORTECA_MOSTRAR_NO_VERIFICADOS. El orden es el de
// `busqueda_avanzada` (lugares/views.py): si cambia allí, hay que cambiarlo aquí.
const SECCIONES = [
    {
        id: 'buscar',
        titulo: 'Buscar un lugar',
        contenido: (
            <>
                <ol className="list-decimal pl-5 flex flex-col gap-2">
                    <li>
                        En el <Link to="/" className={enlace}>inicio</Link>, elige el tipo de lugar, el deporte o la zona.
                        Puedes rellenar solo uno, o ninguno para verlos todos.
                    </li>
                    <li>Pulsa «Buscar» para ver una lista o «Ver en el mapa» para verlos en el mapa. Puedes cambiar de una a otro cuando quieras.</li>
                    <li>Usa los filtros para acercarte a lo que buscas: edad, competición, lugares accesibles y más.</li>
                    <li>Pulsa un lugar para abrir su ficha, con su dirección y los deportes que ofrece.</li>
                </ol>
                <p>
                    En la caja de texto puedes escribir un nombre, un deporte o una dirección. Da igual si pones las tildes o no.
                </p>
                <p>
                    En «Cerca de», usa tu ubicación o escribe una dirección: verás a qué distancia está cada lugar,
                    en línea recta. También puedes poner una distancia máxima.
                </p>
            </>
        ),
    },
    {
        id: 'verificado',
        titulo: 'Qué significan el borde verde y «Verificado»',
        contenido: (
            <>
                <div><SelloVerificado /></div>
                <p>
                    El equipo de Deporteca ha aprobado el lugar y quien lo gestiona tiene la cuota al día. Su ficha
                    puede enseñar el teléfono, el correo y la web.
                </p>
                <p>
                    Si un lugar sale sin borde verde, también lo hemos aprobado, pero no tiene la cuota al día. Su ficha
                    no enseña esos datos.
                </p>
                <p>«Verificado» no es una nota: no dice si un lugar es mejor o peor que otro.</p>
            </>
        ),
    },
    {
        id: 'orden',
        titulo: 'En qué orden salen los lugares',
        contenido: (
            <>
                <p>Los lugares verificados salen siempre primero. Después, depende de lo que busques:</p>
                <ul className="list-disc pl-5 flex flex-col gap-2">
                    <li><strong>Si has puesto una ubicación:</strong> del más cercano al más lejano.</li>
                    <li><strong>Si has escrito un texto:</strong> primero los que lo llevan en el nombre.</li>
                    <li><strong>En los demás casos:</strong> por orden alfabético.</li>
                </ul>
            </>
        ),
    },
    {
        id: 'contactar',
        titulo: 'Contactar con un lugar',
        contenido: (
            <>
                <p>
                    Abre su ficha y mira el apartado «Contacto». Ahí están los datos que ha puesto el lugar:
                    llámales o escríbeles directamente para preguntar por horarios, precios o plazas.
                </p>
                <p>«Cómo llegar» abre la ruta en Google Maps.</p>
                <p>
                    Deporteca no gestiona reservas ni inscripciones. Si ves un dato equivocado en una ficha,
                    avísanos desde <Link to="/contacto" className={enlace}>Contacto</Link>.
                </p>
            </>
        ),
    },
    {
        id: 'registrar',
        titulo: 'Registrar tu lugar',
        contenido: (
            <>
                <p>
                    ¿Gestionas un club, un gimnasio, una piscina u otro lugar deportivo? Crea una cuenta y cuéntanos cómo
                    es. Lo revisamos antes de que salga en la web.
                </p>
                <p>
                    En la <Link to="/ayuda" className={enlace}>página de ayuda</Link> te lo explicamos paso a paso.
                </p>
                <Link to="/cuenta/alta" className={`${claseBoton} self-start`}>Registrar entidad</Link>
            </>
        ),
    },
];

/** /como-funciona: cómo buscar y qué significa lo que se ve. Para visitantes; la de gestores es /ayuda. */
function ComoFunciona() {
    return (
        <PaginaTemas
            titulo="Cómo funciona"
            intro="Deporteca te ayuda a encontrar clubes, gimnasios, piscinas y otros lugares donde hacer deporte."
            secciones={SECCIONES}
        />
    );
}

export default ComoFunciona;
