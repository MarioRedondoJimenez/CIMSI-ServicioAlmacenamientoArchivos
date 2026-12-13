#!/usr/bin/env python3
# =====================================================================
# generar_datos_prueba.py — Datos INVENTADOS para probar usl_ajuste.py
# (Pareja 4, Sprint 3)
#
# Crea JSON con el mismo formato que usl.js a partir de parámetros USL
# conocidos, con un 3 % de ruido. Si el ajuste funciona, debe devolver
# valores de σ y κ cercanos a los de la tabla PARAMETROS.
#
# Uso:
#   python3 generar_datos_prueba.py                  # crea results/usl-prueba/
#   python3 usl_ajuste.py --dir results/usl-prueba
#
# No mezclar con results/usl/: ahí van solo los datos reales.
# =====================================================================

import json
import random
from pathlib import Path

CARPETA = Path(__file__).resolve().parent / "results" / "usl-prueba"
ESCALONES = [1, 2, 4, 8, 16, 32, 48, 64, 96, 128]
DURACION_S = 60
RUIDO = 0.03  # 3 %

# (modo, réplicas): (λ, σ, κ) — valores inventados
PARAMETROS = {
    ("lectura", "1"): (60, 0.08, 0.0012),
    ("lectura", "2"): (60, 0.05, 0.0006),
    ("lectura", "3"): (60, 0.04, 0.0004),
    ("escritura", "1"): (25, 0.20, 0.0030),
    ("escritura", "2"): (25, 0.17, 0.0024),
    ("escritura", "3"): (25, 0.15, 0.0020),
}


def main():
    random.seed(42)
    CARPETA.mkdir(parents=True, exist_ok=True)
    for (modo, replicas), (lam, sigma, kappa) in PARAMETROS.items():
        for n in ESCALONES:
            x = lam * n / (1 + sigma * (n - 1) + kappa * n * (n - 1))
            x *= random.gauss(1, RUIDO)
            lat_media_ms = 1000 * n / x  # ley de Little: R = N / X
            resultado = {
                "modo": modo,
                "replicas": replicas,
                "n": n,
                "duracion_s": DURACION_S,
                "ops": int(x * DURACION_S),
                "errores": 0,
                "x": x,
                "lat_p50_ms": lat_media_ms * 0.8,
                "lat_p95_ms": lat_media_ms * 1.8,
                "lat_p99_ms": lat_media_ms * 2.5,
                "fecha": "datos-de-prueba",
            }
            nombre = CARPETA / f"{modo}-r{replicas}-n{n:03d}.json"
            nombre.write_text(json.dumps(resultado, indent=2), encoding="utf-8")

    print(f"Datos de prueba creados en {CARPETA}")
    print("Parámetros con los que se han generado (el ajuste debe acercarse a ellos):")
    for (modo, replicas), (lam, sigma, kappa) in PARAMETROS.items():
        print(f"  {modo:9} r{replicas}: λ = {lam}, σ = {sigma}, κ = {kappa}")


if __name__ == "__main__":
    main()
