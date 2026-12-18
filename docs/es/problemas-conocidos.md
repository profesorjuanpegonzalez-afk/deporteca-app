# Problemas conocidos

Lista de problemas detectados en la revisión del código (octubre 2026), ordenados por prioridad. Cuando se resuelva uno, bórralo de aquí en el mismo cambio. Las tareas que necesitan cuentas, contenido o una decisión están en [Traspaso](traspaso.md).

## 🔴 Antes de desplegar

### Las claves de Google necesitan restricciones

Las variables `REACT_APP_*` acaban en el JavaScript público. La clave de Google Places (opcional) tiene que estar restringida por dominio y por API en Google Cloud Console, o borrarse si no se va a usar (#4).

### Proyecto de Firebase antiguo

La app ya no usa Firebase, pero el proyecto de Firebase sigue existiendo con datos antiguos en Firestore y Storage. Hay que cerrarlo o revisar sus reglas de seguridad para que no se pueda escribir en él (#5).

## 🟡 Errores y detalles

- **Teselas de OpenStreetMap en producción.** El mapa usa por defecto los servidores de OpenStreetMap, cuya [política de uso](https://operations.osmfoundation.org/policies/tiles/) no permite un uso intensivo. Para el piloto basta; con más tráfico hay que configurar otro proveedor con `REACT_APP_MAP_TILE_URL`.
- **Falta elegir el proveedor de direcciones para producción.** Por defecto se usa el Nominatim público, que no permite un uso intensivo. Ya se puede cambiar con `DEPORTECA_GEOCODER_URL` (#47); las opciones están en [Producción](produccion.md#busqueda-de-direcciones-geocodificacion).
- **`address_query` en `/api/lugares/` repite la búsqueda de la dirección.** Consulta al proveedor varias veces por petición, incluida una por cada lugar devuelto. La web no usa ese parámetro (busca primero las coordenadas), pero conviene arreglarlo antes de contratar un proveedor de pago.
- **`compose.demo.yaml` no pasa todas las variables a la API.** Faltan las de correo, `DEPORTECA_GEOCODER_*` y `DEPORTECA_MOSTRAR_NO_VERIFICADOS`: hay que añadirlas en `environment` del servicio `api` para usarlas en producción.
- **Las imágenes subidas en desarrollo se pierden al recrear la API.** `compose.yaml` no tiene un volumen para ellas (`compose.demo.yaml` sí).
- **«Usar mi ubicación» necesita HTTPS.** El navegador solo da la ubicación en páginas seguras (o en `localhost`). En el entorno de desarrollo por http el botón explica que hay que escribir una dirección.
