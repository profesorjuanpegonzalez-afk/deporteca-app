# Problemas conocidos

Lista de problemas detectados en la revisión del código (octubre 2026), ordenados por prioridad. Cuando se resuelva uno, bórralo de aquí en el mismo cambio. Las tareas que necesitan cuentas, contenido o una decisión están en [Traspaso](traspaso.md).

## 🔴 Antes de desplegar

### Las claves de Google necesitan restricciones

Las variables `VITE_*` acaban en el JavaScript público. La clave de Google Places (opcional) tiene que estar restringida por dominio y por API en Google Cloud Console, o borrarse si no se va a usar (#4).

### Proyecto de Firebase antiguo

La app ya no usa Firebase, pero el proyecto de Firebase sigue existiendo con datos antiguos en Firestore y Storage. Hay que cerrarlo o revisar sus reglas de seguridad para que no se pueda escribir en él (#5).

## 🟡 Errores y detalles

- **Teselas de OpenStreetMap en producción.** El mapa usa por defecto los servidores de OpenStreetMap, cuya [política de uso](https://operations.osmfoundation.org/policies/tiles/) no permite un uso intensivo. Para el piloto basta; con más tráfico hay que configurar otro proveedor con `VITE_MAP_TILE_URL`.
- **Falta elegir el proveedor de direcciones para producción.** Por defecto se usa el Nominatim público, que no permite un uso intensivo. Ya se puede cambiar con `DEPORTECA_GEOCODER_URL` (#47); las opciones están en [Producción](produccion.md#busqueda-de-direcciones-geocodificacion).
- **«Usar mi ubicación» necesita HTTPS.** El navegador solo da la ubicación en páginas seguras (o en `localhost`). En el entorno de desarrollo por http el botón explica que hay que escribir una dirección.
- **La búsqueda no se guarda en la dirección de la página.** Al recargar, se vuelve al inicio y se pierden los filtros, y una búsqueda concreta no se puede compartir con un enlace. El ranking y las fichas de los lugares sí tienen su propia dirección.
- **El control de nombres repetidos distingue las tildes.** La búsqueda no las tiene en cuenta (#155), pero al guardar un lugar «Club Fútbol» y «Club Futbol» no se marcan como duplicados. El CIF repetido sí se detecta. Está en `Lugar` (`lugares/models.py`).
- **Los logos quitados o sustituidos siguen en el disco.** La ficha deja de mostrarlos, pero el archivo se queda en `images/logos/`, dentro de la carpeta de imágenes subidas (`DJANGO_MEDIA_ROOT`). Solo ocupa espacio.
