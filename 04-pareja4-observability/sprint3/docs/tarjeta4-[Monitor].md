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

<!-- 📷 CAPTURA: hoja "Datos" del Excel de la API con una tabla de prueba y su bloque de parámetros -->
<!-- Imagen pendiente: ![Hoja Datos del Excel de la API](imgs/t4-excel-api-datos.png) -->

<!-- 📷 CAPTURA: hoja "Gráficos" con la comparación por número de réplicas -->
<!-- Imagen pendiente: ![Comparación por número de réplicas](imgs/t4-excel-api-comparativa.png) -->

En pantalla se muestra un resumen con α, β, N* y X máx de cada prueba, y
avisos cuando hay pocos niveles de N, cuando N* queda por encima del N
máximo medido (extrapolación) o cuando β ≤ 0.

> La primera versión del script generaba una carpeta con gráficas en
> PNG. Se cambió por el libro de Excel para seguir el formato de la
> plantilla de la asignatura y para que los cálculos queden como fórmulas
> que se pueden revisar.

#### Incidencia 1: `ModuleNotFoundError: No module named 'openpyxl'`

**Problema.** Al ejecutar el script en el equipo personal:

``` text
File "...\usl_ajuste.py", line 38, in <module>
    from openpyxl import Workbook
ModuleNotFoundError: No module named 'openpyxl'
```

**Causa.** Al pasar de generar imágenes a generar un Excel, el script
dejó de necesitar `matplotlib` y `scipy` y pasó a necesitar `openpyxl`,
que no estaba instalada.

**Solución.**

``` bash
python -m pip install openpyxl numpy
```

Hay que usar el mismo intérprete para instalar y para ejecutar
(`python -m pip ...` y `python usl_ajuste.py`), por si hay más de un
Python en el equipo.

------------------------------------------------------------------------

## Tarea 2. Validación con datos inventados

Para comprobar el ajuste antes de tener las mediciones reales se creó
`generar_datos_prueba.py`. Genera JSON con el mismo formato que `usl.js`
a partir de parámetros USL conocidos, con un 3 % de ruido, en una
carpeta separada para no mezclarlos con los datos reales:

``` bash
python generar_datos_prueba.py
python usl_ajuste.py --dir results/usl-prueba
```

El ajuste recupera los parámetros de partida. Por ejemplo, para
lectura con 3 réplicas:

| Parámetro | Valor de partida | Valor ajustado |
| :--- | ---: | ---: |
| α | 0,04 | 0,0382 |
| β | 0,0004 | 0,000420 |

#### Incidencia 2: a y b intercambiados en el Excel

**Problema.** Los parámetros que calculaba el Excel no coincidían con
los del script: α y β salían con valores absurdos.

**Causa.** `LINEST` devuelve los coeficientes en **orden inverso** al de
las columnas de entrada. Con las columnas `X^{2,1}` (primero X², luego
X), el primer coeficiente que devuelve es el de X y el segundo, el de X².

**Solución.** Tomar a de la posición `(1, 2)` y b de la `(1, 1)`.
Después de la corrección, el Excel y el script dan exactamente los
mismos valores.

> No se suben al repositorio ni los datos inventados ni el Excel
> generado con ellos, para que no se confundan con mediciones reales.

------------------------------------------------------------------------

## Tarea 3. USL de MinIO a partir de `warp`

La Pareja 3 midió MinIO directamente con `warp` (sin pasar por la API),
con objetos de 1 KiB y 1 MiB, en operaciones PUT y GET, y con
concurrencias de 1 a 32. Los resultados están en
`03-pareja3-storage/sprint3/resultados.txt`.

#### Incidencia 3: los datos parecían incompletos

**Problema.** La primera captura recibida solo mostraba los resultados
de objetos de 1 MiB, que no son comparables con las escrituras de la API
(archivos de 1 KB).

**Causa.** La captura se había hecho con `grep ... | tail -n 24`, que
solo muestra las últimas líneas del archivo.

**Solución.** Consultar el archivo completo en el repositorio, que
incluye también la serie de 1 KiB.

### 3.1. Conversión y ajuste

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

<!-- 📷 CAPTURA: Excel de MinIO con la prueba PUT 1 KiB -->
<!-- Imagen pendiente: ![Excel de MinIO](imgs/t4-excel-minio-put-1kib.png) -->

### 3.2. Resultados

| Prueba | α (contención) | β (coherencia) | N* | X máx |
| :--- | ---: | ---: | ---: | ---: |
| PUT 1 KiB | 0,570 | 0,00296 | 12 | 221 obj/s |
| PUT 1 MiB | 1,022 | < 0 | sin máximo | — |
| GET 1 KiB | 0,850 | < 0 | sin máximo | — |
| GET 1 MiB | 0,791 | 0,00521 | 6 | 82 obj/s |

- **PUT 1 KiB** es la prueba comparable con las escrituras de la API.
  MinIO apenas mejora a partir de 4–8 escrituras simultáneas (de 141 a
  unos 220 obj/s) y luego se estanca: domina la **contención**. Si las
  escrituras de la API tienen una α parecida y un X máx inferior, el
  cuello de botella de las subidas es el almacenamiento.
- **PUT 1 MiB** da α ≈ 1: el rendimiento es plano desde N = 1 (unos
  17–19 MiB/s). Es el comportamiento de un recurso totalmente en serie,
  muy probablemente el disco HDD del Nodo 1, saturado desde el primer
  usuario.
- **Las pruebas GET** no se ajustan bien al modelo (β negativa): las
  lecturas son casi planas, con saltos que parecen ruido o efecto de
  caché.

### 3.3. Limitaciones

- El cliente de `warp` tenía un límite de 1 CPU (`limits.cpu: 1000m`
  en `warp-job.yaml`): con concurrencias altas, parte del techo podría
  ser del propio cliente.
- Una sola ejecución de 17 s por punto y concurrencia solo hasta 32 (el
  USL de la API llega a 128). Con 6 puntos, el ajuste es orientativo.
- `warp` escribe directamente en MinIO, mientras que la API además
  guarda los metadatos en MySQL.

------------------------------------------------------------------------

## Tarea 4. Sección de disponibilidad para el informe

Se reunieron los resultados de los experimentos de fallo de la Pareja 1
(9 de diciembre) y la medición con Blackbox Exporter (Tarjeta 2) en una
sección para el informe de capacidad, que redacta el compañero de
pareja.

### 4.1. Revisión de los datos de la Pareja 1

Los identificadores de los tests son marcas de tiempo Unix, lo que
permitió situarlos en el tiempo y buscarlos en Grafana. Al revisar los
resultados y el script de la prueba se detectó:

- **Pérdidas repetidas en los tests de nodo.** Las cifras de "ventana
  caída" y "pérdidas" de los tests de nodo coincidían al milisegundo con
  las del test de la IP virtual anterior. El script no borraba los
  archivos `parar` y `fallos.log` de la prueba anterior: el generador de
  carga se detenía nada más arrancar y se volvía a leer el registro
  antiguo. Esas cifras se descartaron. La corrección es limpiar antes de
  lanzar la carga:

  ``` bash
  rm -f parar fallos.log carga.log
  ```

- **Un test incoherente.** El de `tolerationSeconds` 30 tardaba más en
  reubicar el pod que el de 300, y pasaba de "pod creado" a "Ready" en
  174 ms. La Pareja 1 confirmó que era erróneo y se descartó, igual que
  un test de la IP virtual con datos incorrectos.

- **Alcance de la simulación.** `systemctl stop k3s-agent` corta la
  comunicación del nodo con el clúster, pero en k3s los contenedores del
  nodo siguen en marcha. La prueba es válida para medir la detección y
  la reubicación, no las peticiones perdidas.

### 4.2. Resultados incluidos en el informe

**Conmutación de la IP virtual (Nodo 1 → Nodo 4)**

| Fuente | Conmutación | Tiempo sin servicio |
| :--- | ---: | ---: |
| Pareja 1, test 1796840200 | 5,19 s | 3,79 s |
| Pareja 1, test 1796843487 | 6,30 s | 5,22 s |
| Blackbox Exporter (1 comprobación/s) | — | ≈ 3 s |

La vuelta de la IP al Nodo 1 no produjo ningún corte detectable. Con una
conmutación al mes, unos 4,5 s sin servicio equivalen a una
disponibilidad del 99,9998 %.

**Caída de un nodo trabajador**

| `tolerationSeconds` | Detección | Reubicación | Arranque | Total |
| :--- | ---: | ---: | ---: | ---: |
| 300 (por defecto) | 44,1 s | 300,0 s | 7,8 s | 351,8 s |
| 20 | 50,6 s | 19,1 s | 6,6 s | 76,3 s |

La reubicación coincide con `tolerationSeconds`. Reducirlo acorta la
recuperación, pero hace que un corte de red breve provoque movimientos
de pods innecesarios.

### 4.3. Relación con la capacidad

La caída de un nodo no deja el servicio sin respuesta, porque las otras
dos réplicas siguen atendiendo. Durante el tiempo de recuperación, el
sistema funciona con 2 réplicas en lugar de 3. El Excel de la API da el
X máx de cada configuración, de modo que el informe puede cuantificar
cuánta capacidad se pierde y durante cuánto tiempo.

**Comprobación:** el script genera los Excel de la API y de MinIO sin
errores en las fórmulas, los parámetros coinciden con los calculados en
Python y la sección de disponibilidad está entregada para el informe.
