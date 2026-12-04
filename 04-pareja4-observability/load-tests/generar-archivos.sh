#!/usr/bin/env bash
# Genera los archivos de prueba para k6 en la carpeta data/.
# Uso, desde la carpeta del proyecto:
#   bash 04-pareja4-observability/load-tests/generar-archivos.sh
set -e
cd "$(dirname "$0")"
mkdir -p data
head -c 1024     /dev/urandom > data/1kb.bin    # 1 KB
head -c 1048576  /dev/urandom > data/1mb.bin    # 1 MB
head -c 10485760 /dev/urandom > data/10mb.bin   # 10 MB
echo "Archivos de prueba creados:"
ls -lh data