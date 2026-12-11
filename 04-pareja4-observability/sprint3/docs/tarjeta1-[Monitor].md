# TARJETA 1. Persistencia de Prometheus en el disco del Nodo 5

## Objetivo

Hacer que Prometheus conserve sus métricas aunque su pod se reinicie o
se recree, guardándolas en el disco de 40 GB del Nodo 5
(`/mnt/data/prometheus`). Hasta ahora Prometheus usaba un volumen
`EmptyDir`, de modo que cualquier reinicio borraba el histórico,
incluidas las mediciones de los experimentos del sprint. El espacio se
limita para compartir el disco con los backups de la Pareja 1, que
tienen una cuota de 25 GiB en `/mnt/data/prometheus/backups`.

Todos los comandos se ejecutan desde el Nodo 5 (máster), donde está
configurado `kubectl`.

Archivos de esta tarjeta (en `04-pareja4-observability/sprint3/files/`):

``` text
prometheus-pv.yaml   # StorageClass y PersistentVolume del Nodo 5
values.yaml          # valores de Helm de kube-prometheus-stack, con la persistencia
```

------------------------------------------------------------------------

## Tarea 1. Preparación del directorio en el Nodo 5

Se crea el directorio donde Prometheus guardará su base de datos de
series temporales (TSDB):

``` bash
sudo mkdir -p /mnt/data/prometheus/tsdb
sudo chown -R 1000:2000 /mnt/data/prometheus/tsdb
```

El chart `kube-prometheus-stack` ejecuta Prometheus con el usuario 1000
y el grupo 2000. Sin este cambio de propietario, el pod no podría
escribir en el directorio y fallaría con `permission denied`.

------------------------------------------------------------------------

## Tarea 2. Creación del almacenamiento en Kubernetes

El aprovisionador `local-path` que trae k3s guarda los volúmenes en
`/var/lib/rancher/k3s/storage`, es decir, en el disco del sistema. Para
usar el disco de datos del Nodo 5 se crea un volumen de forma manual.

Archivo `prometheus-pv.yaml`:

``` yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: prometheus-local
provisioner: kubernetes.io/no-provisioner
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Retain
---
apiVersion: v1
kind: PersistentVolume
metadata:
  name: prometheus-nodo5
spec:
  capacity:
    storage: 12Gi
  accessModes: [ReadWriteOnce]
  persistentVolumeReclaimPolicy: Retain
  storageClassName: prometheus-local
  local:
    path: /mnt/data/prometheus/tsdb
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values: [tgcimsi26t06-nodo5]
```

- **`StorageClass` sin aprovisionador** (`no-provisioner`): Kubernetes
  no crea volúmenes automáticamente; usa los que se definen a mano.
- **`WaitForFirstConsumer`**: el volumen se asigna cuando ya se sabe en
  qué nodo va el pod.
- **`Retain`**: si se borra el PVC, los datos del disco se conservan.
- **`nodeAffinity`**: el volumen solo existe en el Nodo 5, así que el
  pod que lo use siempre irá a ese nodo.

``` bash
kubectl apply -f prometheus-pv.yaml
kubectl get storageclass prometheus-local
kubectl get pv prometheus-nodo5
```

Hasta que Prometheus lo reclama, el PV aparece en estado `Available`.

#### Incidencia 1: `strict decoding error` al aplicar el archivo

**Problema.** El primer `kubectl apply` falló con:

``` text
The request is invalid: patch: Invalid value: "...": strict decoding error:
unknown field "provisioner", unknown field "reclaimPolicy", unknown field "volumeBindingMode"
```

**Causa.** Faltaba el separador `---` entre la `StorageClass` y el
`PersistentVolume`. Sin él, YAML trata el archivo como un único
documento: las claves repetidas (`apiVersion`, `kind`, `metadata`) del
segundo objeto sustituyen a las del primero, y el resultado es un
`PersistentVolume` con campos que no le corresponden.

**Solución.** Separar los dos objetos con `---` en una línea propia.
Kubernetes rechazó la petición entera, así que no llegó a cambiar nada
en el clúster.

------------------------------------------------------------------------

## Tarea 3. Configuración de Prometheus con Helm

Se añaden a `prometheus.prometheusSpec` del `values.yaml` la retención y
el volumen persistente, dentro del bloque que ya existía (al mismo nivel
que `nodeSelector`):

``` yaml
prometheus:
  prometheusSpec:
    nodeSelector:
      role.obs: "true"
    serviceMonitorSelectorNilUsesHelmValues: false
    ruleSelectorNilUsesHelmValues: false
    retention: 15d
    retentionSize: "10GB"
    storageSpec:
      volumeClaimTemplate:
        spec:
          storageClassName: prometheus-local
          accessModes: [ReadWriteOnce]
          resources:
            requests:
              storage: 12Gi
```

- **`retention: 15d`**: cubre todo el proyecto, hasta la entrega.
- **`retentionSize: "10GB"`**: límite real de espacio. Cuando se supera,
  Prometheus borra los bloques más antiguos. Deja sitio a los backups de
  la Pareja 1 en el mismo disco.

### 3.1. Dimensionamiento

El espacio se estimó con:

``` text
almacenamiento ≈ muestras/s × segundos de retención × 1,5–2 bytes por muestra
```

Para un clúster de 5 nodos (entre 50.000 y 100.000 series activas,
recogidas cada 30 s) son de 3,7 a 6,5 GB para 15 días, por lo que 10 GB
son suficientes. Las cifras reales se pueden consultar con:

``` promql
prometheus_tsdb_head_series
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

### 3.2. Aplicar los cambios

Se consulta la versión del chart instalada para no actualizarlo sin
querer, se valida y se aplica:

``` bash
helm list -n monitoring
helm upgrade monitor prometheus-community/kube-prometheus-stack -n monitoring --version <VERSION_DEL_CHART> -f values.yaml --dry-run
helm upgrade monitor prometheus-community/kube-prometheus-stack -n monitoring --version <VERSION_DEL_CHART> -f values.yaml
```

#### Incidencia 2: `"helm upgrade" requires 2 arguments`

**Problema.** Al lanzar el comando partido en varias líneas con `\`, la
terminal solo recibió `helm upgrade`.

**Causa.** La barra `\` solo une líneas si es el último carácter de la
línea. Con un espacio detrás, o copiando solo la primera línea, cada
línea se ejecuta por separado.

**Solución.** Escribir el comando en una sola línea.

#### Incidencia 3: el operator deja de actualizar Prometheus

**Problema.** Tras el `helm upgrade`, Prometheus seguía usando
`EmptyDir`. Además, tampoco aparecían en `/targets` los ServiceMonitors
creados a partir de ese momento (por ejemplo, el de Blackbox Exporter,
Tarjeta 2). Los logs del operator mostraban:

``` bash
kubectl logs -n monitoring deploy/monitor-kube-prometheus-st-operator --since=20m | grep -iE "error|invalid"
```

``` text
level=error msg="Unhandled Error" err="sync \"monitoring/monitor-kube-prometheus-st-prometheus\" failed:
storage class \"prometheus-local\" does not exist"
```

**Causa.** El `values.yaml` hacía referencia a la `StorageClass`
`prometheus-local`, que todavía no se había creado (por la Incidencia 1).
El operator comprueba que exista antes de aplicar cualquier cambio, y
como fallaba, **dejaba de actualizar Prometheus por completo**, no solo
el almacenamiento.

**Solución.** Crear la `StorageClass` (Tarea 2) y reiniciar el operator
para que lo volviera a intentar sin esperar:

``` bash
kubectl rollout restart deploy/monitor-kube-prometheus-st-operator -n monitoring
```

------------------------------------------------------------------------

## Tarea 4. Comprobación de la persistencia

``` bash
kubectl get pods -n monitoring -o wide -w
kubectl get pvc -n monitoring
kubectl get pv prometheus-nodo5
```

- El pod `prometheus-monitor-kube-prometheus-st-prometheus-0` se recrea
  en `tgcimsi26t06-nodo5`, en estado `2/2 Running`.
- El PVC de Prometheus y el PV `prometheus-nodo5` pasan a **`Bound`**.
- Los logs del operator ya no muestran errores de sincronización.

<!-- 📷 CAPTURA: salida de `kubectl get pvc -n monitoring` y `kubectl get pv prometheus-nodo5` en estado Bound -->
<!-- Imagen pendiente: ![Volumen de Prometheus en estado Bound](imgs/t1-prometheus-pvc-bound.png) -->

> Al recrearse el pod, Prometheus perdió el histórico que tenía en
> `EmptyDir`. A partir de este cambio, el histórico se conserva entre
> reinicios. Gracias a ello, las métricas de los experimentos de fallo
> del 9 de diciembre se pudieron consultar dos días después.

**Comprobación:** el PVC está en `Bound` sobre `prometheus-nodo5`, los
datos se guardan en `/mnt/data/prometheus/tsdb` y el histórico se
conserva tras reiniciar el pod de Prometheus.
