#!/usr/bin/env python3
# =====================================================================
# usl_ajuste.py — Modelo de escalabilidad USL en Excel
# (Pareja 4, Sprint 3)
#
# Lee los resultados de los escalones que genera usl.sh / usl.js
# (results/usl/<modo>-r<réplicas>-n<NNN>.json) y crea un libro de Excel
# con dos hojas:
#   Datos     una tabla por prueba (modo + réplicas) con C(N), eficiencia,
#             N/C(N), X = N-1, Y = N/C(N)-1 y el modelo, y los parámetros
#             USL calculados con la regresión Y = a·X² + b·X:
#               β (coherencia) = a      α (contención) = b − β
#               N* = INT(√((1−α)/β))    X máx = C(N*)·X(1)
#   Gráficos  X(N) medido frente al modelado, la regresión de cada prueba
#             y la comparación por número de réplicas.
# Todas las columnas calculadas son fórmulas de Excel.
#
# Uso (desde la carpeta donde están usl.sh y usl.js):
#   python3 usl_ajuste.py
#   python3 usl_ajuste.py --dir results/usl --salida results/usl/usl-resultados.xlsx
#   python3 usl_ajuste.py --max-errores 1     # descarta escalones con > 1 % de errores
#
# Repeticiones: si se repite un escalón, guardad cada ejecución en una
# subcarpeta (results/usl/rep1/, results/usl/rep2/...). El script lee
# todas las subcarpetas y usa la media de X de cada escalón.
#
# Requisitos: python3, numpy y openpyxl.
# =====================================================================

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from openpyxl import Workbook
from openpyxl.chart import Reference, ScatterChart, Series
from openpyxl.chart.trendline import Trendline
from openpyxl.drawing.text import CharacterProperties, ParagraphProperties
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

CARPETA_SCRIPT = Path(__file__).resolve().parent

# ---------------------------------------------------------------------
# Paleta y estilos
# ---------------------------------------------------------------------
AZUL_CABECERA = "2F5597"
AZUL_TITULO = "1F4E78"
AMARILLO = "FFF2CC"
VERDE = "E2EFDA"
GRIS_BORDE = "BFBFBF"
COLORES_BLOQUE = [AMARILLO, VERDE]
COLORES_SERIE = ["2F5597", "548235", "BF8F00", "1F4E78", "C55A11"]

FUENTE = "Arial"
LADO = Side(style="thin", color=GRIS_BORDE)
BORDE = Border(left=LADO, right=LADO, top=LADO, bottom=LADO)
CENTRO = Alignment(horizontal="center", vertical="center", wrap_text=True)
IZQUIERDA = Alignment(horizontal="left", vertical="center")
DERECHA = Alignment(horizontal="right", vertical="center")

NOMBRE_MODO = {"lectura": "Lectura", "escritura": "Escritura"}

CABECERAS = [
    "Prueba",
    "Concurrencia\nN",
    "X(N) medido\n(ops/s)",
    "C(N) =\nX(N)/X(1)",
    "Eficiencia\nC(N)/N",
    "Inverso\nN/C(N)",
    "X = N-1",
    "Y = N/C(N)-1",
    "C(N)\nmodelada",
    "X(N) modelado\n(ops/s)",
]
FORMATOS = [None, "0", "#,##0.00", "0.000", "0.0%", "0.000", "0", "0.000", "0.000", "#,##0.00"]
ANCHOS = [16, 13, 15, 13, 13, 13, 10, 14, 13, 16]


def fill(color):
    return PatternFill("solid", start_color=color, end_color=color)


def etiqueta(modo, replicas):
    if modo.startswith("minio-"):  # resultados de warp convertidos con warp_a_json.py
        _, operacion, tamano = modo.split("-", 2)
        return f"MinIO {operacion.upper()} {tamano}"
    r = "réplica" if replicas == "1" else "réplicas"
    return f"{NOMBRE_MODO.get(modo, modo)} · {replicas} {r}"


# ---------------------------------------------------------------------
# Lectura de resultados
# ---------------------------------------------------------------------
def leer_resultados(carpeta, max_errores):
    """Devuelve {(modo, réplicas): {N: [X medidos]}} y la lista de avisos."""
    datos = defaultdict(lambda: defaultdict(list))
    avisos = []
    archivos = sorted(carpeta.rglob("*.json"))
    if not archivos:
        sys.exit(f"No hay resultados .json en {carpeta}")

    for ruta in archivos:
        try:
            r = json.loads(ruta.read_text(encoding="utf-8"))
            modo, replicas, n, x = r["modo"], str(r["replicas"]), int(r["n"]), float(r["x"])
        except (KeyError, ValueError, json.JSONDecodeError) as e:
            avisos.append(f"Se ignora {ruta.name}: formato no válido ({e})")
            continue

        ops, errores = r.get("ops", 0) or 0, r.get("errores", 0) or 0
        tasa_error = 100 * errores / (ops + errores) if ops + errores else 100.0
        if tasa_error > max_errores:
            avisos.append(
                f"Se descarta {ruta.name}: {tasa_error:.2f} % de errores (> {max_errores} %)")
            continue
        if errores:
            avisos.append(f"{ruta.name}: {errores} errores ({tasa_error:.2f} %), se mantiene")
        datos[(modo, replicas)][n].append(x)
    return datos, avisos


# ---------------------------------------------------------------------
# Mismo cálculo que el Excel, para mostrarlo en pantalla
# ---------------------------------------------------------------------
def parametros(ns, xs):
    c = xs / xs[0]
    x = ns - 1
    y = ns / c - 1
    (a, b), *_ = np.linalg.lstsq(np.column_stack([x ** 2, x]), y, rcond=None)
    beta, alfa = a, b - a
    if beta > 0:
        n_star = int(math.sqrt((1 - alfa) / beta))
        c_star = n_star / (1 + alfa * (n_star - 1) + beta * n_star * (n_star - 1))
        x_max = c_star * xs[0]
    else:
        n_star = c_star = x_max = None
    return a, b, alfa, beta, n_star, x_max


# ---------------------------------------------------------------------
# Hoja Datos
# ---------------------------------------------------------------------
def celda(ws, fila, col, valor, formato=None, color=None, negrita=False, alineacion=CENTRO,
          color_texto="000000"):
    c = ws.cell(row=fila, column=col, value=valor)
    c.font = Font(name=FUENTE, size=10, bold=negrita, color=color_texto)
    c.border = BORDE
    c.alignment = alineacion
    if formato:
        c.number_format = formato
    if color:
        c.fill = fill(color)
    return c


def hoja_datos(wb, pruebas):
    ws = wb.active
    ws.title = "Datos"
    ws.sheet_view.showGridLines = False

    for col, (texto, ancho) in enumerate(zip(CABECERAS, ANCHOS), start=1):
        celda(ws, 1, col, texto, color=AZUL_CABECERA, negrita=True, color_texto="FFFFFF")
        ws.column_dimensions[chr(64 + col)].width = ancho
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = "A2"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    # Tablas de datos, una detrás de otra
    fila = 2
    for i, p in enumerate(pruebas):
        color = COLORES_BLOQUE[i % 2]
        p["color"] = color
        p["fila_ini"] = fila
        p["fila_fin"] = fila + len(p["ns"]) - 1
        fila = p["fila_fin"] + 1

    # Posición de los bloques de parámetros (debajo de las tablas)
    fila += 2
    for p in pruebas:
        p["fila_param"] = fila
        fila += 10

    for p in pruebas:
        f1, color = p["fila_ini"], p["color"]
        alfa, beta = f"$F${p['fila_param'] + 4}", f"$F${p['fila_param'] + 3}"
        for k, (n, x) in enumerate(zip(p["ns"], p["xs"])):
            r = f1 + k
            valores = [
                int(n),
                float(x),
                f"=C{r}/$C${f1}",
                f"=D{r}/B{r}",
                f"=B{r}/D{r}",
                f"=B{r}-1",
                f"=F{r}-1",
                f"=B{r}/(1+{alfa}*(B{r}-1)+{beta}*B{r}*(B{r}-1))",
                f"=I{r}*$C${f1}",
            ]
            for col, (v, fmt) in enumerate(zip(valores, FORMATOS[1:]), start=2):
                celda(ws, r, col, v, formato=fmt, color=color, alineacion=DERECHA)
        ws.merge_cells(start_row=f1, start_column=1, end_row=p["fila_fin"], end_column=1)
        celda(ws, f1, 1, etiqueta(p["modo"], p["replicas"]), color=color, negrita=True)
        for r in range(f1 + 1, p["fila_fin"] + 1):
            ws.cell(row=r, column=1).border = BORDE

        # Bloque de parámetros
        fp, ff = p["fila_param"], p["fila_fin"]
        ws.merge_cells(start_row=fp, start_column=1, end_row=fp, end_column=10)
        titulo = (f"PARÁMETROS DE ESCALABILIDAD USL - {etiqueta(p['modo'], p['replicas']).upper()} "
                  f"(regresión Y = a·X² + b·X)")
        c = celda(ws, fp, 1, titulo, color=AZUL_TITULO, negrita=True, alineacion=IZQUIERDA,
                  color_texto="FFFFFF")
        for col in range(2, 11):
            ws.cell(row=fp, column=col).fill = fill(AZUL_TITULO)

        rango_y, rango_x = f"H{f1}:H{ff}", f"G{f1}:G{ff}"
        e = lambda k: f"F{fp + k}"  # noqa: E731
        filas_param = [
            ("a = coeficiente de X² (regresión)",
             f"=INDEX(LINEST({rango_y},{rango_x}^{{2,1}},FALSE),1,2)", "0.000000", False),
            ("b = coeficiente de X (regresión)",
             f"=INDEX(LINEST({rango_y},{rango_x}^{{2,1}},FALSE),1,1)", "0.000000", False),
            ("β (coherencia) = a", f"={e(1)}", "0.000000", False),
            ("α (contención) = b - β", f"={e(2)}-{e(3)}", "0.000000", False),
            ("N* (concurrencia óptima) = INT(√((1-α)/β))",
             f'=IF({e(3)}>0,INT(SQRT((1-{e(4)})/{e(3)})),"sin máximo")', "0", True),
            ("C(N*) = capacidad relativa máxima modelada",
             f'=IF(ISNUMBER({e(5)}),{e(5)}/(1+{e(4)}*({e(5)}-1)+{e(3)}*{e(5)}*({e(5)}-1)),"n/a")',
             "0.000", False),
            ("X máx modelado (ops/s) = C(N*)·X(1)",
             f'=IF(ISNUMBER({e(6)}),{e(6)}*C{f1},"n/a")', "#,##0.00", True),
            ("R² de la regresión",
             f"=INDEX(LINEST({rango_y},{rango_x}^{{2,1}},FALSE,TRUE),3,1)", "0.0000", False),
        ]
        for k, (texto, formula, fmt, negrita) in enumerate(filas_param, start=1):
            r = fp + k
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
            celda(ws, r, 1, texto, color=p["color"], negrita=negrita, alineacion=IZQUIERDA)
            for col in range(2, 6):
                ws.cell(row=r, column=col).border = BORDE
                ws.cell(row=r, column=col).fill = fill(p["color"])
            celda(ws, r, 6, formula, formato=fmt, color=p["color"], negrita=negrita,
                  alineacion=DERECHA)
    return ws


# ---------------------------------------------------------------------
# Hoja Gráficos
# ---------------------------------------------------------------------
def preparar(chart, titulo, eje_x, eje_y):
    chart.title = titulo
    chart.title.tx.rich.p[0].pPr = ParagraphProperties(defRPr=CharacterProperties(sz=1200, b=True))
    chart.style = 13
    chart.roundedCorners = False
    chart.height, chart.width = 8, 15
    chart.x_axis.title = eje_x
    chart.y_axis.title = eje_y
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.x_axis.majorGridlines = None
    chart.legend.position = "b"
    chart.legend.overlay = False
    chart.title.overlay = False
    chart.x_axis.title.overlay = False
    chart.y_axis.title.overlay = False
    chart.x_axis.scaling.min = 0
    chart.y_axis.scaling.min = 0
    chart.y_axis.number_format = "#,##0"
    chart.x_axis.number_format = "0"
    return chart


def serie(ws_datos, col_y, col_x, f1, ff, titulo, color, puntos, suave=False):
    s = Series(Reference(ws_datos, min_col=col_y, min_row=f1, max_row=ff),
               Reference(ws_datos, min_col=col_x, min_row=f1, max_row=ff), title=titulo)
    if puntos:
        s.marker.symbol = "circle"
        s.marker.size = 7
        s.marker.graphicalProperties.solidFill = color
        s.marker.graphicalProperties.line.solidFill = color
        s.graphicalProperties.line.noFill = True
    else:
        s.marker.symbol = "none"
        s.graphicalProperties.line.solidFill = color
        s.graphicalProperties.line.width = 28575
        s.smooth = suave
    return s


def hoja_graficos(wb, ws_datos, pruebas):
    ws = wb.create_sheet("Gráficos")
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    fila = 1

    for p in pruebas:
        f1, ff = p["fila_ini"], p["fila_fin"]
        nombre = etiqueta(p["modo"], p["replicas"])

        ch = preparar(ScatterChart(), f"{nombre}: X(N) medido y modelado",
                      "Usuarios concurrentes (N)", "X (ops/s)")
        ch.series.append(serie(ws_datos, 10, 2, f1, ff, "X(N) modelado", "548235", False, True))
        ch.series.append(serie(ws_datos, 3, 2, f1, ff, "X(N) medido", "1F4E78", True))
        ws.add_chart(ch, f"A{fila}")

        reg = preparar(ScatterChart(), f"{nombre}: regresión Y = a·X² + b·X",
                       "X = N-1", "Y = N/C(N)-1")
        s = serie(ws_datos, 8, 7, f1, ff, "Y = N/C(N)-1", "2F5597", True)
        s.trendline = Trendline(trendlineType="poly", order=2, intercept=0,
                                dispEq=True, dispRSqr=True)
        reg.y_axis.number_format = "0.0"
        reg.series.append(s)
        ws.add_chart(reg, f"J{fila}")
        fila += 17

    for modo in dict.fromkeys(p["modo"] for p in pruebas):
        del_modo = [p for p in pruebas if p["modo"] == modo]
        if len(del_modo) < 2:
            continue
        ch = preparar(ScatterChart(),
                      f"{NOMBRE_MODO.get(modo, modo)}: comparación por número de réplicas",
                      "Usuarios concurrentes (N)", "X (ops/s)")
        ch.width = 31
        for color, p in zip(COLORES_SERIE, del_modo):
            f1, ff = p["fila_ini"], p["fila_fin"]
            r = "réplica" if p["replicas"] == "1" else "réplicas"
            ch.series.append(serie(ws_datos, 10, 2, f1, ff, f"{p['replicas']} {r} (modelo)",
                                   color, False, True))
            ch.series.append(serie(ws_datos, 3, 2, f1, ff, f"{p['replicas']} {r} (medido)",
                                   color, True))
        ws.add_chart(ch, f"A{fila}")
        fila += 17


# ---------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Modelo USL en Excel a partir de usl.sh")
    parser.add_argument("--dir", type=Path, default=CARPETA_SCRIPT / "results" / "usl",
                        help="carpeta con los JSON de los escalones (por defecto results/usl)")
    parser.add_argument("--salida", type=Path, default=None,
                        help="archivo Excel de salida (por defecto <dir>/usl-resultados.xlsx)")
    parser.add_argument("--max-errores", type=float, default=5.0,
                        help="descarta escalones con más de este %% de errores (por defecto 5)")
    args = parser.parse_args()
    salida = args.salida or args.dir / "usl-resultados.xlsx"

    datos, avisos = leer_resultados(args.dir, args.max_errores)
    for a in avisos:
        print("Aviso:", a)
    if avisos:
        print()

    orden_modo = {"lectura": 0, "escritura": 1}
    pruebas = []
    for (modo, replicas), escalones in sorted(
            datos.items(), key=lambda kv: (orden_modo.get(kv[0][0], 9), kv[0][0], kv[0][1])):
        ns = np.array(sorted(escalones), dtype=float)
        xs = np.array([np.mean(escalones[int(n)]) for n in ns])
        nombre = etiqueta(modo, replicas)
        if ns[0] != 1:
            print(f"{nombre}: falta el escalón N = 1, necesario para X(1). Se omite.\n")
            continue
        if len(ns) < 3:
            print(f"{nombre}: solo {len(ns)} niveles de N, hacen falta al menos 3. Se omite.\n")
            continue
        if len(ns) < 6:
            print(f"Aviso: {nombre} tiene solo {len(ns)} niveles de N; el ajuste será poco fiable.")

        a, b, alfa, beta, n_star, x_max = parametros(ns, xs)
        print(f"{nombre}  ({len(ns)} niveles de N, de {int(ns[0])} a {int(ns[-1])})")
        print(f"  α (contención) = {alfa:.6f}   β (coherencia) = {beta:.6f}")
        if n_star is None:
            print("  β ≤ 0: el modelo no tiene máximo en el rango medido.\n")
        else:
            extra = "  (por encima del N medido: extrapolación)" if n_star > ns[-1] else ""
            print(f"  N* = {n_star}   X máx = {x_max:.1f} ops/s{extra}\n")
        pruebas.append(dict(modo=modo, replicas=replicas, ns=ns, xs=xs))

    if not pruebas:
        sys.exit("No se ha podido ajustar ninguna prueba.")

    wb = Workbook()
    ws_datos = hoja_datos(wb, pruebas)
    hoja_graficos(wb, ws_datos, pruebas)
    salida.parent.mkdir(parents=True, exist_ok=True)
    wb.save(salida)
    print(f"Excel generado: {salida}")


if __name__ == "__main__":
    main()
