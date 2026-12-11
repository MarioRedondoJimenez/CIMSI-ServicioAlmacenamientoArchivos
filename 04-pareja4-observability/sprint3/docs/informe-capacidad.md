# Informe final de capacidad — Sprint 3

**Pareja 4 — Observabilidad y pruebas** · Estudio de escalabilidad con la Ley Universal de Escalabilidad (USL)

---

## 1. Objetivo

Responder a tres preguntas sobre el servicio de almacenamiento de archivos:

1. **¿Dónde está el cuello de botella** cuando aumenta el número de usuarios concurrentes?
2. **¿Cuánto aporta cada réplica** de la API (1, 2 y 3 réplicas)?
3. **¿Qué estrategia de escalado conviene**: escalado vertical (más recursos por pod) u horizontal (más réplicas, HPA)?

Además, se compara el comportamiento de la API con el de **MinIO por sí solo**, a partir de las pruebas con `warp` de la Pareja 3.

## 2. Entorno

| Elemento | Valor |
| :--- | :--- |
| Clúster | k3s, 5 nodos de 2 núcleos (nodo 5: control-plane y monitorización) |
| API | FastAPI, **un proceso `uvicorn` por pod**, réplicas en los nodos 2, 3 y 4 |
| Recursos de la API | `requests: cpu 100m, memory 192Mi` · `limits: memory 512Mi` (**sin límite de CPU**) |
| Base de datos | MySQL (`mysql-0`, `mysql-1`) en los nodos 2 y 3 |
| Almacenamiento | MinIO (namespace `storage`) |
| Punto de entrada | HAProxy, IP virtual `192.168.120.160:80` |
| Generador de carga | k6, ejecutado **desde el nodo 5** (red interna) |

## 3. Metodología

### 3.1. Pruebas por escalones

Cada prueba mide el rendimiento **X(N)** (operaciones correctas por segundo) con **N usuarios virtuales constantes**:

- **Escalones:** N = 1, 2, 4, 8, 16, 32, 48, 64, 96 y 128.
- **60 s por escalón**, con 15 s de pausa entre escalones.
- **Sin pausas** (`sleep`) dentro de cada usuario: N es exactamente el número de peticiones simultáneas.
- **Una sola operación por prueba**, con archivos de **1 KB**:
  - **Lectura:** `GET /files/{id}/download` sobre 20 archivos subidos al inicio.
  - **Escritura:** `POST /files`. Los archivos no se borran durante la prueba; al final se eliminan todos con `limpiar-usl.js`.
- Cada configuración de réplicas la aplica la Pareja 2 con `kubectl scale`, y se comprueba con `kubectl get deployment` antes de medir.
- Durante algunas pruebas se registra la CPU y la memoria de pods y nodos cada 15 s con `kubectl top`.

### 3.2. Modelo USL

La Ley Universal de Escalabilidad (Gunther) describe el rendimiento con tres parámetros:

```
                 λ · N
X(N) = ───────────────────────────
        1 + σ·(N−1) + κ·N·(N−1)
```

- **λ:** rendimiento ideal de un usuario, X(1).
- **σ (contención):** fracción del trabajo que hace cola en un recurso compartido. Provoca que la curva **se aplane**.
- **κ (coherencia):** coste de coordinación entre peticiones simultáneas. Provoca que la curva **baje** a partir de un punto.

De ellos se obtienen la **concurrencia óptima** N\* = √((1 − σ) / κ) y el **rendimiento máximo** X_max = X(N\*).

**Ajuste** (script `usl_ajuste.py`): con C(N) = X(N)/X(1), se transforman los datos a `X = N − 1` e `Y = N/C(N) − 1`, que según el modelo cumplen `Y = κ·X² + (σ + κ)·X`. Una regresión cuadrática sin término independiente da κ = a y σ = b − a.

**Bondad del ajuste:** el R² que calcula el Excel se obtiene sobre la parábola transformada y sin término independiente (`LINEST(..., FALSE)`), por lo que sale cercano a 1 casi siempre. En este informe se usa el **R² sobre X(N)**, que mide si la curva del modelo pasa cerca de los rendimientos medidos.

## 4. Resultados

### 4.1. Rendimiento medido X(N) (ops/s)

**Lectura**

| N | 1 réplica | 2 réplicas (control, 11 dic.) | 3 réplicas | 2 réplicas (9 dic.) |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 100,4 | 60,7 | 59,2 | 61,8 |
| 2 | 182,0 | 159,3 | 152,2 | 140,2 |
| 4 | 186,2 | 215,6 | 334,9 | 283,9 |
| 8 | 182,1 | 316,2 | 378,9 | 427,6 |
| 16 | 188,3 | 300,3 | 431,7 | 523,4 |
| 32 | 182,1 | 305,7 | 427,4 | 572,1 |
| 48 | 192,7 | 309,0 | 422,9 | 577,3 |
| 64 | 182,2 | 296,5 | 415,5 | 568,9 |
| 96 | 181,7 | 372,9 | 435,6 | 622,5 |
| 128 | 182,6 | 350,8 | 437,5 | 616,6 |

**Escritura**

| N | 1 réplica | 3 réplicas | 2 réplicas (9 dic.) |
| ---: | ---: | ---: | ---: |
| 1 | 35,1 | 27,7 | 32,3 |
| 2 | 81,0 | 53,2 | 61,4 |
| 4 | 101,1 | 68,7 | 152,3 |
| 8 | 102,1 | 111,9 | 253,6 |
| 16 | 120,2 | 159,4 | 261,9 |
| 32 | 120,4 | 159,7 | 255,1 |
| 48 | 112,6 | 168,3 | 308,6 |
| 64 | 115,2 | 220,6 | 309,3 |
| 96 | 111,4 | 188,4 | 270,1 |
| 128 | 100,1 | 202,2 | 281,5 |

**0 errores en todos los escalones** de todas las series.

> Las columnas «9 dic.» se midieron **antes de los cambios del clúster** (ver § 7) y no se comparan directamente con las del 11 de diciembre. La escritura con 2 réplicas no se repitió el 11 de diciembre por falta de tiempo.

### 4.2. Parámetros USL

| Serie | Día | σ | κ | N\* | X_max (modelo) | Máx. medido | R² sobre X(N) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lectura · 1 réplica | 11 dic. | 0,52 | 0,00021 | 47 | 185 | 193 | 0,44 |
| Lectura · 2 réplicas (control) | 11 dic. | 0,18 | < 0 | sin máximo | — | 373 | 0,76 |
| Lectura · 3 réplicas | 11 dic. | 0,11 | 0,00012 | 85 | 439 | 438 | 0,70 |
| Escritura · 1 réplica | 11 dic. | 0,24 | 0,00078 | 31 | 121 | 120 | 0,82 |
| Escritura · 3 réplicas | 11 dic. | 0,13 | < 0 | sin máximo | — | 221 | 0,96 |
| Lectura · 2 réplicas | 9 dic. | 0,08 | 0,00009 | 102 | 617 | 623 | 0,92 |
| Escritura · 2 réplicas | 9 dic. | 0,08 | 0,00024 | 62 | 296 | 309 | 0,86 |

- **«Sin máximo» (κ < 0):** el rendimiento no llega a bajar en el rango medido. Se usa el máximo medido.
- **Lectura con 1 réplica (R² = 0,44):** el rendimiento pasa de golpe de 100 a 182 ops/s en N = 2 y se queda plano. La curva del USL es más suave que ese "escalón", por eso el ajuste es pobre: la saturación es prácticamente inmediata.

### 4.3. Uso de CPU durante la lectura con 2 réplicas (11 dic., N ≈ 64)

Registro con `kubectl top` (archivo `results/usl/top-r2-control.log`):

| Pod / nodo | CPU |
| :--- | ---: |
| API, réplica 1 (nodo 2) | **1 024m** |
| API, réplica 2 (nodo 3) | **1 120m** |
| MySQL (`mysql-0`) | 199m |
| Nodo 2 | 64 % |
| Nodo 3 | 59 % |
| Nodo 1 (MinIO) | 29 % |
| Nodo 4 | 2 % |
| Nodo 5 (k6 y monitorización) | 18 % |

## 5. Análisis

### 5.1. Cuello de botella: un núcleo por réplica

Cada réplica de la API se queda en **~1 000m (1 núcleo)** mientras sus nodos, de 2 núcleos, tienen CPU libre (~60 %). No hay límite de CPU en Kubernetes: la causa es que **cada pod ejecuta un único proceso de Python** (`uvicorn` sin varios *workers*, por decisión de diseño de la Pareja 2), y un proceso de Python solo puede usar **un núcleo a la vez** por el **GIL** (*Global Interpreter Lock*).

Esto explica la forma de las curvas:
- **Con 1 réplica**, el núcleo se satura **con solo 2 usuarios**: lectura plana en ~185 ops/s y σ = 0,52 (la mitad del trabajo hace cola).
- **A partir de 16-32 usuarios**, más carga no aumenta el rendimiento: las peticiones esperan en la cola del proceso. La latencia crece proporcionalmente; por ejemplo, con 1 réplica y 128 usuarios, 128 / 182,6 ≈ 0,70 s por petición (ley de Little), coherente con un p95 de 843 ms.

### 5.2. Aportación de cada réplica (11 de diciembre)

| Réplicas | Lectura, máx. | Escritura, máx. |
| :--- | ---: | ---: |
| 1 | ~185 ops/s | ~120 ops/s |
| 2 | ~373 ops/s (**×2,0**) | — |
| 3 | ~438 ops/s (**×1,2** respecto a 2) | ~221 ops/s (**×1,8** respecto a 1) |

- **De 1 a 2 réplicas**, la lectura **se duplica**: cada réplica añade un núcleo de trabajo.
- **De 2 a 3 réplicas**, solo **+17 %**: aparecen **rendimientos decrecientes**. La tercera réplica choca con recursos compartidos detrás de la API (MinIO, MySQL, red) y con nodos que ya alojan otros servicios.
- La carga **no se reparte entre todos los nodos**: con 2 réplicas en los nodos 2 y 3 (que también alojan MySQL), el nodo 4 estaba prácticamente ocioso (2 %).

### 5.3. Lectura frente a escritura

- **Escribir cuesta más que leer:** con 1 usuario, ~35 escrituras/s frente a ~60-100 lecturas/s. Cada escritura guarda el archivo en MinIO, calcula su SHA-256 y registra los metadatos en MySQL.
- **La escritura muestra la parte descendente del USL:** con 1 réplica alcanza su máximo (~120 ops/s) con 16-32 usuarios y **baja a ~100 ops/s con 128**; κ es casi 4 veces mayor que en lectura (0,00078 frente a 0,00021). Las escrituras simultáneas compiten por MySQL, que debe mantener la coherencia de la tabla.

### 5.4. Comparación con MinIO (pruebas `warp` de la Pareja 3)

| Prueba MinIO | σ | κ | N\* | X_max | R² sobre X(N) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **PUT 1 KiB** | 0,57 | 0,0030 | 12 | **221 obj/s** | **0,98** |
| GET 1 KiB | 0,85 | < 0 | — | — | 0,63 |
| GET 1 MiB | 0,79 | 0,0052 | 6 | 82 obj/s | 0,03 |
| PUT 1 MiB | 1,02 | < 0 | — | — | −0,06 |

- **Solo PUT 1 KiB se ajusta bien al USL.** Con archivos de 1 MiB el rendimiento es plano desde un solo usuario: el límite es el **ancho de banda** (red o disco), no la concurrencia, y el USL no lo describe.
- **MinIO PUT 1 KiB (~221 obj/s) coincide con la escritura de la API con 3 réplicas (~221 ops/s).** Con 3 réplicas, la API ya escribe tanto como MinIO por sí solo, por lo que **MinIO es probablemente el límite de la escritura** a partir de 3 réplicas.
- La comparación es **orientativa**: las pruebas usan herramientas distintas (warp y k6), otro día, mediciones más cortas (~17 s en warp) y otro rango de concurrencia (1-32 frente a 1-128).

### 5.5. Escalado vertical frente a horizontal (HPA)

- **Vertical** (más CPU por pod): **no mejora el rendimiento** con la configuración actual, porque un único proceso de Python no puede usar más de un núcleo. Solo sería útil si `uvicorn` se arrancara con varios procesos (`--workers N`).
- **Horizontal** (más réplicas, HPA): **sí mejora**, porque cada réplica añade un núcleo, aunque con rendimientos decrecientes a partir de 3 réplicas por los recursos compartidos (MinIO, MySQL).
- **Para un HPA por CPU:** la reserva actual (`requests: cpu 100m`) es muy inferior al consumo real con carga (~1 000m, un **1 000 %** de lo reservado). Conviene subirla a un valor realista (~500m-1 000m) para que el HPA escale de forma estable y el planificador reparta las réplicas en nodos con capacidad libre (por ejemplo, el nodo 4).

## 6. Disponibilidad ante fallos

Los experimentos de fallo los realizó la Pareja 1 el 9 de diciembre. Se midieron dos situaciones: la conmutación de la IP virtual de HAProxy/Keepalived y la caída de un nodo trabajador de k3s.

### 6.1. Conmutación de la IP virtual (Nodo 1 → Nodo 4)

Se detuvo HAProxy en el Nodo 1 mientras se enviaba carga al servicio. Keepalived detecta la caída y traslada la IP virtual (`192.168.120.160`) al Nodo 4.

| Test | Hora | Conmutación | Tiempo sin servicio | Peticiones perdidas |
| :--- | :--- | ---: | ---: | ---: |
| 1796840200 | 19:16:40 | 5,19 s | 3,79 s | 64 |
| 1796843487 | 20:11:27 | 6,30 s | 5,22 s | 43 |

- **Conmutación:** tiempo desde que se detiene HAProxy hasta que la IP virtual responde en el Nodo 4.
- **Tiempo sin servicio:** tiempo entre la primera y la última petición fallida; es lo que percibe el usuario.
- Se descartó un tercer test por un error en la medición.

El servicio queda sin respuesta entre **3,8 y 5,2 s** en cada conmutación. Como referencia, con una conmutación al mes la disponibilidad sería del **99,9998 %** (≈ 4,5 s sobre unos 2,6 millones de segundos).

### 6.2. Caída de un nodo trabajador

Se detuvo el agente de k3s en el Nodo 3 (`systemctl stop k3s-agent`) y se midió cuánto tarda Kubernetes en sustituir el pod de la API de ese nodo, con el valor por defecto de `tolerationSeconds` (300 s) y con un valor reducido (20 s).

| `tolerationSeconds` | Detección (NotReady) | Reubicación | Arranque del pod | Total |
| :--- | ---: | ---: | ---: | ---: |
| 300 (por defecto) | 44,1 s | 300,0 s | 7,8 s | **351,8 s** |
| 20 | 50,6 s | 19,1 s | 6,6 s | **76,3 s** |

- La reubicación coincide casi exactamente con `tolerationSeconds`, lo que confirma el mecanismo de Kubernetes.
- Reducir `tolerationSeconds` acorta la recuperación de unos 6 minutos a poco más de 1, pero tiene un coste: ante un corte de red breve, Kubernetes movería pods sin necesidad.
- Se descartó el test con `tolerationSeconds` 30 por resultados incoherentes.
- Detener `k3s-agent` simula la pérdida de comunicación del nodo con el clúster, pero los contenedores del nodo siguen en marcha. Por eso no se incluyen las peticiones perdidas en esta prueba.

### 6.3. Relación con la capacidad

La caída de un nodo no deja el servicio sin respuesta, porque las otras dos réplicas siguen atendiendo. Pero durante el tiempo de recuperación el sistema funciona **con 2 réplicas en lugar de 3**. Según las mediciones del 11 de diciembre (§ 5.2), el rendimiento máximo de lectura baja de **~438 ops/s** (3 réplicas) a **~373 ops/s** (2 réplicas), un **15 % menos**, durante unos 352 s (o 76 s con `tolerationSeconds` 20).

Se usan los máximos medidos porque el ajuste USL de la lectura con 2 réplicas no tiene máximo (κ < 0). Para la escritura no hay medición con 2 réplicas del mismo día, por lo que no se cuantifica su pérdida.

## 7. Incidencias

1. **Cambio de rendimiento del clúster entre el 9 y el 11 de diciembre.** La lectura con 2 réplicas bajó de ~620 ops/s (9 dic.) a ~370 ops/s (11 dic.) con las mismas pruebas. Entre ambas fechas el clúster se reinició y se desplegaron nuevos componentes (CronJobs de backup de MySQL y MinIO, `warp`, un segundo pod de MySQL). Por eso solo se comparan entre sí las medidas del mismo día, y se repitió la lectura con 2 réplicas como **control**.
2. **Caída del clúster el 9 de diciembre (~23:15).** El nodo 5 llegó al 90 % de RAM y los nodos 1 y 4 se reiniciaron. **No la causó el estudio USL:** la serie de escritura no llegó a subir ningún archivo (la limpieza posterior borró 0 archivos). La causa exacta no se ha determinado.
3. **Ejecución duplicada (11 dic.).** La serie de 1 réplica se lanzó dos veces por error. Ambas se detuvieron, se borraron sus resultados y se repitió una sola vez.
4. **Avisos de cardinalidad en la limpieza.** `limpiar-usl.js` generaba una métrica de k6 por cada URL borrada (hasta 800 000 series). No afecta a los resultados; se corrige etiquetando las peticiones con `name: 'DELETE /files/{id}'`.

## 8. Limitaciones

- **Una sola ejecución por escalón**: no hay repeticiones para estimar la variabilidad.
- **La escritura con 2 réplicas** solo se midió el 9 de diciembre.
- **El generador de carga (k6) se ejecuta en el nodo 5**, que también es el control-plane y aloja Prometheus y Grafana (uso de CPU del 10-18 % durante las pruebas).
- La comparación con MinIO es orientativa (ver § 5.4).

## 9. Conclusiones

1. **El cuello de botella principal es la CPU de cada réplica**: un proceso de Python por pod limita cada réplica a un núcleo, y se satura con muy pocos usuarios (2 en lectura con 1 réplica).
2. **Añadir réplicas funciona**: de 1 a 2 réplicas el rendimiento de lectura se duplica; de 2 a 3, mejora un 17 %, y la escritura con 3 réplicas iguala el máximo de MinIO, que pasa a ser el siguiente límite.
3. **La escritura escala peor que la lectura** y, pasado su óptimo, empeora con más carga (coherencia en MySQL).
4. **Con la configuración actual conviene escalar horizontalmente (HPA)** y ajustar la reserva de CPU; el escalado vertical requeriría arrancar varios *workers* por pod.
5. **Ante fallos, el servicio se recupera solo**: la caída de HAProxy deja el servicio sin respuesta entre 3,8 y 5,2 s, y la caída de un nodo trabajador no lo interrumpe, aunque durante la recuperación (≈ 352 s por defecto, ≈ 76 s con `tolerationSeconds` 20) la capacidad de lectura baja un 15 %.
6. El servicio **no produjo ningún error** en ninguna de las pruebas, incluso con 128 usuarios concurrentes: bajo saturación, se vuelve más lento, pero no falla.

## 10. Archivos

Todos en `04-pareja4-observability/sprint3/files/`:

| Archivo | Contenido |
| :--- | :--- |
| `usl.js` | Un escalón del estudio: N usuarios, lectura o escritura de 1 KB, sin pausas |
| `usl.sh` | Lanza todos los escalones (N = 1 … 128) y la limpieza |
| `limpiar-usl.js` | Borra los archivos de prueba `usl-*` de la API |
| `usl_ajuste.py` | Ajuste USL y generación del Excel con datos, parámetros y gráficas |
| `warp_a_json.py` | Convierte los resultados de `warp` (Pareja 3) al formato de `usl.js` |
| `results/usl/*.json` | Un resultado por escalón: `<modo>-r<réplicas>-n<NNN>.json` |
| `results/usl/top-*.log` | Registros de CPU y memoria (`kubectl top`) durante las pruebas |
| `results/usl/usl-resultados.xlsx` | Modelo USL de la API |
| `results/usl-minio/minio-usl.xlsx` | Modelo USL de MinIO |
