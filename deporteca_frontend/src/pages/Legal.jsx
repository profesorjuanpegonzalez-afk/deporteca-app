import React from 'react';
import { Link } from 'react-router-dom';
import PaginaTemas from '../PaginaTemas.jsx';
import { titularLegal } from '../config';
import { claseEnlace } from '../cuenta/ui';

/**
 * Textos legales (#63): /aviso-legal, /privacidad, /cookies y /terminos. Los enlaces están en Pie.jsx.
 * Los datos del titular no se escriben aquí: vienen de la configuración (VITE_LEGAL_*, ver config.js).
 * Si la app empieza a guardar otro dato, otra cookie o a usar otro servicio externo, hay que
 * cambiar también estos textos (la lista está en docs/es/traspaso.md).
 */

const ACTUALIZADO = 'Última actualización: 28 de diciembre de 2026.';
const enlace = `${claseEnlace} underline`;
const lista = 'list-disc pl-5 flex flex-col gap-2';

function Correo() {
    const { correo } = titularLegal;
    if (!correo) return <Link to="/contacto" className={enlace}>la página de contacto</Link>;
    return <a href={`mailto:${correo}`} className={`${enlace} break-all`}>{correo}</a>;
}

function DatosTitular() {
    const { nombre, nif, domicilio, correo } = titularLegal;
    const datos = [['Titular', nombre], ['NIF', nif], ['Domicilio', domicilio], ['Correo electrónico', correo && <Correo />]];
    return (
        <dl className="grid grid-cols-1 sm:grid-cols-[max-content_1fr] gap-x-4 gap-y-1">
            {datos.map(([etiqueta, valor]) => (
                <React.Fragment key={etiqueta}>
                    <dt className="font-semibold">{etiqueta}</dt>
                    <dd className="mb-2 sm:mb-0">{valor || 'Pendiente de completar'}</dd>
                </React.Fragment>
            ))}
        </dl>
    );
}

const AVISO = [
    {
        id: 'titular',
        titulo: 'Titular de la web',
        contenido: (
            <>
                <p>
                    En cumplimiento del artículo 10 de la Ley 34/2002, de 11 de julio, de Servicios de la Sociedad de la
                    Información y de Comercio Electrónico (LSSI-CE), estos son los datos del titular de Deporteca:
                </p>
                <DatosTitular />
            </>
        ),
    },
    {
        id: 'objeto',
        titulo: 'Objeto',
        contenido: (
            <p>
                Esta web ofrece un directorio informativo y una plataforma de visibilidad para centros, clubes,
                instalaciones y profesionales del ámbito deportivo. En la fase actual de lanzamiento piloto, la plataforma
                es de carácter informativo y gratuito, sin que exista todavía pasarela de pago ni contratación comercial
                directa a través de la web.
            </p>
        ),
    },
    {
        id: 'propiedad',
        titulo: 'Propiedad intelectual e industrial',
        contenido: (
            <p>
                Todos los contenidos del sitio web (textos, diseño, logotipos, código fuente y estructura) son titularidad
                del titular de la web o se utilizan bajo licencia. Los nombres comerciales, marcas o logotipos de los
                centros deportivos mostrados en el directorio pertenecen a sus respectivos propietarios y se incluyen con
                fines exclusivamente informativos y de referencia.
            </p>
        ),
    },
    {
        id: 'responsabilidad',
        titulo: 'Responsabilidad de los contenidos',
        contenido: (
            <>
                <p>
                    El titular no se responsabiliza del uso indebido que los usuarios o terceros puedan hacer de la
                    información publicada, ni de la exactitud de los datos gestionados directamente por los responsables de
                    cada perfil deportivo.
                </p>
                <p>
                    Si detectas algún dato inexacto o quieres pedir la modificación o retirada de la ficha de tu centro,
                    puedes escribir a <Correo />.
                </p>
            </>
        ),
    },
    {
        id: 'enlaces',
        titulo: 'Enlaces externos',
        contenido: (
            <p>
                La web puede contener enlaces a sitios web de terceros (como páginas de clubes o instalaciones). El titular
                no ejerce control alguno sobre dichos sitios y no asume ninguna responsabilidad por sus contenidos.
            </p>
        ),
    },
];

const PRIVACIDAD = [
    { id: 'responsable', titulo: 'Responsable del tratamiento', contenido: <DatosTitular /> },
    {
        id: 'datos',
        titulo: 'Qué datos recogemos y para qué',
        contenido: (
            <ul className={lista}>
                <li><strong>Cuenta de gestor:</strong> correo y contraseña (se guarda cifrada y no se puede leer), para entrar, enviarte códigos de acceso y avisarte de cambios en tu cuenta o en tu lugar.</li>
                <li><strong>Alta y gestión de un lugar:</strong> persona de contacto, correo, teléfono, CIF / NIF, dirección, web y redes, para validar y administrar el perfil. La ficha pública puede mostrar la dirección, las redes y, si el lugar está verificado, el teléfono, el correo y la web.</li>
                <li><strong>Contacto:</strong> nombre, correo, asunto y mensaje, para responder a tu consulta.</li>
                <li><strong>Búsquedas:</strong> los filtros, el texto escrito, el número de resultados y la fecha, para hacer estadísticas y el ranking. No guardamos quién busca, su IP ni su navegador. No escribas datos personales en el buscador.</li>
                <li><strong>Visitas y clics:</strong> cuántas veces al día se abre la ficha de cada lugar o se pulsa un contacto. Solo es un recuento: no guardamos quién lo hace.</li>
                <li><strong>Funcionamiento y seguridad:</strong> la dirección IP se usa para limitar el número de peticiones y puede quedar en los registros técnicos del servidor, para prevenir usos fraudulentos o accesos no autorizados.</li>
                <li><strong>Tu ubicación:</strong> solo si la activas en «Cerca de», para calcular a qué distancia está cada lugar.</li>
            </ul>
        ),
    },
    {
        id: 'base-legal',
        titulo: 'Base legal',
        contenido: (
            <ul className={lista}>
                <li>El <strong>consentimiento</strong>, al enviar una solicitud de contacto o de gestión de perfil, o al activar tu ubicación.</li>
                <li>La <strong>ejecución de la relación de uso</strong> de la plataforma, para los responsables que gestionan su ficha.</li>
                <li>El <strong>interés legítimo</strong>, para el mantenimiento técnico, la seguridad de la web, las estadísticas de uso y la publicación de información pública básica de centros deportivos.</li>
            </ul>
        ),
    },
    {
        id: 'conservacion',
        titulo: 'Cuánto tiempo los conservamos',
        contenido: (
            <p>
                Los datos se conservarán mientras exista un perfil activo o una relación de uso con la plataforma, o hasta
                que pidas su supresión. Después podrán mantenerse bloqueados durante los plazos estrictamente necesarios
                para atender posibles responsabilidades legales.
            </p>
        ),
    },
    {
        id: 'destinatarios',
        titulo: 'Quién más interviene',
        contenido: (
            <>
                <p>No se cederán datos a terceros salvo obligación legal. Para prestar el servicio utilizamos estos proveedores:</p>
                <ul className={lista}>
                    <li><strong>Alojamiento del servidor:</strong> Hetzner Online GmbH (servidores en Finlandia, Unión Europea).</li>
                    <li><strong>Red, seguridad y DNS:</strong> Cloudflare, Inc.</li>
                    <li><strong>Correo electrónico:</strong> IONOS.</li>
                </ul>
                <p>Además, al usar la web intervienen estos servicios externos:</p>
                <ul className={lista}>
                    <li><strong>OpenStreetMap:</strong> tu navegador le pide las imágenes del mapa y, al hacerlo, recibe tu dirección IP. También busca las direcciones que se escriben en la web; esas búsquedas las envía nuestro servidor, sin tu IP.</li>
                    <li><strong>Google Fonts:</strong> tu navegador le pide los tipos de letra y, al hacerlo, recibe tu dirección IP.</li>
                </ul>
                <p>Cloudflare y Google pueden tratar datos fuera de la Unión Europea.</p>
            </>
        ),
    },
    {
        id: 'derechos',
        titulo: 'Tus derechos',
        contenido: (
            <>
                <p>
                    Puedes ejercer en cualquier momento tus derechos de acceso, rectificación, supresión, oposición,
                    limitación del tratamiento y portabilidad, y retirar tu consentimiento, escribiendo a <Correo /> e
                    indicando el derecho que quieres ejercer.
                </p>
                <p>
                    Si consideras que no se han atendido tus derechos, puedes presentar una reclamación ante la{' '}
                    <a href="https://www.aepd.es" target="_blank" rel="noopener noreferrer" className={enlace}>Agencia Española de Protección de Datos</a>.
                </p>
            </>
        ),
    },
];

const COOKIES = [
    {
        id: 'cuales',
        titulo: 'Qué guarda esta web en tu navegador',
        contenido: (
            <>
                <p>Solo lo necesario para que funcione. No requiere consentimiento previo, según el artículo 22.2 de la LSSI-CE.</p>
                <ul className={lista}>
                    <li><strong>csrftoken</strong> (cookie propia): protege los formularios. Se crea al abrir la web.</li>
                    <li><strong>sessionid</strong> (cookie propia): mantiene tu sesión. Se crea al registrarte o entrar.</li>
                    <li><strong>deporteca-recorrido-visto</strong> (almacenamiento del navegador): recuerda que ya has visto el recorrido de «Mi espacio», para no repetirlo. No contiene datos personales.</li>
                    <li><strong>Copia de los archivos de la web</strong> (programa, estilos y logo): permite abrirla sin conexión. No contiene datos personales.</li>
                    <li><strong>Cookies de seguridad de Cloudflare:</strong> Cloudflare puede crear alguna para proteger la web frente a ataques.</li>
                </ul>
            </>
        ),
    },
    {
        id: 'analitica',
        titulo: 'Publicidad y analítica',
        contenido: (
            <p>
                No usamos cookies de publicidad ni de analítica. Si en el futuro las incorporamos, antes te pediremos permiso
                con un aviso en el que podrás aceptarlas, rechazarlas o configurarlas.
            </p>
        ),
    },
    {
        id: 'desactivar',
        titulo: 'Cómo desactivarlas o eliminarlas',
        contenido: (
            <>
                <p>
                    Puedes permitir, bloquear o eliminar las cookies desde las opciones de tu navegador (Chrome, Firefox,
                    Safari, Edge, etc.). Si desactivas las cookies técnicas, es posible que algunas funciones, como el
                    acceso a la gestión de perfiles, no funcionen correctamente.
                </p>
                <p>Para cualquier duda sobre esta política, puedes escribir a <Correo />.</p>
            </>
        ),
    },
];

const TERMINOS = [
    {
        id: 'servicio',
        titulo: 'Descripción del servicio',
        contenido: (
            <p>
                Deporteca es un directorio digital de centros, clubes e instalaciones deportivas. En la fase actual de
                lanzamiento piloto, el acceso al directorio y la solicitud de gestión de perfiles básicos son
                <strong> gratuitos</strong>.
            </p>
        ),
    },
    {
        id: 'perfiles',
        titulo: 'Perfiles de centros deportivos y reclamación de fichas',
        contenido: (
            <ul className={lista}>
                <li>Deporteca puede mostrar inicialmente fichas públicas básicas con información de carácter general de instalaciones deportivas (nombre, ubicación y tipo de actividad).</li>
                <li>Los representantes legítimos de un centro o club pueden solicitar la reclamación y gestión de su perfil para actualizar o ampliar su información, escribiendo a <Correo />.</li>
                <li>Al solicitar y gestionar un perfil, declaras que eres el propietario o cuentas con autorización suficiente para representar a dicha entidad, y que los datos aportados son veraces.</li>
            </ul>
        ),
    },
    {
        id: 'normas',
        titulo: 'Normas de uso',
        contenido: (
            <p>
                Queda prohibido utilizar la plataforma para fines ilícitos, suplantar la identidad de terceros, publicar
                contenido falso, difamatorio o que infrinja derechos de propiedad intelectual o de imagen, así como realizar
                acciones que puedan dañar o sobrecargar la infraestructura técnica de la web.
            </p>
        ),
    },
    {
        id: 'retirada',
        titulo: 'Suspensión o retirada de perfiles',
        contenido: (
            <p>
                El titular se reserva el derecho de suspender, modificar o retirar cualquier perfil o contenido que incumpla
                estas condiciones, genere quejas fundadas o contenga información falsa o desactualizada.
            </p>
        ),
    },
    {
        id: 'cambios',
        titulo: 'Modificaciones futuras y servicios de pago',
        contenido: (
            <p>
                Deporteca se reserva el derecho de actualizar estos términos en cualquier momento. En caso de introducir en
                el futuro funcionalidades avanzadas o planes de suscripción de pago para centros deportivos, se informará
                previamente a los usuarios y se publicarán las condiciones específicas de contratación antes de realizar
                cualquier cobro.
            </p>
        ),
    },
    {
        id: 'ley',
        titulo: 'Ley aplicable y jurisdicción',
        contenido: (
            <p>
                Estas condiciones se rigen por la legislación española. Para cualquier controversia que pudiera derivarse del
                uso de la plataforma, las partes se someten a los juzgados y tribunales que correspondan conforme a la
                normativa vigente.
            </p>
        ),
    },
];

export function AvisoLegal() {
    return <PaginaTemas key="aviso" titulo="Aviso legal" intro={`Quién está detrás de Deporteca. ${ACTUALIZADO}`} secciones={AVISO} />;
}

export function Privacidad() {
    return (
        <PaginaTemas
            key="privacidad"
            titulo="Política de privacidad"
            intro={`Qué datos personales trata esta web, según el Reglamento (UE) 2016/679 (RGPD) y la Ley Orgánica 3/2018 (LOPDGDD). ${ACTUALIZADO}`}
            secciones={PRIVACIDAD}
        />
    );
}

export function Cookies() {
    return <PaginaTemas key="cookies" titulo="Política de cookies" intro={`Qué guarda Deporteca en tu navegador y para qué. ${ACTUALIZADO}`} secciones={COOKIES} />;
}

export function Terminos() {
    return (
        <PaginaTemas
            key="terminos"
            titulo="Términos y condiciones de uso"
            intro={`Al acceder a esta web y usarla, aceptas estas condiciones. ${ACTUALIZADO}`}
            secciones={TERMINOS}
        />
    );
}
