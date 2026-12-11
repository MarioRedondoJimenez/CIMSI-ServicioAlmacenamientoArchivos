# TARJETA 4. Ajuste del modelo USL y análisis de MinIO

## Objetivo

Automatizar el cálculo de la Ley Universal de Escalabilidad (USL) a
partir de las mediciones de k6, para obtener de cada prueba (lectura y
escritura con 1, 2 y 3 réplicas de la API) los parámetros de contención
(α) y coherencia (β), la concurrencia óptima N* y el rendimiento máximo
X máx. Aplicar el mismo análisis a los resultados de `warp` de la Pareja
3 para comparar la escalabilidad de MinIO con la del servicio completo,
y preparar los resultados de disponibilidad para el informe de
capacidad.

Los scripts se ejecutan en un equipo personal, no en el Nodo 5, para no
quitar CPU al generador de carga durante las mediciones.

Archivos de esta tarjeta (en `04-pareja4-observability/sprint3/files/`):

``` text
usl_ajuste.py                       # ajuste USL y generación del Excel
generar_datos_prueba.py             # datos inventados para validar el ajuste
warp_a_json.py                      # conversión de los resultados de warp (Pareja 3)
results/usl/usl-resultados.xlsx     # ajuste de las pruebas reales de la API
results/usl-minio/minio-usl.xlsx    # ajuste de MinIO
```

------------------------------------------------------------------------

## Tarea 1. Script de ajuste `usl_ajuste.py`

### 1.1. Modelo

La USL describe el rendimiento X en función de la concurrencia N:

``` text
              λ · N
X(N) = ───────────────────────────
        1 + α(N − 1) + β·N(N − 1)
```

| Parámetro | Significado |
| :--- | :--- |
| λ | Rendimiento con un solo usuario |
| α (contención) | Parte del trabajo que se hace en serie, por colas en un recurso compartido |
| β (coherencia) | Coste de coordinación entre trabajos concurrentes; hace que el rendimiento baje a partir de cierto punto |

Se sigue el método de la plantilla de la asignatura, que linealiza el
modelo:

``` text
C(N) = X(N) / X(1)           capacidad relativa
X    = N − 1
Y    = N / C(N) − 1          desviación de la linealidad
Y    = a·X² + b·X            regresión sin término independiente
β    = a        α = b − β
N*   = INT(√((1 − α) / β))   concurrencia óptima
X máx = C(N*) · X(1)         rendimiento máximo modelado
```

### 1.2. Datos de entrada

El script lee los JSON que genera `usl.js` en cada escalón
(`results/usl/<modo>-r<réplicas>-n<NNN>.json`), con los campos `modo`,
`replicas`, `n`, `x` (operaciones correctas por segundo) y `errores`.
Los agrupa por modo y número de réplicas, y:

- promedia los escalones repetidos, guardados en subcarpetas
  (`results/usl/rep1/`, `rep2/`...);
- descarta los escalones con más errores de los permitidos
  (`--max-errores`, por defecto 5 %);
- omite las pruebas sin el escalón N = 1, necesario para X(1), o con
  menos de 3 niveles de N.

### 1.3. Salida: libro de Excel

``` bash
python usl_ajuste.py
python usl_ajuste.py --dir results/usl --salida results/usl/usl-resultados.xlsx --max-errores 1
```

El script genera un único libro de Excel con dos hojas:

- **Datos**: una tabla por prueba con las columnas N, X(N) medido, C(N),
  eficiencia C(N)/N, N/C(N), X = N−1, Y = N/C(N)−1, C(N) modelada y X(N)
  modelado. Debajo, un bloque de parámetros por prueba: a, b, β, α, N*,
  C(N*), X máx y el R² de la regresión. Todo lo calculado son fórmulas de
  Excel; los coeficientes salen de `LINEST`:

  ``` text
  a = INDEX(LINEST(Y, X^{2,1}, FALSE), 1, 2)
  b = INDEX(LINEST(Y, X^{2,1}, FALSE), 1, 1)
  ```

  Si β ≤ 0, el modelo no tiene máximo: N* muestra "sin máximo" y los
  valores siguientes, "n/a".

- **Gráficos**: por cada prueba, X(N) medido frente al modelado y la
  regresión Y frente a X con su línea de tendencia polinómica de grado 2
  por el origen. Además, una comparación por número de réplicas para
  lectura y otra para escritura.
  

En pantalla se muestra un resumen con α, β, N* y X máx de cada prueba, y
avisos cuando hay pocos niveles de N, cuando N* queda por encima del N
máximo medido (extrapolación) o cuando β ≤ 0.

------------------------------------------------------------------------

## Tarea 2. USL de MinIO a partir de `warp`

La Pareja 3 midió MinIO directamente con `warp` (sin pasar por la API),
con objetos de 1 KiB y 1 MiB, en operaciones PUT y GET, y con
concurrencias de 1 a 32. Los resultados están en
`03-pareja3-storage/sprint3/resultados.txt`.

#### Incidencia 2: los datos parecían incompletos

**Problema.** La primera captura recibida solo mostraba los resultados
de objetos de 1 MiB, que no son comparables con las escrituras de la API
(archivos de 1 KB).

**Causa.** La captura se había hecho con `grep ... | tail -n 24`, que
solo muestra las últimas líneas del archivo.

**Solución.** Consultar el archivo completo en el repositorio, que
incluye también la serie de 1 KiB.

### 2.1. Conversión y ajuste

`warp_a_json.py` lee los bloques del archivo
(`=== PUT 1KiB concurrencia 4 ===` seguido de
`* Average: ... MiB/s, ... obj/s`) y crea un JSON por bloque con el
formato de `usl.js`, con `modo` igual a `minio-put-1KiB`,
`minio-get-1MiB`, etc., y `x` en objetos por segundo. `usl_ajuste.py`
reconoce estas pruebas y las muestra como "MinIO PUT 1KiB".

``` bash
python warp_a_json.py resultados.txt
python usl_ajuste.py --dir results/usl-minio --salida results/usl-minio/minio-usl.xlsx
```

### 2.2. Resultados

| Prueba | α (contención) | β (coherencia) | N* | X máx |
| :--- | ---: | ---: | ---: | ---: |
| PUT 1 KiB | 0,570 | 0,00296 | 12 | 221 obj/s |
| PUT 1 MiB | 1,022 | < 0 | sin máximo | — |
| GET 1 KiB | 0,850 | < 0 | sin máximo | — |
| GET 1 MiB | 0,791 | 0,00521 | 6 | 82 obj/s |

**Comprobación:** el script genera los Excel de la API y de MinIO sin
errores en las fórmulas, los parámetros coinciden con los calculados en
Python y la sección de disponibilidad está entregada para el informe.
