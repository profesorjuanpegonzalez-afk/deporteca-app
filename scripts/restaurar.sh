#!/usr/bin/env bash
# Restaura una copia hecha con scripts/copia.sh (#52).
#
#   scripts/restaurar.sh --probar <archivo.dump> [opciones de docker compose]
#       Ensayo: restaura en una base de datos aparte, cuenta los datos y la borra.
#       No toca los datos actuales ni para la web.
#
#   scripts/restaurar.sh <archivo.dump> [opciones de docker compose]
#       Restauración real: pide confirmación y para la API mientras cambia la base de datos.
#       La base de datos anterior no se borra: queda guardada con otro nombre.
#
# Las imágenes salen del .media.tar.gz que está junto al .dump, si existe.
# Detalles: docs/es/produccion.md («Copias de seguridad»).
set -euo pipefail

uso() {
    echo "Uso: scripts/restaurar.sh [--probar] <archivo.dump> [opciones de docker compose]" >&2
    exit 1
}

probar=false
if [ "${1:-}" = "--probar" ]; then
    probar=true
    shift
fi
[ $# -ge 1 ] || uso
[[ "$1" == *.dump ]] || uso
if [ ! -f "$1" ]; then
    echo "No existe el archivo $1" >&2
    exit 1
fi
archivo="$(realpath "$1")"
shift
media="${archivo%.dump}.media.tar.gz"

cd "$(dirname "${BASH_SOURCE[0]}")/.."
compose=(docker compose "$@")

# SQL por la entrada estándar, como administrador. $1: base de datos; el resto, opciones de psql.
sql() {
    local bd="$1"
    shift
    # shellcheck disable=SC2016  # las variables son las del contenedor
    "${compose[@]}" exec -T db sh -c \
        'bd="$1"; shift; exec psql -U "$POSTGRES_USER" -d "$bd" -v ON_ERROR_STOP=1 -qAt "$@"' \
        sh "$bd" "$@"
}

# shellcheck disable=SC2016
actual="$("${compose[@]}" exec -T db sh -c 'echo "$POSTGRES_DB"' </dev/null)"
fecha="$(date +%Y%m%d_%H%M%S)"
nueva="${actual}_restaurada_$fecha"
anterior="${actual}_anterior_$fecha"

if ! $probar; then
    echo "Se va a sustituir la base de datos «$actual» por la copia:"
    echo "  $archivo"
    echo "Los datos actuales quedarán en «$anterior»."
    read -r -p "Escribe el nombre de la base de datos ($actual) para continuar: " respuesta
    if [ "$respuesta" != "$actual" ]; then
        echo "Cancelado: no se ha cambiado nada."
        exit 1
    fi
fi

api_parada=false
limpiar() {
    local estado=$?
    trap - EXIT
    # Si algo falló a medias (o era un ensayo), sobra la base de datos nueva.
    echo 'DROP DATABASE IF EXISTS :"nueva";' | sql postgres -v nueva="$nueva" || true
    if $api_parada; then
        "${compose[@]}" start api </dev/null || true
    fi
    if [ "$estado" -ne 0 ]; then
        echo "La restauración ha fallado. Mira el error de arriba." >&2
    fi
    exit "$estado"
}
trap limpiar EXIT

echo "Restaurando la copia en «$nueva»..."
echo 'CREATE DATABASE :"nueva" TEMPLATE template0;' | sql postgres -v nueva="$nueva"
# shellcheck disable=SC2016
"${compose[@]}" exec -T db sh -c \
    'exec pg_restore -U "$POSTGRES_USER" -d "$1" --no-owner --no-acl --exit-on-error' sh "$nueva" <"$archivo"

echo "Contenido de la copia:"
sql "$nueva" <<'SQL'
SELECT '  lugares: ' || count(*) FROM lugares_lugar;
SELECT '  cuentas: ' || count(*) FROM auth_user;
SELECT '  solicitudes: ' || count(*) FROM lugares_contacto;
SELECT '  migraciones: ' || count(*) FROM django_migrations;
SQL
if [ -f "$media" ]; then
    # Se lee entero antes de tocar nada: si está dañado, falla aquí.
    echo "  imágenes: $(tar -tzf "$media" | grep -vc '/$' || true)"
    gzip -t "$media"
else
    echo "  imágenes: no hay $(basename "$media")"
fi

if $probar; then
    echo "Ensayo correcto: la copia se puede restaurar. No se ha cambiado nada."
    exit 0
fi

echo "Cambiando la base de datos..."
api_parada=true
"${compose[@]}" stop api </dev/null
# Las dos en una transacción: o se cambian los dos nombres, o ninguno.
sql postgres -v actual="$actual" -v nueva="$nueva" -v anterior="$anterior" <<'SQL'
SELECT count(pg_terminate_backend(pid)) AS cerradas FROM pg_stat_activity WHERE datname = :'actual' \gset
BEGIN;
ALTER DATABASE :"actual" RENAME TO :"anterior";
ALTER DATABASE :"nueva" RENAME TO :"actual";
COMMIT;
SQL

# Al arrancar, la API aplica las migraciones que le falten a la copia.
"${compose[@]}" start api </dev/null
api_parada=false
# La web guarda la dirección interna de la API, que puede cambiar al arrancarla de nuevo.
"${compose[@]}" restart --no-deps web </dev/null

if [ -f "$media" ]; then
    echo "Restaurando las imágenes..."
    # shellcheck disable=SC2016
    "${compose[@]}" exec -T api sh -c 'exec tar -C "$DJANGO_MEDIA_ROOT" -xzf - --no-overwrite-dir' <"$media"
fi

echo "Listo. Comprueba la web y el admin."
echo "La base de datos anterior sigue en «$anterior». Cuando no haga falta, bórrala (ver la documentación)."
