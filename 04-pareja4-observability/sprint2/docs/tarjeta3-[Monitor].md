# TARJETA 3. Alertas de saturación y disponibilidad

## Objetivo

Definir alertas que avisen de forma visual de los problemas de capacidad
y disponibilidad del servicio: saturación de disco, CPU y RAM, reinicios
de contenedores, pods que no arrancan y caídas de la API o de MinIO. Las
alertas se consultan en Prometheus, en Alertmanager y en la sección
"Alertas activas" del dashboard de la Tarjeta 2.

Archivo de esta tarjeta (en `04-pareja4-observability/sprint2/archivos/`):

``` text
alertas.yaml   # PrometheusRule con las reglas de alerta
```

------------------------------------------------------------------------

## Tarea 1. Definición de las reglas de alerta

Las alertas se definen en un objeto `PrometheusRule`. Prometheus
Operator lo convierte en un archivo de reglas que Prometheus carga
automáticamente. Para que el Prometheus del *release* `monitor` lo
detecte, lleva la etiqueta `release: monitor`:

``` yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: alertas
  namespace: monitoring
  labels:
    release: monitor
spec:
  groups:
    - name: nodos
      rules: [...]
    - name: discos
      rules: [...]
    - name: k3s
      rules: [...]
    - name: servicios
      rules: [...]
```

### 1.1. Alertas definidas

| Grupo | Alerta | Condición | `for` | Gravedad |
| :--- | :--- | :--- | :--- | :--- |
| nodos | `NodoCPUAlta` | CPU > 85 % | 5 min | warning |
| nodos | `NodoRAMAlta` | RAM > 90 % | 5 min | warning |
| nodos | `NodoNoListo` | nodo fuera de Ready | 2 min | critical |
| discos | `DiscoDatosAviso` | disco de `/mnt/data` > 80 % | 5 min | warning |
| discos | `DiscoDatosCritico` | disco de `/mnt/data` > 90 % | 2 min | critical |
| discos | `DiscoSeLlenaraEn24h` | previsión de llenado en menos de 24 h | 30 min | warning |
| k3s | `ReiniciosContenedor` | más de 3 reinicios en 15 min | — | warning |
| k3s | `PodNoArranca` | pod en `Pending` o `Failed` | 5 min | warning |
| servicios | `APIReplicasCaidas` | menos de 3 réplicas de la API responden | 2 min | warning |
| servicios | `APIErrores5xx` | más del 5 % de respuestas 5xx | 5 min | critical |
| servicios | `MinIOCaido` | MinIO no responde | 2 min | critical |

Los umbrales coinciden con los colores del dashboard. El porcentaje de
disco usa el mismo cálculo que `df` (ver la Incidencia 5 de la
Tarjeta 1).

### 1.2. Ejemplos de reglas

CPU alta, con el nombre del nodo en la alerta:

``` yaml
- alert: NodoCPUAlta
  expr: |
    100 * (1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])))
      * on(instance) group_left(nodename) node_uname_info
    > 85
  for: 5m
  labels:
    severity: warning
    proyecto: cimsi
  annotations:
    summary: "CPU alta en {{ $labels.nodename }}"
    description: "El nodo {{ $labels.nodename }} lleva más de 5 min por encima del 85 % de CPU."
```

Réplicas de la API caídas. El `or vector(0)` hace que la alerta se
dispare también si no responde ninguna réplica, ya que sin él la suma no
devolvería ningún resultado:

``` yaml
- alert: APIReplicasCaidas
  expr: (sum(up{namespace="core"}) or vector(0)) < 3
  for: 2m
```

`PodNoArranca` detecta casos como el de la Incidencia 1 de la Tarjeta 1,
en la que Prometheus se quedó en `Pending` por un `nodeSelector`
incorrecto.

### 1.3. Aplicar las reglas

``` bash
kubectl apply -f alertas.yaml
kubectl get prometheusrule -n monitoring
```

**Comprobación:** en `http://<IP_TAILSCALE_DEL_MASTER>:9090/alerts`
aparecen los grupos `nodos`, `discos`, `k3s` y `servicios`.

<!-- 📷 CAPTURA: página Alerts de Prometheus con los cuatro grupos en estado Inactive -->
![Reglas de alerta cargadas en Prometheus](img/tarjeta3-prometheus-reglas.png)

------------------------------------------------------------------------

## Tarea 2. Visualización de las alertas en Grafana

Se añadió al dashboard de la Tarjeta 2 la sección **"Alertas activas"**,
basada en la métrica `ALERTS`, que Prometheus genera para cada alerta en
estado `pending` o `firing`:

``` promql
count(ALERTS{proyecto="cimsi", alertstate="firing"}) or vector(0)
ALERTS{proyecto="cimsi"}
```

- Un contador de alertas disparadas: verde con 0, rojo con 1 o más.
- Una tabla con la alerta, la gravedad (naranja para `warning`, rojo para
  `critical`), el estado (amarillo para `pending`, rojo para `firing`) y
  el nodo, disco o pod afectado.

Gracias al filtro `proyecto="cimsi"`, la tabla solo muestra las alertas
del proyecto, no las que trae el chart por defecto.

------------------------------------------------------------------------

## Tarea 3. Prueba de disparo de las alertas

Una alerta pasa por tres estados:

| Estado | Significado |
| :--- | :--- |
| **Inactive** | La condición no se cumple |
| **Pending** | La condición se cumple, pero aún no ha pasado el tiempo `for` |
| **Firing** | La condición se ha cumplido durante todo el `for`; la alerta se envía a Alertmanager |

Para comprobar que las reglas funcionan, se provocaron las condiciones a
propósito.

### 3.1. Disco lleno

Se usó el disco de 40 GB del Nodo 5 (`/mnt/data/prometheus`), que todavía
no usa ningún servicio. **No se hizo en los discos de MinIO ni de MySQL.**

``` bash
sudo fallocate -l 34G /mnt/data/prometheus/prueba-alerta.tmp   # ~85 % de uso
```

Al cabo de 5 minutos, `DiscoDatosAviso` pasó a `firing`. Después se borró
el archivo:

``` bash
sudo rm /mnt/data/prometheus/prueba-alerta.tmp
```

<!-- 📷 CAPTURA: tabla "Alertas activas" del dashboard con DiscoDatosAviso en pending (amarillo) -->
![Alerta de disco en estado pending](img/tarjeta3-alerta-disco-pending.png)

<!-- 📷 CAPTURA: tabla "Alertas activas" del dashboard con DiscoDatosAviso en firing (rojo) y el panel de uso de discos en naranja -->
![Alerta de disco en estado firing](img/tarjeta3-alerta-disco-firing.png)

### 3.2. CPU alta

``` bash
for i in $(seq $(nproc)); do yes > /dev/null & done   # 100 % de CPU
# al cabo de 5 min → NodoCPUAlta en firing
pkill yes
```
![Alerta de CPU en estado firing](img/tarjeta3-alerta-cpu.png)

### 3.3. Reinicios de contenedores

``` bash
kubectl run crash-test -n monitoring --image=busybox --restart=Always -- sh -c "sleep 5; exit 1"
# en unos minutos supera 3 reinicios → ReiniciosContenedor
kubectl delete pod crash-test -n monitoring
```

------------------------------------------------------------------------

## Tarea 4. Corrección de falsos positivos

#### Incidencia 1: `DiscoSeLlenaraEn24h` en `Pending` con el disco casi vacío

**Problema.** Tras la prueba de disco, la alerta `DiscoSeLlenaraEn24h`
quedó en `Pending` para `/mnt/data/prometheus` del Nodo 5, con un valor
de unos **−438 GB**.

<!-- 📷 CAPTURA: detalle de la regla DiscoSeLlenaraEn24h en Prometheus, en estado PENDING, con sus etiquetas y el valor -->
![DiscoSeLlenaraEn24h en estado pending](img/tarjeta3-falso-positivo.png)

**Causa.** La regla toma la evolución del espacio libre en las últimas 6
horas y la proyecta 24 horas hacia delante con `predict_linear`:

``` promql
(
  predict_linear(node_filesystem_avail_bytes{mountpoint=~"/mnt/data/.*"}[6h], 24 * 3600)
    * on(instance) group_left(nodename) node_uname_info
) < 0
```
**Solución.** Se añadió la condición de que el disco tenga ya menos del
50 % libre:

``` yaml
- alert: DiscoSeLlenaraEn24h
  expr: |
    (
      predict_linear(node_filesystem_avail_bytes{mountpoint=~"/mnt/data/.*"}[6h], 24 * 3600)
        * on(instance) group_left(nodename) node_uname_info
    ) < 0
    and on(instance, mountpoint)
    (node_filesystem_avail_bytes{mountpoint=~"/mnt/data/.*"} / node_filesystem_size_bytes{mountpoint=~"/mnt/data/.*"} < 0.5)
  for: 30m
```

``` bash
kubectl apply -f alertas.yaml
```

**Comprobación:** la alerta vuelve a `Inactive` y solo se activará en
discos que ya superen el 50 % de uso.


------------------------------------------------------------------------

**Comprobación final:**

- Los grupos de reglas aparecen en Prometheus → Alerts.
- Las alertas de disco se han disparado a propósito y se han visto en
  `pending` y en `firing` en el dashboard.
- El falso positivo de la previsión de llenado está corregido.
- El `PrometheusRule` está subido al repositorio.
