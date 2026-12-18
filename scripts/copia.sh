#!/usr/bin/env bash
# Copia de seguridad de la base de datos y de las imágenes subidas (#52).
#
#   scripts/copia.sh [opciones de docker compose]
#
#   Desarrollo:  scripts/copia.sh
#   Producción:  scripts/copia.sh -p deporteca-demo -f compose.demo.yaml --env-file .env.demo
#
# Variables opcionales:
#   COPIAS_DIR   carpeta de destino (por defecto, copias/ en la raíz del repositorio)
#   COPIAS_DIAS  días que se guardan las copias (por defecto, 14; 0 = no borrar nunca)
#
# Las copias llevan datos personales y las claves del 2FA: guárdalas cifradas fuera del servidor.
# Programarla y restaurar: docs/es/produccion.md («Copias de seguridad»).
set -euo pipefail
umask 077

cd "$(dirname "${BASH_SOURCE[0]}")/.."
compose=(docker compose "$@")
destino="${COPIAS_DIR:-copias}"
dias="${COPIAS_DIAS:-14}"

if ! [[ "$dias" =~ ^[0-9]+$ ]]; then
    echo "COPIAS_DIAS tiene que ser un número de días, no «$dias»." >&2
    exit 1
fi

mkdir -p "$destino"
base="$destino/deporteca-$(date +%Y-%m-%d_%H%M%S)"
# Se escribe con otro nombre y se renombra al final: un .dump siempre es una copia completa.
trap 'rm -f "$base.dump.parcial" "$base.media.tar.gz.parcial"' EXIT

# shellcheck disable=SC2016  # las variables son las del contenedor
"${compose[@]}" exec -T db sh -c 'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' \
    </dev/null >"$base.dump.parcial"
# Comprueba que el archivo se puede leer antes de darlo por bueno.
"${compose[@]}" exec -T db pg_restore --list <"$base.dump.parcial" >/dev/null

# shellcheck disable=SC2016
"${compose[@]}" exec -T api sh -c 'exec tar -C "$DJANGO_MEDIA_ROOT" -czf - .' \
    </dev/null >"$base.media.tar.gz.parcial"
gzip -t <"$base.media.tar.gz.parcial"

mv "$base.media.tar.gz.parcial" "$base.media.tar.gz"
mv "$base.dump.parcial" "$base.dump"

# Solo llega aquí si la copia nueva está bien, así que nunca borra las viejas sin tener otra.
if [ "$dias" -gt 0 ]; then
    find "$destino" -maxdepth 1 -type f \
        \( -name 'deporteca-*.dump' -o -name 'deporteca-*.media.tar.gz' \) \
        -mtime +"$dias" -delete
fi

echo "Copia hecha:"
ls -lh "$base.dump" "$base.media.tar.gz"
