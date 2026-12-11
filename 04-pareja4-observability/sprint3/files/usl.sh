#!/usr/bin/env bash
# =====================================================================
# usl.sh — Lanza todos los escalones del estudio USL seguidos.
# Uso (desde load-tests/):
#   bash usl.sh <lectura|escritura> <num_replicas> [BASE_URL]
# Ejemplo:
#   bash usl.sh lectura 3
# Variables opcionales: DURACION (s por escalón, 60), PAUSA (s entre escalones, 15)
# =====================================================================
set -euo pipefail

MODO="${1:?Indica el modo: lectura o escritura}"
REPLICAS="${2:?Indica el número de réplicas de la API: 1, 2 o 3}"
BASE_URL="${3:-http://192.168.120.160}"
DURACION="${DURACION:-60}"
PAUSA="${PAUSA:-15}"
ESCALONES="1 2 4 8 16 32 48 64 96 128"

cd "$(dirname "$0")"
mkdir -p results/usl

echo "Estudio USL: modo=$MODO, réplicas=$REPLICAS, destino=$BASE_URL, ${DURACION}s por escalón"
for N in $ESCALONES; do
  k6 run --quiet \
    -e BASE_URL="$BASE_URL" -e MODO="$MODO" -e N="$N" \
    -e REPLICAS="$REPLICAS" -e DURACION="$DURACION" \
    usl.js || echo "  (el escalón N=$N terminó con error)"
  sleep "$PAUSA"
done

if [ "$MODO" = "escritura" ]; then
  echo "Borrando los archivos de prueba de escritura..."
  k6 run --quiet -e BASE_URL="$BASE_URL" limpiar-usl.js
fi

echo "Terminado. Resultados en results/usl/"