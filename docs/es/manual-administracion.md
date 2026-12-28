# Manual de administración

Para quien lleva Deporteca en el día a día: aprobar lugares, marcar cuotas, publicar artículos y ayudar a los gestores. No hace falta saber de informática.

Cada apartado es una tarea. Ve directamente al que necesites:

- [Entrar por primera vez](#entrar-por-primera-vez)
- [Las tareas de hoy](#las-tareas-de-hoy)
- [Aprobar un lugar](#aprobar-un-lugar)
- [Rechazar un lugar o quitarlo de la web](#rechazar-un-lugar-o-quitarlo-de-la-web)
- [Marcar y renovar cuotas](#marcar-y-renovar-cuotas)
- [Dos lugares con el mismo nombre o CIF](#dos-lugares-con-el-mismo-nombre-o-cif)
- [Cambiar los datos de un lugar](#cambiar-los-datos-de-un-lugar)
- [Crear un lugar a mano](#crear-un-lugar-a-mano)
- [Cargar muchos lugares a la vez](#cargar-muchos-lugares-a-la-vez)
- [Cambiar el gestor de un lugar](#cambiar-el-gestor-de-un-lugar)
- [Artículos: escribir y publicar](#articulos)
- [Leer y contestar mensajes](#leer-y-contestar-mensajes)
- [Cuando llama un gestor](#cuando-llama-un-gestor)
- [Lo que es mejor no tocar](#lo-que-es-mejor-no-tocar)

**Tres palabras que salen mucho:**

- **Lugar:** un club, un gimnasio, una piscina u otro sitio donde se hace deporte.
- **Gestor:** la persona que cuida la ficha de un lugar. Entra en la web, en «Mi espacio». No entra en la administración.
- **CIF / NIF:** el número con el que Hacienda identifica a una entidad o a un autónomo.

Los lugares de las imágenes son inventados.

## Entrar por primera vez

Necesitas la dirección de la administración (termina en `/admin/`), tu usuario y tu contraseña. Te los da quien lleva el servidor. Cada persona tiene su propia cuenta: no la compartas.

Además de la contraseña, se pide un código que sale en tu móvil. Así, aunque alguien averigüe tu contraseña, no podrá entrar.

1. Instala en el móvil una app de autenticación, por ejemplo Google Authenticator, Aegis, 2FAS o Bitwarden.
2. Abre la dirección de la administración y escribe tu usuario y tu contraseña.
3. Sale un cuadro con puntos (un código QR). Escanéalo con la app del móvil.
4. La app te enseña un número de 6 cifras. Escríbelo en la página y pulsa **Activar y entrar**.
5. Salen 10 códigos de respaldo. **Guárdalos en ese momento**, en papel o en un gestor de contraseñas: no se vuelven a mostrar. Cada uno sirve para entrar una vez si no tienes el móvil.
6. Pulsa **Ya los he guardado: continuar**.

Las próximas veces solo tendrás que escribir el usuario, la contraseña y el número que salga en la app.

**Si no puedes entrar:**

- **El número no vale.** Cambia cada 30 segundos: escribe el que se ve ahora. Si tardas más de 10 minutos, vuelve a empezar.
- **Te has equivocado varias veces.** Tras 5 intentos fallidos hay que esperar 5 minutos. En ese tiempo no vale ni la contraseña correcta.
- **No tienes el móvil.** Escribe uno de tus códigos de respaldo en lugar del número.
- **No tienes ni el móvil ni los códigos, o has olvidado la contraseña.** Pide ayuda a quien lleva el servidor. Los pasos están en [Doble factor](produccion.md#doble-factor-2fa).

## Las tareas de hoy

Al entrar ves **Qué hay que hacer hoy**. Cada tarjeta dice cuántas cosas hay pendientes y, al pulsar su título, abre la lista.

![Página de inicio con cinco tarjetas: lugares por aprobar, lugares aprobados que no salen en la web, cuotas vencidas o a punto de terminar, documentación por revisar y mensajes](images/manual/inicio.png)

| Tarjeta | Qué hacer |
|---|---|
| **Lugares por aprobar** | [Aprobar un lugar](#aprobar-un-lugar) |
| **Lugares aprobados que no salen en la web** | Abre cada lugar: arriba pone qué le falta |
| **Cuotas vencidas o a punto de terminar** | [Marcar y renovar cuotas](#marcar-y-renovar-cuotas) |
| **Documentación por revisar** | [Dos lugares con el mismo nombre o CIF](#dos-lugares-con-el-mismo-nombre-o-cif) |
| **Solicitudes sin lugar creado** | Casi nunca sale. Abre la lista, marca la solicitud, elige la acción «Crear un lugar pendiente con cada solicitud seleccionada» y pulsa **Ir**. Después, aprueba el lugar |
| **Mensajes en los últimos 7 días** | [Leer y contestar mensajes](#leer-y-contestar-mensajes) |

Solo salen las tarjetas con algo pendiente. Debajo está el menú completo. Para volver al inicio desde cualquier página, pulsa **Administración de Deporteca**, arriba del todo.

## Aprobar un lugar

Cuando alguien registra su lugar, queda por aprobar y nadie lo ve todavía en la web.

1. En el inicio, pulsa la tarjeta **Lugares por aprobar** y después el nombre del lugar.
2. Revisa los datos de la ficha: el nombre, el CIF / NIF, la dirección y la descripción. Si corriges algo, pulsa **Guardar y continuar editando**, al final de la página, antes de seguir.
3. Vuelve arriba. El recuadro dice cómo está el lugar y qué le falta.

    ![Recuadro de un lugar por aprobar, con los botones «Aprobar y marcar la cuota como pagada» y «Aprobar»](images/manual/lugar-por-aprobar.png)

4. Elige un botón:
    - **Aprobar y marcar la cuota como pagada**, si ya ha llegado el pago. Es lo normal.
    - **Aprobar**, si todavía no ha pagado. El lugar no saldrá en la web hasta que marques la cuota.
5. Una página te explica qué va a pasar. Si marcas la cuota, pon en **Cuota pagada hasta** el último día que cubre el pago. Vacío quiere decir que no termina nunca.

    ![Página que explica qué pasará al aprobar el lugar, con la casilla «Cuota pagada hasta» y los botones para aprobar o volver](images/manual/aprobar-confirmar.png)

6. Pulsa el botón para confirmarlo, o **Volver sin cambiar nada**.

Si todo está completo, el lugar sale en la web al momento. La primera vez que sale, su gestor recibe un correo.

![Ficha de un lugar recién aprobado, con los avisos «ya sale en la web» y «Hemos avisado a su gestor»](images/manual/lugar-aprobado.png)

**Si sigue sin salir en la web,** el recuadro dice por qué: falta la cuota, falta el CIF / NIF o hay que revisar la documentación.

## Rechazar un lugar o quitarlo de la web

1. Abre el lugar, en **Día a día → Lugares deportivos**.
2. Baja hasta **Aprobación y cuota** y, en **Aprobación**, elige:
    - **Rechazado**, si el lugar no debe estar en Deporteca.
    - **Inactivo**, si ha salido en la web y quieres quitarlo, por ejemplo porque ha cerrado.
3. Pulsa **Guardar**.

No se borra nada. El gestor no recibe ningún correo, pero lo ve en «Mi espacio»: si quieres explicarle el motivo, escríbele tú. Para que el lugar vuelva a salir, ábrelo y usa los botones de [aprobar](#aprobar-un-lugar).

## Marcar y renovar cuotas

Un lugar sale en la web mientras su cuota está al día. Deporteca no sabe cuándo llega un pago: lo marcas tú.

1. Abre el lugar, desde la tarjeta **Cuotas vencidas o a punto de terminar** o en **Día a día → Lugares deportivos**.
2. Baja hasta **Aprobación y cuota**.

    ![Apartado «Aprobación y cuota», con la casilla «Cuota pagada» marcada y la fecha 31/12/2027](images/manual/cuota.png)

3. Marca **Cuota pagada**, si no lo está.
4. En **Cuota pagada hasta**, escribe el último día que cubre el pago, por ejemplo 31/12/2027.
5. Pulsa **Guardar**.

Cuando pasa esa fecha, el lugar deja de salir en la web él solo. Nadie recibe un aviso por correo: mira la tarjeta del inicio, que empieza a avisar 30 días antes.

Este manual cuenta cómo funciona Deporteca ahora: un lugar sin la cuota al día no sale en la web. Es una [decisión que se puede cambiar](traspaso.md#decisiones-tomadas-por-defecto).

## Dos lugares con el mismo nombre o CIF

Si un lugar tiene el mismo nombre o CIF que otro, queda oculto hasta que lo compruebes. Así nadie puede hacerse pasar por otra entidad.

![Recuadro de un lugar oculto porque otro tiene el mismo nombre o CIF, con un enlace al otro lugar](images/manual/documentacion-recuadro.png)

1. Abre el lugar desde la tarjeta **Documentación por revisar**.
2. En el recuadro de arriba, pulsa el nombre del otro lugar y compara los dos.
3. Decide qué ocurre:
    - **Es el mismo lugar, repetido.** Deja uno y pon el otro como [rechazado](#rechazar-un-lugar-o-quitarlo-de-la-web). Al que dejas, márcale **Documentación revisada**, como en el paso 5: el repetido cuenta aunque esté rechazado.
    - **Son dos lugares distintos.** Sigue con el paso 4.
    - **Algo no encaja.** No lo apruebes hasta aclararlo.
4. Escribe al gestor y pídele un documento que demuestre que representa a esa entidad.
5. Cuando lo hayas visto, baja hasta **Documentación**, marca **Documentación revisada** y pulsa **Guardar**.

    ![Apartado «Documentación», con el motivo y la casilla «Documentación revisada»](images/manual/documentacion-casilla.png)

Si los dos lugares son correctos, marca la casilla **en los dos**. Si no, el otro también se ocultará la próxima vez que alguien lo guarde.

Si más adelante cambia el nombre o el CIF, la casilla se desmarca sola y hay que volver a comprobarlo.

## Cambiar los datos de un lugar

El gestor puede cambiar la descripción, el contacto, las redes, el logo y las ofertas. **El nombre, el CIF / NIF, el tipo de lugar y la dirección solo los puedes cambiar tú.**

1. En el inicio, pulsa **Lugares deportivos**.
2. Escribe parte del nombre en el buscador, pulsa **Buscar** y abre el lugar.
3. Cambia lo que haga falta. Las casillas con asterisco rojo son obligatorias.
4. Pulsa **Guardar**, al final de la página. Los cambios se ven en la web al momento.

**El tipo de lugar** solo se puede cambiar así, desde **Lugares deportivos**. En las listas por tipo («Lugares: gimnasios», «Lugares: piscinas»…) se ve, pero no se cambia.

**Si cambias la dirección,** borra también los números de **Latitud** y **Longitud** antes de guardar. Deporteca los busca de nuevo con la dirección nueva. Después, abre **Ver su página en la web** y comprueba que el punto del mapa está bien.

**Las ofertas deportivas** (los deportes que se pueden practicar) están al final de la ficha. Para añadir una, elige el deporte en una fila vacía. Para que deje de verse sin borrarla, desmarca **Activa**.

## Crear un lugar a mano

Lo mejor es que cada entidad se registre sola, en la web, con **Registrar entidad**: así el lugar ya tiene su gestor. Si lo vas a crear tú:

1. En el inicio, pulsa **Añadir**, al lado de **Lugares deportivos**.
2. Rellena el nombre, el tipo de lugar, el CIF / NIF, la descripción, la dirección y la provincia.
3. Deja vacías la latitud y la longitud: se buscan solas.
4. Pulsa **Guardar y continuar editando**.
5. Arriba sale el recuadro con los botones para [aprobarlo](#aprobar-un-lugar).

## Cargar muchos lugares a la vez

Si tienes una lista de lugares, puedes cargarla desde una hoja de cálculo (.xlsx o .csv), con un lugar en cada fila y 300 como máximo.

1. En el inicio, pulsa **Lugares deportivos** y, arriba, **Cargar desde una hoja de cálculo**.
2. Pulsa **Descarga la plantilla** y rellénala. También vale una lista tuya, si tiene las mismas columnas.
    - Son obligatorios el nombre, el tipo de lugar, la dirección y la provincia.
    - Si un lugar tiene varios deportes, sepáralos con comas. Tienen que estar escritos como en la hoja «Valores».
    - Escribe el CIF / NIF si lo tienes: sin él, el lugar no sale en la web.
3. Elige el archivo y **cómo se cargan**: por aprobar, aprobados, o aprobados y con la cuota pagada. Elige aprobados solo si ya has comprobado los datos.
4. Pulsa **Revisar la lista**. Todavía no se carga nada: verás qué pasará con cada fila y qué errores hay.
5. Pulsa **Cargar**. Entran solo las filas sin errores.
6. Deporteca busca las direcciones en el mapa. Tarda algo más de un segundo por lugar: deja la página abierta hasta que diga **Búsqueda terminada**.

**Si alguna fila tiene errores,** corrígela en tu archivo y súbelo otra vez entero. Los lugares que ya existen, con el mismo nombre y en la misma provincia, no se repiten ni se cambian.

**Si alguna dirección no se encuentra,** al terminar sale una lista. Abre cada lugar y corrige la dirección, o escribe tú la latitud y la longitud. Mientras tanto, el lugar no sale en el mapa. Para repetir la búsqueda, pulsa **Buscar direcciones en el mapa**, en la lista de lugares.

**Comprueba en la web los puntos del mapa:** a veces una dirección lleva a otra calle parecida.

Los lugares cargados así no tienen gestor, y no se envía ningún correo a nadie.

## Cambiar el gestor de un lugar

Cada lugar tiene un solo gestor, pero una persona puede llevar varios lugares.

1. La persona nueva tiene que crearse antes una cuenta en la web, en **Entrar → Crear una cuenta**, y confirmar su correo.
2. Asegúrate de que de verdad representa a ese lugar. Si tienes dudas, pregunta al gestor anterior o pide un documento.
3. Abre el lugar y baja hasta **Gestor**.

    ![Apartado «Gestor», con la cuenta marta elegida](images/manual/gestor.png)

4. Pulsa en la casilla **Gestor** y escribe **el correo completo** de la persona nueva. Saldrá su nombre de usuario, que suele parecerse a lo que va antes de la arroba. Elígelo.
5. Pulsa **Guardar**.

La persona anterior deja de ver el lugar en «Mi espacio» y la nueva ya puede cambiarlo. Si el lugar ya había salido en la web, no se envía ningún correo: avisa tú a la persona nueva.

Para dejar el lugar sin gestor, pulsa la × que hay dentro de la casilla y guarda. Su cuenta no se borra.

<!-- El ancla va aparte porque GitHub conserva las tildes de los títulos y la web de la documentación, no. -->
<a id="articulos"></a>

## Artículos: escribir y publicar

Hay dos clases: los que se leen en Deporteca y los que son un enlace a otra web.

1. En el inicio, en **Contenido de la web**, pulsa **Añadir** al lado de **Artículos**.
2. Escribe el título y un resumen corto. El resumen es lo que se ve en la lista de artículos.
3. Elige una **Categoría** y, si quieres, varias **Etiquetas**. Con el **+** de al lado creas una nueva. Mira antes si ya existe una parecida.
4. Rellena **solo una** de estas dos cosas:
    - **Contenido**, si el artículo se lee en Deporteca. Es texto sencillo: deja una línea vacía entre párrafos.
    - **Enlace externo**, si el artículo está en otra web. Pon también el **Nombre de la fuente**, por ejemplo «Marca». Escribe el resumen con tus palabras: no copies el texto original.
5. Si quieres, añade una imagen. Usa solo imágenes que tengas permiso para publicar.

    ![Ficha de un artículo en borrador, con el título, el resumen, la fecha, el estado y el contenido](images/manual/articulo.png)

6. En **Autor** sale tu nombre, si está en tu cuenta. Cámbialo o bórralo si hace falta: se ve en la web.
7. En **Estado**, deja **Borrador** si no está terminado: nadie lo verá. Elige **Publicado** para que salga en la web.
8. Pulsa **Guardar**.

Para ver cómo queda un artículo publicado, ábrelo y pulsa **Ver en el sitio**. Para retirarlo, cambia el estado a **Borrador** y guarda.

Una vez publicado, no cambies **Final de la dirección web**: los enlaces que la gente haya compartido dejarían de funcionar.

## Leer y contestar mensajes

Los mensajes llegan desde la página de contacto de la web.

1. En el inicio, pulsa la tarjeta de los mensajes, o **Día a día → Mensajes y solicitudes**.
2. Pulsa la fecha del mensaje para leerlo.
3. Contesta **desde tu correo**, a la dirección que pone en **Correo**. Desde la administración no se puede contestar.

Deporteca no sabe qué mensajes están contestados. Si sois varias personas, poneos de acuerdo en quién contesta.

Si alguien pide un cambio en un lugar, comprueba antes que escribe desde el correo de su gestor. Cualquiera puede escribir un mensaje y decir que es otra persona.

En la misma lista están las **solicitudes de alta**, que se crean cuando alguien registra un lugar. No hay que contestarlas: se cierran solas al aprobar o rechazar el lugar.

## Cuando llama un gestor

### «No veo mi lugar en la web»

1. Busca el lugar en **Lugares deportivos** y ábrelo.
2. Mira el recuadro de arriba. Si no sale en la web, dice qué falta y qué hacer.
3. Si el recuadro dice que **sí** sale, pulsa **Ver su página en la web** y envíale esa dirección. Puede que tenga algún filtro puesto al buscar.
4. Si lo busca por deporte y no sale, mira sus ofertas deportivas, al final de la ficha: tiene que haber una de ese deporte, con **Activa** marcada.

### «No veo mi lugar en "Mi espacio"»

1. Abre el lugar y mira quién es su **Gestor**.
2. Si está vacío o es otra cuenta, sigue [Cambiar el gestor de un lugar](#cambiar-el-gestor-de-un-lugar).
3. Si es la suya, pregúntale con qué correo entra: quizá tenga dos cuentas.

### «No me llega el código»

1. Pídele que mire en el correo no deseado.
2. En **Cuentas y acceso → Correos de las cuentas**, busca su correo:
    - **No sale.** No hay ninguna cuenta con ese correo. Quizá lo escribió mal al registrarse, o usó otro. La web no lo dice, por seguridad. Que se registre otra vez con el correo correcto.
    - **Sale, sin verificar.** Que pulse **Entrar**, en la web, y escriba su correo y su contraseña: recibirá un código nuevo.
    - **Sale, verificado.** Ya puede entrar. Si no recuerda la contraseña, que pulse **¿Has olvidado la contraseña?**.
3. Si a varias personas no les llega nada, puede que el correo de Deporteca no funcione. Avisa a quien lleva el servidor.

### «El código no funciona»

Que pida otro y lo use enseguida, en el mismo navegador. El código para confirmar el correo dura 15 minutos. El de cambiar la contraseña, solo 3. Si ha pedido varios, vale el último.

### «He olvidado la contraseña»

Que pulse **¿Has olvidado la contraseña?**, en la página para entrar. Tú no puedes ver su contraseña, y nunca tienes que pedírsela.

### «Mi teléfono no sale en la ficha»

Mira si el lugar tiene el teléfono escrito, en el apartado **Contacto**. El gestor puede añadirlo desde «Mi espacio».

## Lo que es mejor no tocar

- **El botón «Eliminar».** Lo borrado no se puede recuperar desde aquí, y con un lugar se borran también sus ofertas, sus eventos y sus visitas. Para quitar un lugar de la web, ponlo como **Inactivo**.
- **Catálogos** (deportes, edades, provincias…). Los usan todos los lugares. Si borras un deporte, se borran las ofertas de ese deporte en todos ellos. Añadir uno nuevo no da problemas, pero comprueba antes que no exista ya.
- **Cuentas y acceso.** Úsalo solo para consultar. No marques correos como verificados: eso tiene que hacerlo su dueño, con el código. No borres filas de **Doble factor (2FA)**, salvo para ayudar a alguien del personal que ha perdido el móvil.
- **Registros.** Son las visitas y las búsquedas con las que se hace el ranking.

Si has cambiado algo por error, abre la ficha y pulsa **Histórico**: pone quién guardó cambios en la administración, cuándo y en qué casillas, pero no lo que había antes. Si has borrado algo importante, avisa cuanto antes a quien lleva el servidor: puede haber una [copia de seguridad](produccion.md#copias-de-seguridad).
