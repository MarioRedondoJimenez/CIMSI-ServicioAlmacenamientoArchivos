# TARJETA 2. Cuadro de mandos del servicio en Grafana

## Objetivo

Construir en Grafana un cuadro de mandos que muestre en tiempo real el
estado de todo el servicio de almacenamiento: hardware de los nodos,
clúster k3s, discos `/mnt/data/*`, API FastAPI y MinIO. El dashboard se
define como código y se carga automáticamente, de modo que queda
versionado en el repositorio y sobrevive a los reinicios de Grafana.

Este dashboard usa las métricas que se empezaron a recoger en la
Tarjeta 1.

Archivo de esta tarjeta (en `04-pareja4-observability/sprint2/archivos/`):

``` text
cimsi-dashboard-configmap.yaml
```

------------------------------------------------------------------------

## Tarea 1. Diseño del dashboard

El dashboard tiene el identificador (`uid`) `cimsi-overview`, se
actualiza cada 10 segundos y muestra por defecto la última hora. Está
organizado en secciones:

| Sección | Paneles | Origen de las métricas |
| :--- | :--- | :--- |
| **Resumen** | Nodos Ready, réplicas de la API activas, estado de MinIO, peticiones/s, % de errores 5xx, reinicios en la última hora | kube-state-metrics, API, MinIO |
| **Alertas activas** | Número de alertas disparadas y tabla de alertas (ver Tarjeta 3) | Prometheus (`ALERTS`) |
| **Nodos** | CPU, RAM y red (recibido y enviado) de cada nodo | Node Exporter |
| **Almacenamiento `/mnt/data`** | % de uso de cada disco de datos, espacio libre, ocupación de I/O, lectura y escritura | Node Exporter |
| **Clúster k3s** | Pods por fase, reinicios por pod en 24 h, pods no listos, CPU y memoria por pod en `core` y `storage` | kube-state-metrics, cAdvisor |
| **API FastAPI** | Peticiones/s por ruta y por código, latencia p50/p95/p99, tráfico de subida y descarga | `/metrics` de la API |
| **MinIO** | % de capacidad usada, objetos y tamaño del bucket `files`, errores S3, peticiones S3 por operación, tráfico S3 | `/minio/v2/metrics/*` |

<!-- 📷 CAPTURA: vista general del dashboard con las secciones Resumen y Alertas activas -->
![Vista general del dashboard](img/tarjeta2-dashboard-general.png)

### 1.1. Criterios de diseño

- **Nombres de nodo en lugar de IPs.** Las métricas de Node Exporter se
  combinan con `node_uname_info` para mostrar `tgcimsi26t06-nodoX` en las
  leyendas:

  ``` promql
  100 * (1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])))
    * on(instance) group_left(nodename) node_uname_info
  ```

- **Uso de disco con el mismo cálculo que `df`**, para que los valores
  coincidan con lo que se ve en los nodos (ver la Incidencia 5 de la
  Tarjeta 1).

- **Latencia con el histograma de alta resolución.** La librería de la
  API publica dos histogramas. `http_request_duration_seconds` tiene solo
  tres intervalos (0,1 s, 0,5 s y 1 s) y da percentiles muy imprecisos,
  así que se usa `http_request_duration_highr_seconds`:

  ``` promql
  histogram_quantile(0.95, sum by (le) (rate(http_request_duration_highr_seconds_bucket{namespace="core"}[5m])))
  ```

- **Umbrales de color iguales a los de las alertas**: CPU 85 %, RAM 90 %,
  disco 80 % (naranja) y 90 % (rojo). Así, lo que se ve en el dashboard y
  lo que avisan las alertas es coherente.

### 1.2. Sección de nodos

<!-- 📷 CAPTURA: sección "Nodos" con CPU, RAM y red de los 5 nodos -->
![Sección de nodos](img/tarjeta2-dashboard-nodos.png)

### 1.3. Sección de almacenamiento

<!-- 📷 CAPTURA: sección "Almacenamiento /mnt/data" con las barras de uso de los 7 discos y la tabla de espacio libre -->
![Sección de almacenamiento](img/tarjeta2-dashboard-almacenamiento.png)

La ocupación de I/O (`node_disk_io_time_seconds_total`) indica la
fracción del tiempo que cada disco está ocupado. Al ser HDD, es el panel
que hay que mirar durante las pruebas de carga para detectar si el
almacenamiento limita el rendimiento.

### 1.4. Sección del clúster k3s

<!-- 📷 CAPTURA: sección "Clúster k3s" con pods por fase, reinicios y CPU/memoria por pod -->
![Sección del clúster k3s](img/tarjeta2-dashboard-k3s.png)

### 1.5. Sección de la API

<!-- 📷 CAPTURA: sección "API FastAPI" con peticiones/s y latencia (idealmente con tráfico generado) -->
![Sección de la API](img/tarjeta2-dashboard-api.png)

### 1.6. Sección de MinIO

<!-- 📷 CAPTURA: sección "MinIO" con capacidad, objetos del bucket files y peticiones S3 -->
![Sección de MinIO](img/tarjeta2-dashboard-minio.png)

------------------------------------------------------------------------

## Tarea 2. Carga del dashboard como código

En lugar de crear el dashboard a mano en la interfaz, se empaqueta su
JSON en un ConfigMap. kube-prometheus-stack instala junto a Grafana un
contenedor auxiliar (*sidecar*) que vigila los ConfigMaps con la
etiqueta `grafana_dashboard: "1"` y carga automáticamente los dashboards
que contienen.

``` yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cimsi-dashboard
  namespace: monitoring
  labels:
    grafana_dashboard: "1"
data:
  cimsi-dashboard.json: |
    {
      "uid": "cimsi-overview",
      "title": "CIMSI — Servicio de almacenamiento",
      ...
    }
```

Ventajas frente a crearlo desde la interfaz:

- **Sobrevive a los reinicios de Grafana**, aunque Grafana no tenga
  volumen persistente: el sidecar lo vuelve a cargar al arrancar.
- **Queda versionado en el repositorio** y se puede revisar en un Pull
  Request.
- **Se reproduce con un solo comando** en cualquier clúster con el mismo
  stack.

### 2.1. Aplicar el ConfigMap

``` bash
kubectl apply -f cimsi-dashboard-configmap.yaml
kubectl get configmap cimsi-dashboard -n monitoring --show-labels
```

En unos 30 segundos el dashboard aparece en **Dashboards** de Grafana.

### 2.2. Cambiar el nombre del dashboard

Para cambiar el título visible en Grafana se modificó el campo `"title"`
del JSON dentro del ConfigMap (el del dashboard, junto a `"uid"`, no los
de cada panel) y se volvió a aplicar:

``` bash
kubectl apply -f cimsi-dashboard-configmap.yaml
```

------------------------------------------------------------------------

## Tarea 3. Comprobación de los paneles

Se generó tráfico contra la API para que los paneles de peticiones y
latencia mostraran datos:

``` bash
for i in $(seq 50); do curl -s -o /dev/null http://192.168.120.145:30080/files; done
```

Y se revisó cada sección:

- **Resumen:** 5 nodos Ready, 3 réplicas de la API activas y MinIO
  en `OK`.
- **Almacenamiento:** aparecen los 7 discos de `/mnt/data/*` y el
  porcentaje de uso coincide con `df`.
- **MinIO:** los paneles del bucket `files` muestran datos gracias al
  endpoint `/minio/v2/metrics/bucket` (Incidencia 4 de la Tarjeta 1).

Además del dashboard de CIMSI, kube-prometheus-stack incluye dashboards
prediseñados que sirven para profundizar en un componente concreto, por
ejemplo *Node Exporter / Nodes* o *Kubernetes / Compute Resources /
Namespace (Pods)*.

**Comprobación:** el dashboard aparece en Grafana sin importarlo a mano,
todos los paneles muestran datos en tiempo real y se mantiene tras
reiniciar el pod de Grafana.
