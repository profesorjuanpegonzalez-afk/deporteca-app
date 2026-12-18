# Producción y demo

`compose.demo.yaml` levanta Deporteca como en producción: sirve tanto para una **demo pública con datos ficticios** como de base para el despliegue real del piloto. No depende de ningún alojamiento concreto: basta un servidor con Docker.

## Qué cambia respecto al entorno de desarrollo

| | Desarrollo (`compose.yaml`) | Producción (`compose.demo.yaml`) |
|---|---|---|
| Django | `runserver`, `DEBUG=true` | gunicorn, `DEBUG=false`, usuario sin privilegios |
| Web | servidor de desarrollo de React | web compilada servida por nginx |
| Código | montado desde tu carpeta | dentro de la imagen |
| Dominio | API en otro puerto | web y API en el mismo dominio (`/api/`) |
| `/admin/` | abierto | solo desde `DEMO_HOST_ADMIN`; en el dominio público da 404 |

Además, con `DEBUG=false`:

- Cookies solo por HTTPS, redirección a HTTPS y cabeceras de seguridad (HSTS, `nosniff`, `X-Frame-Options`).
- Límite de peticiones por IP: formularios públicos (alta de entidad, sugerencias) **10 por hora**, sugerencias de dirección 30 por minuto, visitas y clics contados por lugar (#46) 60 por minuto, el resto 300 por minuto. Se cambian con `DJANGO_THROTTLE_FORMULARIOS`, `DJANGO_THROTTLE_DIRECCIONES`, `DJANGO_THROTTLE_INTERACCIONES` y `DJANGO_THROTTLE_ANON`.
- Los errores se registran en `docker logs`, nunca se muestran al visitante.
- Redes separadas: la base de datos no tiene salida a internet; solo la API sale (para Nominatim).

## Puesta en marcha

```bash
cp .env.demo.example .env.demo     # rellena dominio, DJANGO_SECRET_KEY y POSTGRES_PASSWORD
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo up -d --build
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo exec api python manage.py seed_demo_lugares
```

La web queda en `http://127.0.0.1:8080` (solo en la propia máquina). Delante hace falta algo que ponga HTTPS:

- **Túnel de Cloudflare** (recomendado): crea un túnel en Cloudflare Zero Trust, copia su token en `TUNNEL_TOKEN` y arranca con `--profile tunel`. En el túnel, el nombre público apunta a `http://web:8080`. No hace falta abrir puertos.
- **Proxy propio** (nginx, Caddy, Nginx Proxy Manager...): que reenvíe a la web y envíe `X-Forwarded-For` y `X-Forwarded-Proto`.

!!! warning "La web se compila con su configuración"
    Las variables `REACT_APP_*` quedan dentro del JavaScript al compilar. Si cambias `.env.demo`, vuelve a ejecutar `up -d --build`.

## Admin

`/admin/` solo responde en el host de `DEMO_HOST_ADMIN` (por ejemplo, un nombre interno con HTTPS). Para crear el usuario:

```bash
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo exec api python manage.py createsuperuser
```

**Una cuenta por persona**: crea una para cada miembro del personal y no compartáis usuario ni contraseña. Así se sabe quién hizo cada cambio (el «Histórico» del admin) y se puede quitar el acceso a una sola persona. Quien no necesite permiso para todo puede ser *staff* sin ser superusuario.

### Doble factor (2FA)

En `/admin/` es **obligatorio**, también en desarrollo (#68): contraseña y, después, un código de 6 cifras de una app de autenticación (Google Authenticator, Aegis, 2FAS, Bitwarden…).

**Activarlo** (la primera vez que entras):

1. Entra en `/admin/` con tu usuario y contraseña.
2. Escanea el QR con la app, o escribe en ella la clave que sale debajo.
3. Escribe el código de 6 cifras que muestra la app.
4. Guarda los **10 códigos de respaldo** en un gestor de contraseñas o en papel: solo se muestran una vez. Cada uno sirve para entrar una vez sin el móvil.

Hazlo nada más crear la cuenta: hasta entonces, quien sepa la contraseña podría activar su propio móvil.

**Recuperar el acceso**:

| Situación | Qué hacer |
|---|---|
| Sin el móvil, con códigos de respaldo | Escribe uno en lugar del código de la app |
| Quedan pocos códigos, o los ha visto alguien | Arriba en el admin, «Códigos de respaldo» → crear otros (los anteriores dejan de funcionar) |
| Móvil nuevo, o sin móvil ni códigos | Otro superusuario borra las filas de esa cuenta en el admin, en la sección «MFA». O, en el servidor, `python manage.py restablecer_2fa <usuario>` (dentro del contenedor `api`). Al volver a entrar se activa de nuevo |
| Contraseña olvidada | En el servidor, `python manage.py changepassword <usuario>` |

Si sospechas que alguien ha entrado con una cuenta, cambia también su contraseña: eso cierra sus sesiones abiertas.

### Límite de intentos

Tras **5 contraseñas fallidas** con el mismo usuario en 5 minutos (o 10 por minuto desde la misma IP), el login no acepta ninguna, ni la buena, hasta que pasa ese tiempo. Los códigos del 2FA tienen el mismo límite por cuenta. Para que funcione bien en producción:

- `DJANGO_CACHE_TABLE`: los contadores se guardan en la caché, y con varios procesos tiene que ser compartida.
- `DJANGO_NUM_PROXIES`: cuántos proxies hay delante de Django, para contar por la IP del visitante y no por la del proxy.

`compose.demo.yaml` ya pone los dos.

## Sin Google

Sin `REACT_APP_GOOGLE_MAPS_API_KEY`, el campo de dirección es un texto normal (el backend busca la dirección con Nominatim). Es lo que usa la demo.

## Comprobar que funciona

- `https://<dominio>/api/salud/` devuelve `{"estado": "ok"}`.
- `https://<dominio>/admin/` devuelve 404.
- Arriba de la web aparece el aviso «Versión de demostración» (se quita con `DEMO_AVISO=false`).
