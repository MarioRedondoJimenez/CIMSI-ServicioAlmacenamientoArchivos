#!/usr/bin/env python3
# =====================================================================
# warp_a_json.py — Convierte los resultados de warp (Pareja 3) al
# formato de usl.js para poder ajustarlos con usl_ajuste.py
# (Pareja 4, Sprint 3)
#
# Lee el resultados.txt que genera warp-job.yaml, con bloques como:
#   === PUT 1KiB concurrencia 4 ===
#   Report: PUT. Concurrency: 4. Ran: 17s
#    * Average: 0.21 MiB/s, 213.28 obj/s
# y crea un JSON por bloque: modo "minio-put-1KiB", "minio-get-1MiB"...
# con x = objetos por segundo y n = concurrencia.
#
# Uso:
#   python3 warp_a_json.py resultados.txt                 # crea results/usl-minio/
#   python3 usl_ajuste.py --dir results/usl-minio --salida results/usl-minio/minio-usl.xlsx
# =====================================================================

import argparse
import json
import re
from pathlib import Path

CABECERA = re.compile(r"^=== (PUT|GET) (\S+) concurrencia (\d+) ===")
DURACION = re.compile(r"Ran:\s*(\d+)s")
MEDIA = re.compile(r"\*\s*Average:\s*([\d.]+)\s*MiB/s,\s*([\d.]+)\s*obj/s")


def main():
    parser = argparse.ArgumentParser(description="Resultados de warp → JSON para usl_ajuste.py")
    parser.add_argument("archivo", type=Path, help="resultados.txt de warp")
    parser.add_argument("--salida", type=Path,
                        default=Path(__file__).resolve().parent / "results" / "usl-minio")
    args = parser.parse_args()
    args.salida.mkdir(parents=True, exist_ok=True)

    bloque, duracion, creados = None, None, 0
    for linea in args.archivo.read_text(encoding="utf-8", errors="replace").splitlines():
        if m := CABECERA.match(linea.strip()):
            bloque = (m.group(1).lower(), m.group(2), int(m.group(3)))
            duracion = None
            continue
        if bloque and (m := DURACION.search(linea)):
            duracion = int(m.group(1))
        if bloque and (m := MEDIA.search(linea)):
            operacion, tamano, n = bloque
            x = float(m.group(2))
            dur = duracion or 1
            resultado = {
                "modo": f"minio-{operacion}-{tamano}",
                "replicas": "1",
                "n": n,
                "duracion_s": dur,
                "ops": round(x * dur),
                "errores": 0,
                "x": x,
                "mib_s": float(m.group(1)),
                "fuente": "warp (Pareja 3)",
            }
            nombre = args.salida / f"minio-{operacion}-{tamano}-n{n:03d}.json"
            nombre.write_text(json.dumps(resultado, indent=2), encoding="utf-8")
            creados += 1
            bloque = None

    print(f"{creados} resultados convertidos en {args.salida}")


if __name__ == "__main__":
    main()
