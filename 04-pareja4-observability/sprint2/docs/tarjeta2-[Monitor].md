# TARJETA 2. Cuadro de mandos del servicio en Grafana

## Objetivo

Construir en Grafana un cuadro de mandos que muestre en tiempo real el
estado de todo el servicio de almacenamiento: hardware de los nodos,
clÃºster k3s, discos `/mnt/data/*`, API FastAPI y MinIO. El dashboard se
define como cÃ³digo y se carga automÃ¡ticamente, de modo que queda
versionado en el repositorio y sobrevive a los reinicios de Grafana.

Este dashboard usa las mÃ©tricas que se empezaron a recoger en la
Tarjeta 1.

Archivo de esta tarjeta (en `04-pareja4-observability/sprint2/archivos/`):

``` text
cimsi-dashboard-configmap.yaml
```

------------------------------------------------------------------------

## Tarea 1. DiseÃ±o del dashboard

El dashboard tiene el identificador (`uid`) `cimsi-overview`, se
actualiza cada 10 segundos y muestra por defecto la Ãºltima hora. EstÃ¡
organizado en secciones:

| SecciÃ³n | Paneles | Origen de las mÃ©tricas |
| :--- | :--- | :--- |
| **Resumen** | Nodos Ready, rÃ©plicas de la API activas, estado de MinIO, peticiones/s, % de errores 5xx, reinicios en la Ãºltima hora | kube-state-metrics, API, MinIO |
| **Alertas activas** | NÃºmero de alertas disparadas y tabla de alertas (ver Tarjeta 3) | Prometheus (`ALERTS`) |
| **Nodos** | CPU, RAM y red (recibido y enviado) de cada nodo | Node Exporter |
| **Almacenamiento `/mnt/data`** | % de uso de cada disco de datos, espacio libre, ocupaciÃ³n de I/O, lectura y escritura | Node Exporter |
| **ClÃºster k3s** | Pods por fase, reinicios por pod en 24 h, pods no listos, CPU y memoria por pod en `core` y `storage` | kube-state-metrics, cAdvisor |
| **API FastAPI** | Peticiones/s por ruta y por cÃ³digo, latencia p50/p95/p99, trÃ¡fico de subida y descarga | `/metrics` de la API |
| **MinIO** | % de capacidad usada, objetos y tamaÃ±o del bucket `files`, errores S3, peticiones S3 por operaciÃ³n, trÃ¡fico S3 | `/minio/v2/metrics/*` |

<!-- ðŸ“· CAPTURA: vista general del dashboard con las secciones Resumen y Alertas activas -->
![Vista general del dashboard](img/dashboard-general.png)

### 1.1. Criterios de diseÃ±o

- **Nombres de nodo en lugar de IPs.** Las mÃ©tricas de Node Exporter se
  combinan con `node_uname_info` para mostrar `tgcimsi26t06-nodoX` en las
  leyendas:

  ``` promql
  100 * (1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])))
    * on(instance) group_left(nodename) node_uname_info
  ```

- **Uso de disco con el mismo cÃ¡lculo que `df`**, para que los valores
  coincidan con lo que se ve en los nodos (ver la Incidencia 5 de la
  Tarjeta 1).

- **Latencia con el histograma de alta resoluciÃ³n.** La librerÃ­a de la
  API publica dos histogramas. `http_request_duration_seconds` tiene solo
  tres intervalos (0,1 s, 0,5 s y 1 s) y da percentiles muy imprecisos,
  asÃ­ que se usa `http_request_duration_highr_seconds`:

  ``` promql
  histogram_quantile(0.95, sum by (le) (rate(http_request_duration_highr_seconds_bucket{namespace="core"}[5m])))
  ```

- **Umbrales de color iguales a los de las alertas**: CPU 85 %, RAM 90 %,
  disco 80 % (naranja) y 90 % (rojo). AsÃ­, lo que se ve en el dashboard y
  lo que avisan las alertas es coherente.

### 1.2. SecciÃ³n de nodos

<!-- ðŸ“· CAPTURA: secciÃ³n "Nodos" con CPU, RAM y red de los 5 nodos -->
![SecciÃ³n de nodos](img/dashboard-nodos.png)

### 1.3. SecciÃ³n de almacenamiento

<!-- ðŸ“· CAPTURA: secciÃ³n "Almacenamiento /mnt/data" con las barras de uso de los 7 discos y la tabla de espacio libre -->
![SecciÃ³n de almacenamiento](img/dashboard-almacenamiento.png)

La ocupaciÃ³n de I/O (`node_disk_io_time_seconds_total`) indica la
fracciÃ³n del tiempo que cada disco estÃ¡ ocupado. Al ser HDD, es el panel
que hay que mirar durante las pruebas de carga para detectar si el
almacenamiento limita el rendimiento.

### 1.4. SecciÃ³n del clÃºster k3s

<!-- ðŸ“· CAPTURA: secciÃ³n "ClÃºster k3s" con pods por fase, reinicios y CPU/memoria por pod -->
![SecciÃ³n del clÃºster k3s](img/dashboard-k3s.png)

### 1.5. SecciÃ³n de la API

<!-- ðŸ“· CAPTURA: secciÃ³n "API FastAPI" con peticiones/s y latencia (idealmente con trÃ¡fico generado) -->
![SecciÃ³n de la API](img/dashboard-api.png)

### 1.6. SecciÃ³n de MinIO

<!-- ðŸ“· CAPTURA: secciÃ³n "MinIO" con capacidad, objetos del bucket files y peticiones S3 -->
![SecciÃ³n de MinIO](img/dashboard-minio.png)

------------------------------------------------------------------------

## Tarea 2. Carga del dashboard como cÃ³digo

En lugar de crear el dashboard a mano en la interfaz, se empaqueta su
JSON en un ConfigMap. kube-prometheus-stack instala junto a Grafana un
contenedor auxiliar (*sidecar*) que vigila los ConfigMaps con la
etiqueta `grafana_dashboard: "1"` y carga automÃ¡ticamente los dashboards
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
      "title": "CIMSI â€” Servicio de almacenamiento",
      ...
    }
```

Ventajas frente a crearlo desde la interfaz:

- **Sobrevive a los reinicios de Grafana**, aunque Grafana no tenga
  volumen persistente: el sidecar lo vuelve a cargar al arrancar.
- **Queda versionado en el repositorio** y se puede revisar en un Pull
  Request.
- **Se reproduce con un solo comando** en cualquier clÃºster con el mismo
  stack.

### 2.1. Aplicar el ConfigMap

``` bash
kubectl apply -f cimsi-dashboard-configmap.yaml
kubectl get configmap cimsi-dashboard -n monitoring --show-labels
```

En unos 30 segundos el dashboard aparece en **Dashboards** de Grafana.

### 2.2. Cambiar el nombre del dashboard

Para cambiar el tÃ­tulo visible en Grafana se modificÃ³ el campo `"title"`
del JSON dentro del ConfigMap (el del dashboard, junto a `"uid"`, no los
de cada panel) y se volviÃ³ a aplicar:

``` bash
kubectl apply -f cimsi-dashboard-configmap.yaml
```

------------------------------------------------------------------------

## Tarea 3. ComprobaciÃ³n de los paneles

Se generÃ³ trÃ¡fico contra la API para que los paneles de peticiones y
latencia mostraran datos:

``` bash
for i in $(seq 50); do curl -s -o /dev/null http://192.168.120.145:30080/files; done
```

Y se revisÃ³ cada secciÃ³n:

- **Resumen:** 5 nodos Ready, 3 rÃ©plicas de la API activas y MinIO
  en `OK`.
- **Almacenamiento:** aparecen los 7 discos de `/mnt/data/*` y el
  porcentaje de uso coincide con `df`.
- **MinIO:** los paneles del bucket `files` muestran datos gracias al
  endpoint `/minio/v2/metrics/bucket` (Incidencia 4 de la Tarjeta 1).

AdemÃ¡s del dashboard de CIMSI, kube-prometheus-stack incluye dashboards
prediseÃ±ados que sirven para profundizar en un componente concreto, por
ejemplo *Node Exporter / Nodes* o *Kubernetes / Compute Resources /
Namespace (Pods)*.

**ComprobaciÃ³n:** el dashboard aparece en Grafana sin importarlo a mano,
todos los paneles muestran datos en tiempo real y se mantiene tras
reiniciar el pod de Grafana.

