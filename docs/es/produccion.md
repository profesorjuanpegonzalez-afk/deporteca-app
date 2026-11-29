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
- Límite de peticiones por IP: formularios públicos (alta de entidad, sugerencias) **10 por hora**, sugerencias de dirección 30 por minuto, el resto 300 por minuto. Se cambian con `DJANGO_THROTTLE_FORMULARIOS`, `DJANGO_THROTTLE_DIRECCIONES` y `DJANGO_THROTTLE_ANON`.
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

## Sin Firebase ni Google

Si no se configuran las claves `REACT_APP_FIREBASE_*` y `REACT_APP_GOOGLE_MAPS_API_KEY`, la web funciona solo con Django: no inicia sesión anónima en Firebase y el campo de dirección es un texto normal (el backend busca la dirección con Nominatim). Es lo que usa la demo.

## Comprobar que funciona

- `https://<dominio>/api/salud/` devuelve `{"estado": "ok"}`.
- `https://<dominio>/admin/` devuelve 404.
- Arriba de la web aparece el aviso «Versión de demostración» (se quita con `DEMO_AVISO=false`).
