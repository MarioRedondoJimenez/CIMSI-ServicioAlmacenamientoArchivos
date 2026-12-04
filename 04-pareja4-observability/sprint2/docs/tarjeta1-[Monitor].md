# TARJETA 1. Recogida de métricas de nodos, API, MinIO y discos

## Objetivo

Completar la recogida de métricas de Prometheus para que cubra todos los
componentes del servicio: los 5 nodos, el clúster k3s, la API FastAPI,
MinIO y los discos de datos `/mnt/data/*`. Además, se reubica todo el
stack de monitorización en el Nodo 5, que es el nodo con el rol `obs`
según la documentación de la Pareja 1.

Todos los comandos se ejecutan desde el Nodo 5 (máster), que es donde
está configurado `kubectl`.

Archivos de esta tarjeta (en `04-pareja4-observability/sprint2/archivos/`):

``` text
values.yaml                 # configuración de Helm del stack de monitorización
api-servicemonitor.yaml     # recogida de /metrics de la API
minio-servicemonitor.yaml   # recogida de las métricas de MinIO
```

------------------------------------------------------------------------

## Tarea 1. Reubicación del stack de monitorización en el Nodo 5

### 1.1. Comprobar en qué nodo está cada componente

``` bash
kubectl get pods -n monitoring -o wide
```

Con la instalación del Sprint 1 (sin valores propios), los componentes
quedaron repartidos por el clúster:

``` text
NAME                                                     READY   STATUS    NODE
alertmanager-monitor-kube-prometheus-st-alertmanager-0   2/2     Running   tgcimsi26t06-nodo4
monitor-grafana-58f4477c8c-nbvvz                         3/3     Running   tgcimsi26t06-nodo5
monitor-kube-prometheus-st-operator-6c97798cf8-zcksc     1/1     Running   tgcimsi26t06-nodo3
monitor-kube-state-metrics-598bdc5d4b-t9lv6              1/1     Running   tgcimsi26t06-nodo5
monitor-prometheus-node-exporter-55f52                   1/1     Running   tgcimsi26t06-nodo5
monitor-prometheus-node-exporter-89dhj                   1/1     Running   tgcimsi26t06-nodo3
monitor-prometheus-node-exporter-grgp8                   1/1     Running   tgcimsi26t06-nodo1
monitor-prometheus-node-exporter-m99ms                   1/1     Running   tgcimsi26t06-nodo2
monitor-prometheus-node-exporter-snw7z                   1/1     Running   tgcimsi26t06-nodo4
prometheus-monitor-kube-prometheus-st-prometheus-0       2/2     Running   tgcimsi26t06-nodo1
```

- Hay un Node Exporter en cada nodo, como debe ser: es un DaemonSet que
  mide el hardware de su propio nodo.
- Grafana y kube-state-metrics estaban en el Nodo 5 por casualidad, ya
  que nada los fijaba a ese nodo.
- **Prometheus (nodo 1), Alertmanager (nodo 4) y el operator (nodo 3)
  había que moverlos.**

### 1.2. Crear el archivo de valores de Helm

Un chart de Helm se compone de plantillas de manifiestos y de unos
valores por defecto. El archivo `values.yaml` recoge solo lo que se
quiere cambiar respecto a esos valores por defecto. Así la configuración
queda como código en el repositorio y se puede reproducir con un solo
comando.

``` yaml
prometheus:
  prometheusSpec:
    nodeSelector:
      role.obs: "true"
    serviceMonitorSelectorNilUsesHelmValues: false
    ruleSelectorNilUsesHelmValues: false

alertmanager:
  alertmanagerSpec:
    nodeSelector:
      role.obs: "true"

grafana:
  nodeSelector:
    role.obs: "true"

kube-state-metrics:
  nodeSelector:
    role.obs: "true"

prometheusOperator:
  nodeSelector:
    role.obs: "true"


kubeControllerManager:
  enabled: false
kubeScheduler:
  enabled: false
kubeProxy:
  enabled: false
kubeEtcd:
  enabled: false
```

Se desactivan `kube-controller-manager`, `kube-scheduler`, `kube-proxy`
y `etcd` porque k3s los ejecuta embebidos en un único proceso que solo
escucha en localhost, y etcd no existe (k3s usa SQLite por defecto). Sin
desactivarlos, aparecerían como objetivos caídos en Prometheus y
generarían alertas `TargetDown` permanentes.

### 1.3. Aplicar los valores con Helm

Primero se consulta la versión del chart instalada, para no
actualizarlo sin querer:

``` bash
helm list -n monitoring
```

Se valida el archivo sin aplicar ningún cambio:

``` bash
helm upgrade monitor prometheus-community/kube-prometheus-stack \
  -n monitoring --version <VERSION_DEL_CHART> -f values.yaml --dry-run
```

Y, si no hay errores, se aplica:

``` bash
helm upgrade monitor prometheus-community/kube-prometheus-stack \
  -n monitoring --version <VERSION_DEL_CHART> -f values.yaml
```

#### Incidencia 1: Prometheus se queda en estado `Pending`

**Problema.** Tras el `helm upgrade`, el `port-forward` de Prometheus
falló:

``` bash
kubectl port-forward --address <IP_TAILSCALE_DEL_MASTER> \
  -n monitoring svc/monitor-kube-prometheus-st-prometheus 9090:9090
```

``` text
error: unable to forward port because pod is not running. Current status=Pending
```

Se revisaron los eventos del pod:

``` bash
kubectl describe pod prometheus-monitor-kube-prometheus-st-prometheus-0 -n monitoring | tail -20
```

``` text
Node-Selectors:  kubernetes.io/os=linux
                 role/obs=true
Events:
  Warning  FailedScheduling  default-scheduler  0/5 nodes are available:
           5 node(s) didn't match Pod's node affinity/selector.
```

**Causa.** El primer `values.yaml` usaba la etiqueta `role/obs=true` (con
barra), pero nodo tenía esa etiqueta, así que el planificador no encontraba 
dónde colocar el pod. Al consultar las etiquetas reales del Nodo 5:

``` bash
kubectl get node tgcimsi26t06-nodo5 --show-labels | tr ',' '\n' | grep -i role
```

``` text
node-role.kubernetes.io/control-plane=true
role.obs=true
```

La Pareja 1 etiquetó los nodos con **punto** (`role.obs`), no con barra.
Para Kubernetes son claves distintas.

**Solución.** Se adaptó el `values.yaml` a la etiqueta real, en lugar de
cambiar la etiqueta del nodo, por si otras parejas ya dependían de ella:

``` bash
sed -i 's#role/obs#role.obs#g' values.yaml
grep -n "role" values.yaml
```

Y se volvió a aplicar el `helm upgrade`. Se avisó a la Pareja 1 de la
discrepancia entre `CONTRATO.md` (`role/obs`) y el clúster (`role.obs`).

**Comprobación:**

``` bash
kubectl get pods -n monitoring -o wide -w
```

Prometheus, Alertmanager, el operator, Grafana y kube-state-metrics
pasaron a `Running` en `tgcimsi26t06-nodo5`, y siguen funcionando los 5
Node Exporter.

### 1.4. Dimensionamiento del almacenamiento de Prometheus

Se estimó el espacio necesario con la fórmula:

``` text
almacenamiento ≈ muestras/s × segundos de retención × 1,5–2 bytes por muestra
```

Para un clúster de 5 nodos con `kube-prometheus-stack` (entre 50.000 y
100.000 series activas, recogidas cada 30 s), el resultado es de 2,5 a
4,3 GB para 10 días de retención, y de 3,7 a 6,5 GB para 15 días. Las
cifras reales se obtienen con:

``` promql
prometheus_tsdb_head_series
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Grafana solo guarda una base de datos SQLite de pocos MB.

> Pendiente: en el `describe` del pod se ve que el volumen de datos de
> Prometheus es `EmptyDir`, es decir, se pierde si el pod se reinicia.
> Para el Sprint 3 se configurará la persistencia sobre el disco de 40
> GB del Nodo 5 (`/mnt/data/prometheus`).

### 1.5. Comprobar los objetivos de monitorización

En `http://<IP_TAILSCALE_DEL_MASTER>:9090/targets` y en **Graph**:

``` promql
count by (job) (up)
up == 0
count(up{job="node-exporter"} == 1)
```

**Comprobación:** `up == 0` no devuelve ningún objetivo y hay 5 Node
Exporter activos.

------------------------------------------------------------------------

## Tarea 2. Recogida de métricas de la API FastAPI

La API expone en `GET /metrics` las métricas en formato Prometheus
mediante la librería `prometheus-fastapi-instrumentator`: peticiones por
ruta, método y código, latencias y tamaños. Prometheus Operator recoge
estas métricas a través de un objeto `ServiceMonitor`, que indica qué
Service hay que consultar, en qué puerto y en qué ruta.

### 2.1. Identificar el Service desplegado

#### Incidencia 2: dos definiciones distintas del Service de la API

**Problema.** En el repositorio había dos versiones de los manifiestos
de la API con nombres distintos: `api-svc`, con etiqueta
`app.kubernetes.io/name: api`, en la carpeta de la Pareja 2, y
`file-storage-api` en `src/k8s/`. No se sabía cuál estaba desplegada, y
el `ServiceMonitor` tiene que coincidir exactamente con las etiquetas del
Service.

**Solución.** Se consultó directamente el clúster:

``` bash
kubectl get svc -n core --show-labels
kubectl get pods -n core -o wide
```

Se anotaron el nombre del Service, su etiqueta
`app.kubernetes.io/name` y el nombre del puerto (`http`, que apunta al
8000 del contenedor).

### 2.2. Comprobar que `/metrics` responde

``` bash
curl -s http://192.168.120.145:30080/metrics | grep -E "^http_request" | head
```

Deben aparecer líneas `http_requests_total{handler=...,method=...,status=...}`.
Si la salida es vacía, hay que generar antes algo de tráfico
(`curl .../files`).

### 2.3. Crear el ServiceMonitor

Archivo `api-servicemonitor.yaml`:

``` yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: api
  namespace: monitoring
  labels:
    release: monitor
spec:
  namespaceSelector:
    matchNames: [core]
  selector:
    matchLabels:
      app.kubernetes.io/name: file-storage-api
  endpoints:
    - port: http
      path: /metrics
      interval: 15s
```

``` bash
kubectl apply -f api-servicemonitor.yaml
kubectl get servicemonitor -n monitoring
```

### 2.4. Comprobar en Prometheus

``` promql
up{namespace="core"}
sum by (handler, status) (rate(http_requests_total[1m]))
histogram_quantile(0.95, sum by (le, handler) (rate(http_request_duration_seconds_bucket[5m])))
```

**Comprobación:** en `/targets` aparece `serviceMonitor/monitoring/api/0`
con las **3 réplicas de la API en verde**.

------------------------------------------------------------------------

## Tarea 3. Recogida de métricas de MinIO

MinIO expone sus métricas en `/minio/v2/metrics/...` por el mismo puerto
de la API S3 (`9000`, puerto `api` del Service `minio-svc`), pero exige
un token de autenticación.

### 3.1. Etiquetar el Service de MinIO

El Service `minio-svc` de la Pareja 3 no tenía etiquetas en `metadata`,
y un ServiceMonitor selecciona los Services por etiqueta:

``` bash
kubectl label svc minio-svc -n storage app=minio
kubectl get svc minio-svc -n storage --show-labels
```

Se pidió a la Pareja 3 que añadiera `labels: {app: minio}` en su
`minio-service.yaml`, para que la etiqueta no se pierda al volver a
aplicarlo.

### 3.2. Generar el token de Prometheus

El primer intento ejecutaba el cliente `mc` dentro del pod de MinIO
mediante una shell:

``` bash
kubectl exec -n storage deploy/minio-deployment -- sh -c '
  mc alias set local http://localhost:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null &&
  mc admin prometheus generate local'
```

#### Incidencia 3: error de CPU `x86-64-v2` en el pod de MinIO

**Problema.**

``` text
Fatal glibc error: CPU does not support x86-64-v2
command terminated with exit code 127
```

**Causa.** Las utilidades de la imagen de MinIO (incluido `sh`) están
compiladas para CPUs `x86-64-v2`, que las máquinas virtuales del
Proxmox no soportan. La Pareja 3 ya se encontró con este problema al
arrancar MinIO y lo resolvió llamando directamente al binario
`/usr/bin/minio`. Los binarios de `minio` y `mc` sí funcionan, porque no
dependen de esa librería.

**Solución.** Se llamó a `mc` directamente, sin shell. Como sin shell no
se pueden leer las variables de entorno del pod, las credenciales se
obtuvieron del Secret desde el Nodo 5:

``` bash
U=$(kubectl get secret minio-root-credentials -n storage -o jsonpath='{.data.MINIO_ROOT_USER}' | base64 -d)
P=$(kubectl get secret minio-root-credentials -n storage -o jsonpath='{.data.MINIO_ROOT_PASSWORD}' | base64 -d)

kubectl exec -n storage deploy/minio-deployment -- \
  /usr/bin/mc --config-dir /tmp/.mc alias set local http://localhost:9000 "$U" "$P"

kubectl exec -n storage deploy/minio-deployment -- \
  /usr/bin/mc --config-dir /tmp/.mc admin prometheus generate local

unset U P
```

La salida incluye una línea `bearer_token: ...`. El token se guardó en
un Secret del namespace `monitoring`, sin escribirlo en ningún archivo:

``` bash
read -r -s -p "Token de MinIO: " TOKEN; echo
kubectl create secret generic minio-prometheus-token -n monitoring --from-literal=token="$TOKEN"
unset TOKEN
```

### 3.3. Comprobar el acceso desde el namespace `monitoring`

Antes de crear el ServiceMonitor, se lanzó un pod temporal en
`monitoring` para comprobar a la vez el token, el DNS interno y que
ninguna `NetworkPolicy` bloquea el tráfico:

``` bash
TOKEN=$(kubectl get secret minio-prometheus-token -n monitoring -o jsonpath='{.data.token}' | base64 -d)
kubectl run curl-test -n monitoring --rm -it --restart=Never --image=curlimages/curl -- \
  curl -s -H "Authorization: Bearer $TOKEN" \
  http://minio-svc.storage.svc.cluster.local:9000/minio/v2/metrics/cluster | head
```

``` text
# HELP minio_audit_failed_messages Total number of messages that failed to send since start
# TYPE minio_audit_failed_messages counter
minio_audit_failed_messages{server="127.0.0.1:9000",target_id="sys_console_0"} 0
...
```

**Comprobación:** MinIO devuelve métricas (no un `403`) y el tráfico de
`monitoring` a `storage` está permitido.

> Cuando la Pareja 3 aplique las `NetworkPolicy` de este sprint, tendrá
> que permitir el puerto 9000 desde el namespace `monitoring`. Si no, se
> cortará la recogida de métricas.

### 3.4. Crear el ServiceMonitor

Archivo `minio-servicemonitor.yaml`:

``` yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: minio
  namespace: monitoring
  labels:
    release: monitor
spec:
  namespaceSelector:
    matchNames: [storage]
  selector:
    matchLabels:
      app: minio
  endpoints:
    - port: api
      path: /minio/v2/metrics/cluster
      interval: 30s
      authorization:
        type: Bearer
        credentials:
          name: minio-prometheus-token
          key: token
    - port: api
      path: /minio/v2/metrics/node
      interval: 30s
      authorization:
        type: Bearer
        credentials:
          name: minio-prometheus-token
          key: token
    - port: api
      path: /minio/v2/metrics/bucket
      interval: 30s
      authorization:
        type: Bearer
        credentials:
          name: minio-prometheus-token
          key: token
```

``` bash
kubectl apply -f minio-servicemonitor.yaml
```

#### Incidencia 4: la métrica del bucket `files` no devuelve datos

**Problema.** La consulta
`minio_bucket_usage_object_total{bucket="files"}` no devolvía ningún
dato.

**Causa.** En las versiones recientes de MinIO, las métricas por bucket
ya no se publican en `/minio/v2/metrics/cluster`, sino en una ruta
propia, `/minio/v2/metrics/bucket`, y el ServiceMonitor inicial solo
incluía `cluster` y `node`. Además, MinIO calcula el uso de los buckets
mediante un proceso periódico (*scanner*), por lo que la métrica tarda
unos minutos en aparecer y no aparece si el bucket está vacío.

**Solución.** Se añadió el tercer endpoint (`/minio/v2/metrics/bucket`)
al ServiceMonitor. Para ver qué métricas de MinIO están disponibles:

``` promql
count by (__name__) ({__name__=~"minio_(bucket|cluster_usage).*"})
```

**Comprobación:** en `/targets` aparecen en verde los endpoints de
`serviceMonitor/monitoring/minio`, y en **Graph**:

``` promql
minio_cluster_capacity_usable_free_bytes
minio_bucket_usage_object_total{bucket="files"}
sum by (api) (rate(minio_s3_requests_total[5m]))
```

------------------------------------------------------------------------

## Tarea 4. Métricas de los discos de datos `/mnt/data/*`

Node Exporter ya mide todos los sistemas de archivos de cada nodo. Solo
hay que comprobar que aparecen los 7 discos de datos documentados por la
Pareja 1:

| Nodo | Montaje | Disco | Tamaño |
| :--- | :--- | :--- | :--- |
| 1, 2, 3, 4 | `/mnt/data/minio` | `sdb` | 20 GB |
| 2, 3 | `/mnt/data/mysql` | `sdc` | 20 GB |
| 5 | `/mnt/data/prometheus` | `sdb` | 40 GB |

### 4.1. Comprobar que aparecen los 7 discos

``` promql
node_filesystem_size_bytes{mountpoint=~"/mnt/data/.*"}
  * on(instance) group_left(nodename) node_uname_info
```

El `* on(instance) group_left(nodename) node_uname_info` añade el nombre
del nodo a cada resultado. Sin él, solo aparece la IP con el puerto
(`192.168.120.141:9100`).

### 4.2. Contrastar con el propio nodo

``` bash
ssh ubuntu@192.168.120.141 'df -h /mnt/data/minio && findmnt /mnt/data/minio'
```

#### Incidencia 5: el porcentaje de uso no coincide con `df`

**Problema.** Para `/dev/sdb` del nodo 1, la consulta de uso daba
**5,2 %**, mientras que `df` mostraba **1 %**:

``` promql
100 * (1 - node_filesystem_avail_bytes{mountpoint=~"/mnt/data/.*"}
          / node_filesystem_size_bytes{mountpoint=~"/mnt/data/.*"})
```

**Causa.** ext4 reserva por defecto el **5 %** del disco para el usuario
root. La métrica `avail` excluye ese espacio reservado, así que la
fórmula lo cuenta como usado (5 % reservado + 0,2 % de datos reales).
`df` calcula `usado / (usado + disponible)` y deja la reserva fuera.

**Solución.** Para los paneles se usa la fórmula equivalente a `df`,
combinando `free` (incluye la reserva) y `avail` (no la incluye):

``` promql
100 * (node_filesystem_size_bytes{mountpoint=~"/mnt/data/.*"} - node_filesystem_free_bytes{mountpoint=~"/mnt/data/.*"})
    / (node_filesystem_size_bytes{mountpoint=~"/mnt/data/.*"} - node_filesystem_free_bytes{mountpoint=~"/mnt/data/.*"}
       + node_filesystem_avail_bytes{mountpoint=~"/mnt/data/.*"})
```

### 4.3. Consultas de actividad de los discos

``` promql
node_filesystem_avail_bytes{mountpoint=~"/mnt/data/.*"}
rate(node_disk_read_bytes_total{device=~"sdb|sdc"}[5m])
rate(node_disk_written_bytes_total{device=~"sdb|sdc"}[5m])
rate(node_disk_io_time_seconds_total{device=~"sdb|sdc"}[5m])
```

La última consulta indica la fracción del tiempo en que el disco está
ocupado (1 = 100 %). Como los discos son HDD, durante las pruebas de
carga sirve para detectar si el almacenamiento es el cuello de botella.

**Comprobación:** aparecen los 7 discos con su tamaño correcto, y el
porcentaje de uso coincide con `df`.
