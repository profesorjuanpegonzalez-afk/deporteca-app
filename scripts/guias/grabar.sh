#!/usr/bin/env bash
# Vuelve a hacer los vídeos y las imágenes de la página «Ayuda» (deporteca_frontend/public/ayuda/).
# Úsalo cuando cambie una pantalla que sale en ellos.
#
#   Solo la primera vez:
#     python3 -m venv .venv-guias
#     .venv-guias/bin/pip install -r scripts/guias/requirements.txt
#     .venv-guias/bin/playwright install chromium-headless-shell
#   Cada vez:
#     PYTHON=.venv-guias/bin/python scripts/guias/grabar.sh
#
# Arranca una copia desechable de la web en el puerto 8090 y la borra al terminar.
# No toca el entorno de desarrollo ni la demo.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

compose=(docker compose -p deporteca-guias -f scripts/guias/compose.yaml)
trap '"${compose[@]}" down --volumes --timeout 2' EXIT
"${compose[@]}" up -d --build --wait
"${PYTHON:-python3}" scripts/guias/registrar_lugar.py
