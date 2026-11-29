# Backend (Django).
# - Producción: gunicorn, sin código montado, usuario sin privilegios (CMD de abajo).
# - Desarrollo: compose.yaml monta el código y cambia el comando por runserver.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_STATIC_ROOT=/srv/static \
    DJANGO_MEDIA_ROOT=/srv/media

WORKDIR /app

COPY requirements.txt .
# pip al día: la imagen base trae una versión con dependencias internas vulnerables.
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .

# Archivos estáticos del admin y de DRF dentro de la imagen (los sirve WhiteNoise).
# La clave solo sirve para este paso: la real llega por variables de entorno.
RUN DJANGO_SECRET_KEY=solo-para-collectstatic DJANGO_DEBUG=false \
        python manage.py collectstatic --noinput \
    && useradd --uid 10001 --create-home --shell /usr/sbin/nologin deporteca \
    && mkdir -p /srv/media \
    && chown deporteca /srv/media

USER deporteca
EXPOSE 8000
CMD ["gunicorn", "wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-"]
