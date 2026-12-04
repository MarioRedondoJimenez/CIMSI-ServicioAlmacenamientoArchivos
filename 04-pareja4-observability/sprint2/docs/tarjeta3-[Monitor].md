# TARJETA 3. Alertas de saturaciÃ³n y disponibilidad

## Objetivo

Definir alertas que avisen de forma visual de los problemas de capacidad
y disponibilidad del servicio: saturaciÃ³n de disco, CPU y RAM, reinicios
de contenedores, pods que no arrancan y caÃ­das de la API o de MinIO. Las
alertas se consultan en Prometheus, en Alertmanager y en la secciÃ³n
"Alertas activas" del dashboard de la Tarjeta 2.

Archivo de esta tarjeta (en `04-pareja4-observability/sprint2/archivos/`):

``` text
alertas.yaml   # PrometheusRule con las reglas de alerta
```

------------------------------------------------------------------------

## Tarea 1. DefiniciÃ³n de las reglas de alerta

Las alertas se definen en un objeto `PrometheusRule`. Prometheus
Operator lo convierte en un archivo de reglas que Prometheus carga
automÃ¡ticamente. Para que el Prometheus del *release* `monitor` lo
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

| Grupo | Alerta | CondiciÃ³n | `for` | Gravedad |
| :--- | :--- | :--- | :--- | :--- |
| nodos | `NodoCPUAlta` | CPU > 85 % | 5 min | warning |
| nodos | `NodoRAMAlta` | RAM > 90 % | 5 min | warning |
| nodos | `NodoNoListo` | nodo fuera de Ready | 2 min | critical |
| discos | `DiscoDatosAviso` | disco de `/mnt/data` > 80 % | 5 min | warning |
| discos | `DiscoDatosCritico` | disco de `/mnt/data` > 90 % | 2 min | critical |
| discos | `DiscoSeLlenaraEn24h` | previsiÃ³n de llenado en menos de 24 h | 30 min | warning |
| k3s | `ReiniciosContenedor` | mÃ¡s de 3 reinicios en 15 min | â€” | warning |
| k3s | `PodNoArranca` | pod en `Pending` o `Failed` | 5 min | warning |
| servicios | `APIReplicasCaidas` | menos de 3 rÃ©plicas de la API responden | 2 min | warning |
| servicios | `APIErrores5xx` | mÃ¡s del 5 % de respuestas 5xx | 5 min | critical |
| servicios | `MinIOCaido` | MinIO no responde | 2 min | critical |

Los umbrales coinciden con los colores del dashboard. El porcentaje de
disco usa el mismo cÃ¡lculo que `df` (ver la Incidencia 5 de la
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
    description: "El nodo {{ $labels.nodename }} lleva mÃ¡s de 5 min por encima del 85 % de CPU."
```

RÃ©plicas de la API caÃ­das. El `or vector(0)` hace que la alerta se
dispare tambiÃ©n si no responde ninguna rÃ©plica, ya que sin Ã©l la suma no
devolverÃ­a ningÃºn resultado:

``` yaml
- alert: APIReplicasCaidas
  expr: (sum(up{namespace="core"}) or vector(0)) < 3
  for: 2m
```

`PodNoArranca` detecta casos como el de la Incidencia 1 de la Tarjeta 1,
en la que Prometheus se quedÃ³ en `Pending` por un `nodeSelector`
incorrecto.

### 1.3. Aplicar las reglas

``` bash
kubectl apply -f alertas.yaml
kubectl get prometheusrule -n monitoring
```

**ComprobaciÃ³n:** en `http://<IP_TAILSCALE_DEL_MASTER>:9090/alerts`
aparecen los grupos `nodos`, `discos`, `k3s` y `servicios`.

<!-- ðŸ“· CAPTURA: pÃ¡gina Alerts de Prometheus con los cuatro grupos en estado Inactive -->
![Reglas de alerta cargadas en Prometheus](img/tarjeta3-prometheus-reglas.png)

------------------------------------------------------------------------

## Tarea 2. VisualizaciÃ³n de las alertas en Grafana

Se aÃ±adiÃ³ al dashboard de la Tarjeta 2 la secciÃ³n **"Alertas activas"**,
basada en la mÃ©trica `ALERTS`, que Prometheus genera para cada alerta en
estado `pending` o `firing`:

``` promql
count(ALERTS{proyecto="cimsi", alertstate="firing"}) or vector(0)
ALERTS{proyecto="cimsi"}
```

- Un contador de alertas disparadas: verde con 0, rojo con 1 o mÃ¡s.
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
| **Inactive** | La condiciÃ³n no se cumple |
| **Pending** | La condiciÃ³n se cumple, pero aÃºn no ha pasado el tiempo `for` |
| **Firing** | La condiciÃ³n se ha cumplido durante todo el `for`; la alerta se envÃ­a a Alertmanager |

Para comprobar que las reglas funcionan, se provocaron las condiciones a
propÃ³sito.

### 3.1. Disco lleno

Se usÃ³ el disco de 40 GB del Nodo 5 (`/mnt/data/prometheus`), que todavÃ­a
no usa ningÃºn servicio. **No se hizo en los discos de MinIO ni de MySQL.**

``` bash
sudo fallocate -l 34G /mnt/data/prometheus/prueba-alerta.tmp   # ~85 % de uso
```

Al cabo de 5 minutos, `DiscoDatosAviso` pasÃ³ a `firing`. DespuÃ©s se borrÃ³
el archivo:

``` bash
sudo rm /mnt/data/prometheus/prueba-alerta.tmp
```

<!-- ðŸ“· CAPTURA: tabla "Alertas activas" del dashboard con DiscoDatosAviso en pending (amarillo) -->
![Alerta de disco en estado pending](img/alerta-disco-pending.png)

<!-- ðŸ“· CAPTURA: tabla "Alertas activas" del dashboard con DiscoDatosAviso en firing (rojo) y el panel de uso de discos en naranja -->
![Alerta de disco en estado firing](img/alerta-disco-firing.png)

### 3.2. CPU alta

``` bash
for i in $(seq $(nproc)); do yes > /dev/null & done   # 100 % de CPU
# al cabo de 5 min â†’ NodoCPUAlta en firing
pkill yes
```
![Alerta de CPU en estado firing](img/alerta-cpu.png)

### 3.3. Reinicios de contenedores

``` bash
kubectl run crash-test -n monitoring --image=busybox --restart=Always -- sh -c "sleep 5; exit 1"
# en unos minutos supera 3 reinicios â†’ ReiniciosContenedor
kubectl delete pod crash-test -n monitoring
```

------------------------------------------------------------------------

## Tarea 4. CorrecciÃ³n de falsos positivos

#### Incidencia 1: `DiscoSeLlenaraEn24h` en `Pending` con el disco casi vacÃ­o

**Problema.** Tras la prueba de disco, la alerta `DiscoSeLlenaraEn24h`
quedÃ³ en `Pending` para `/mnt/data/prometheus` del Nodo 5, con un valor
de unos **âˆ’438 GB**.

<!-- ðŸ“· CAPTURA: detalle de la regla DiscoSeLlenaraEn24h en Prometheus, en estado PENDING, con sus etiquetas y el valor -->
![DiscoSeLlenaraEn24h en estado pending](img/tarjeta3-falso-positivo.png)

**Causa.** La regla toma la evoluciÃ³n del espacio libre en las Ãºltimas 6
horas y la proyecta 24 horas hacia delante con `predict_linear`:

``` promql
(
  predict_linear(node_filesystem_avail_bytes{mountpoint=~"/mnt/data/.*"}[6h], 24 * 3600)
    * on(instance) group_left(nodename) node_uname_info
) < 0
```
**SoluciÃ³n.** Se aÃ±adiÃ³ la condiciÃ³n de que el disco tenga ya menos del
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

**ComprobaciÃ³n:** la alerta vuelve a `Inactive` y solo se activarÃ¡ en
discos que ya superen el 50 % de uso.


------------------------------------------------------------------------

**ComprobaciÃ³n final:**

- Los grupos de reglas aparecen en Prometheus â†’ Alerts.
- Las alertas de disco se han disparado a propÃ³sito y se han visto en
  `pending` y en `firing` en el dashboard.
- El falso positivo de la previsiÃ³n de llenado estÃ¡ corregido.
- El `PrometheusRule` estÃ¡ subido al repositorio.

