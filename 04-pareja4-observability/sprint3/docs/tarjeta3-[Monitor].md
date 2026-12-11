# TARJETA 3. Recuperación de la monitorización de MinIO

## Objetivo

Restablecer y completar la recogida de métricas de MinIO. Por un lado,
faltaba el endpoint de métricas por bucket, necesario para los paneles
del bucket `files`. Por otro, la `NetworkPolicy` aplicada por la Pareja
3 en el sprint anterior bloqueaba el acceso desde el namespace
`monitoring` y dejó caídos todos los objetivos de MinIO.

Archivos de esta tarjeta (en `04-pareja4-observability/sprint3/files/`):

``` text
minio-servicemonitor.yaml    # recogida de métricas de MinIO (3 endpoints)
minio-allow-monitoring.yaml  # NetworkPolicy que permite el acceso desde monitoring
```

------------------------------------------------------------------------

## Tarea 1. Endpoint de métricas por bucket

En `/targets` solo aparecían dos objetivos de MinIO:

``` text
serviceMonitor/monitoring/minio/0   → /minio/v2/metrics/cluster
serviceMonitor/monitoring/minio/1   → /minio/v2/metrics/node
```

En las versiones recientes de MinIO, las métricas de cada bucket
(número de objetos y tamaño) se publican en una ruta propia,
`/minio/v2/metrics/bucket`. Sin ella, la consulta
`minio_bucket_usage_object_total{bucket="files"}` no devolvía datos y
los paneles del bucket del dashboard estaban vacíos.

Se añadió el tercer endpoint al final de `minio-servicemonitor.yaml`,
con la misma autenticación que los otros dos:

``` yaml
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

------------------------------------------------------------------------

## Tarea 2. Diagnóstico de la caída de los objetivos de MinIO

#### Incidencia 1: los tres endpoints de MinIO en DOWN

**Problema.** Tras aplicar el ServiceMonitor, los tres objetivos de
MinIO (`minio/0`, `minio/1` y el nuevo `minio/2`) aparecían en DOWN con
el error:

``` text
Get "http://10.42.4.15:9000/minio/v2/metrics/bucket": dial tcp 10.42.4.15:9000: connect: connection refused
```

<!-- 📷 CAPTURA: /targets con minio/0, minio/1 y minio/2 en DOWN y el error "connection refused" -->
<!-- Imagen pendiente: ![Objetivos de MinIO caídos](imgs/t3-minio-targets-down.png) -->

Lo primero fue comprobar el estado de MinIO:

``` bash
kubectl get pods -n storage -o wide
kubectl describe pod minio-deployment-7fb4989d47-wcpvb -n storage | tail -20
```

``` text
NAME                                READY   STATUS    RESTARTS   AGE     NODE
minio-deployment-7fb4989d47-wcpvb   1/1     Running   0          5d23h   tgcimsi26t06-nodo1
```

MinIO funcionaba con normalidad (`1/1 Running`, sin reinicios y con
`Ready True`), así que el problema no estaba en el servicio, sino en el
camino entre Prometheus y MinIO.

**Causa.** La Pareja 3 había aplicado en el Sprint 2 la `NetworkPolicy`
`minio-allow-core-storage`, que solo admite tráfico hacia MinIO desde los
namespaces `core` y `storage`:

``` bash
kubectl get networkpolicy -n storage
```

``` text
NAME                       POD-SELECTOR   AGE
minio-allow-core-storage   app=minio      2d4h
```

Prometheus está en el namespace `monitoring`, así que quedaba fuera. En
k3s, las `NetworkPolicy` las aplica kube-router, que **rechaza**
activamente el tráfico bloqueado en lugar de descartarlo. Por eso el
error es `connection refused` y no un tiempo de espera agotado.

### 2.1. Por qué el fallo apareció dos días después

La política llevaba aplicada más de dos días y, hasta ese momento, los
objetivos de MinIO estaban activos. Prometheus mantiene abiertas las
conexiones con cada objetivo y las reutiliza (*keep-alive*), y kube-router
deja pasar el tráfico de las conexiones que ya existían antes de aplicar
la política. Prometheus siguió usando sus conexiones antiguas hasta que
su pod se recreó al configurar la persistencia (Tarjeta 1). Las
conexiones nuevas ya chocaron con la política.

> Un cambio de seguridad puede parecer inocuo durante días y fallar en
> el primer reinicio de los pods afectados.

------------------------------------------------------------------------

## Tarea 3. Acceso desde el namespace `monitoring`

Las `NetworkPolicy` se suman: si varias seleccionan el mismo pod, se
permite el tráfico que permita cualquiera de ellas. Por eso se creó una
política adicional, sin modificar la de la Pareja 3.

Archivo `minio-allow-monitoring.yaml`:

``` yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: minio-allow-monitoring
  namespace: storage
spec:
  podSelector:
    matchLabels:
      app: minio
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
      ports:
        - protocol: TCP
          port: 9000
```

``` bash
kubectl apply -f minio-allow-monitoring.yaml
kubectl get networkpolicy -n storage
```

Ahora aparecen las dos políticas: `minio-allow-core-storage` y
`minio-allow-monitoring`.

### 3.1. Comprobación del acceso

Se probó el acceso con un pod temporal en `monitoring`:

``` bash
kubectl run curl-test -n monitoring --rm -it --restart=Never --image=curlimages/curl -- \
  curl -s -o /dev/null -w "%{http_code}\n" http://minio-svc.storage.svc.cluster.local:9000/minio/health/live
```

#### Incidencia 2: el pod de prueba ya existía

**Problema.** El comando falló con
`Error from server (AlreadyExists): pods "curl-test" already exists`.

**Causa.** Una prueba anterior no había terminado y su pod seguía
creado.

**Solución.** Borrarlo antes de repetir la prueba:

``` bash
kubectl delete pod curl-test -n monitoring
```

#### Incidencia 3: la prueba devuelve `000`

**Problema.** Con la política ya aplicada, la prueba devolvió `000`, es
decir, no llegó a conectar.

**Causa.** kube-router tarda unos segundos en registrar un pod recién
creado en su lista de orígenes permitidos, y `curl` lanzaba la petición
nada más arrancar el pod. El resultado no era concluyente.

**Solución.** Usar como comprobación válida `/targets`, porque
Prometheus es un pod estable al que no le afecta ese retraso. Si se
quiere repetir la prueba con `curl`, hay que esperar unos segundos antes
de la petición:

``` bash
kubectl run curl-test -n monitoring --rm -it --restart=Never --image=curlimages/curl -- \
  sh -c 'sleep 8; curl -sS --max-time 5 -o /dev/null -w "%{http_code}\n" http://minio-svc.storage.svc.cluster.local:9000/minio/health/live'
```

**Comprobación:** en `/targets`, `minio/0`, `minio/1` y `minio/2`
aparecen activos, y la consulta

``` promql
minio_bucket_usage_object_total{bucket="files"}
```

devuelve datos, por lo que los paneles del bucket del dashboard muestran
información.

<!-- 📷 CAPTURA: /targets con los tres endpoints de MinIO activos tras aplicar minio-allow-monitoring -->
<!-- Imagen pendiente: ![Objetivos de MinIO activos](imgs/t3-minio-targets-up.png) -->

### 3.2. Coordinación con la Pareja 3

Se informó a la Pareja 3 de la política creada en su namespace y del
motivo, para que no la eliminen si modifican la suya. Si en el futuro
se aplica una `NetworkPolicy` restrictiva en `core`, habrá que hacer lo
mismo con la API (puerto 8000).
