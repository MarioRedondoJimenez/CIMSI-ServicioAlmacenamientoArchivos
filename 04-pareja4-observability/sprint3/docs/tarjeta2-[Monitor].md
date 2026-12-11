# TARJETA 2. Medición de la disponibilidad con Blackbox Exporter

## Objetivo

Medir la disponibilidad del servicio tal como la percibe un usuario,
comprobando desde fuera la IP virtual de HAProxy (`192.168.120.160`).
Las métricas internas de la API no detectan una caída de HAProxy o de
la IP virtual, mientras que esta medición sí. Sirve como medida común
para los experimentos de fallo del sprint: porcentaje de disponibilidad
y tiempo sin servicio.

Blackbox Exporter es un programa que, cada vez que Prometheus se lo
pide, hace una petición a una dirección y registra el resultado:

| Métrica | Significado |
| :--- | :--- |
| `probe_success` | 1 si la comprobación ha ido bien, 0 si ha fallado |
| `probe_duration_seconds` | Tiempo que ha tardado la comprobación |
| `probe_http_status_code` | Código HTTP devuelto (0 si no hay respuesta) |

Archivos de esta tarjeta (en `04-pareja4-observability/sprint3/files/`):

``` text
blackbox-values.yaml                     # valores de Helm de Blackbox Exporter
disponibilidad-dashboard-configmap.yaml  # dashboard "CIMSI — Disponibilidad"
alertas.yaml                             # PrometheusRule con la alerta ServicioNoDisponible
```

------------------------------------------------------------------------

## Tarea 1. Despliegue de Blackbox Exporter

Archivo `blackbox-values.yaml` (versión final):

``` yaml
nodeSelector:
  role.obs: "true"

serviceMonitor:
  enabled: true
  defaults:
    labels:
      release: monitor
    interval: 5s
    scrapeTimeout: 4s
    module: http_2xx
  targets:
    - name: haproxy-vip
      url: http://192.168.120.160/health
```

- **`release: monitor`**: para que el Prometheus del *release* `monitor`
  detecte el ServiceMonitor.
- **`module: http_2xx`**: la comprobación es correcta si la respuesta es
  un código HTTP 2xx. El módulo ya viene definido en el chart.
- **`interval` y `scrapeTimeout`**: una comprobación cada 5 s, con un
  tiempo máximo de espera de 4 s. El tiempo de espera **debe ser menor
  que el intervalo** (ver Incidencia 5).

``` bash
helm install blackbox prometheus-community/prometheus-blackbox-exporter -n monitoring -f blackbox-values.yaml
kubectl get pods -n monitoring -o wide | grep blackbox
```

------------------------------------------------------------------------

## Tarea 2. Verificación de la recogida

``` bash
kubectl get pods -n monitoring | grep blackbox
kubectl get servicemonitor -n monitoring | grep blackbox
helm get values blackbox -n monitoring
```

#### Incidencia 1: el objetivo no aparece en `/targets`

**Problema.** El pod estaba en `Running` y el ServiceMonitor creado con
la etiqueta correcta, pero en `/targets` no aparecía ningún grupo de
Blackbox.

**Causa.** El operator estaba bloqueado por la `StorageClass` inexistente
de la Tarjeta 1 (Incidencia 3): mientras no podía actualizar Prometheus,
tampoco incorporaba ServiceMonitors nuevos a su configuración.

**Solución.** Resolver la incidencia de la Tarjeta 1. A continuación, el
objetivo `serviceMonitor/monitoring/blackbox-prometheus-blackbox-exporter-haproxy-vip/0`
apareció activo y `probe_success` pasó a valer 1.

> Que el objetivo aparezca en verde solo indica que Prometheus puede
> hablar con Blackbox. Que la IP virtual responde lo indica
> `probe_success = 1`.

------------------------------------------------------------------------

## Tarea 3. Dashboard "CIMSI — Disponibilidad"

El dashboard se carga como ConfigMap con la etiqueta
`grafana_dashboard: "1"`, igual que el dashboard general del Sprint 2:

``` bash
kubectl apply -f disponibilidad-dashboard-configmap.yaml
```

| Panel | Contenido |
| :--- | :--- |
| Estado ahora | OK / CAÍDO según la última comprobación |
| Disponibilidad en el rango | % de tiempo con servicio en el rango seleccionado |
| Tiempo caído en el rango | Segundos sin servicio en el rango seleccionado |
| Latencia actual | Duración de la última comprobación |
| Disponibilidad a lo largo del tiempo | Línea en 1 (OK) con bajadas a 0 (caído) |
| Latencia y código HTTP | Evolución de la comprobación |
| Peticiones/s y errores 5xx de la API | Lo que ve la API, para compararlo con lo que ve el usuario |
| Réplicas de la API activas | Número de réplicas que responden |

#### Incidencia 2: "Tiempo caído en el rango" cambia al cambiar el rango

**Problema.** Con los mismos cortes dentro del rango, el panel daba
valores distintos según el periodo elegido (por ejemplo, unos 18 s con
"Last 1 hour" cuando el corte real era de 3 s).

**Causa.** La fórmula original era:

``` promql
(1 - avg_over_time(probe_success[$__range])) * $__range_s
```

`avg_over_time` da el mismo peso a todas las comprobaciones, sin tener
en cuenta cuánto tiempo representa cada una. Durante la prueba del
*failover* el intervalo pasó de 30 s a 1 s (Tarea 5), y las
comprobaciones de cada segundo pesaban mucho más que las de 30 s.

**Solución.** Calcular la media segundo a segundo con una subconsulta,
para que el resultado no dependa del intervalo de comprobación:

``` bash
sed -i 's/avg_over_time(probe_success\[\$__range\])/avg_over_time(probe_success[$__range:1s])/g' disponibilidad-dashboard-configmap.yaml
kubectl apply -f disponibilidad-dashboard-configmap.yaml
```

#### Incidencia 3: la gráfica exagera los cortes cortos

**Problema.** En la gráfica de disponibilidad, un corte de unos 3 s
aparecía como un bloque de 30 s, y un segundo corte no aparecía.

**Causa.** La fuente de datos de Prometheus que instala
`kube-prometheus-stack` en Grafana tiene un intervalo mínimo de 30 s:
Grafana nunca pide más de un punto cada 30 s, aunque el rango sea corto.

**Solución.** Añadir `"interval": "1s"` a los paneles "Disponibilidad a
lo largo del tiempo" y "Código HTTP devuelto" del ConfigMap:

``` bash
sed -i 's/^\(\s*\)"title": "Disponibilidad a lo largo del tiempo (1 = OK, 0 = caído)",/&\n\1"interval": "1s",/' disponibilidad-dashboard-configmap.yaml
sed -i 's/^\(\s*\)"title": "Código HTTP devuelto",/&\n\1"interval": "1s",/' disponibilidad-dashboard-configmap.yaml
kubectl apply -f disponibilidad-dashboard-configmap.yaml
```

Los paneles de cifras ("Disponibilidad" y "Tiempo caído") siempre dan el
valor exacto; la gráfica solo es fiel si su resolución es suficiente
para el rango elegido.

------------------------------------------------------------------------

## Tarea 4. Alerta de servicio no disponible

Se añadió al grupo `servicios` del PrometheusRule `alertas`:

``` yaml
        - alert: ServicioNoDisponible
          expr: probe_success == 0
          for: 15s
          labels:
            severity: critical
            proyecto: cimsi
          annotations:
            summary: "El servicio no responde en {{ $labels.instance }}"
            description: "La IP virtual de HAProxy lleva más de 15 s sin responder a /health."
```

#### Incidencia 4: la alerta no aparece en Prometheus

**Problema.** Tras aplicar el archivo, `ServicioNoDisponible` no salía en
Prometheus → Alerts.

**Causa.** La regla se había añadido en otra copia del archivo, no en la
del Nodo 5 desde la que se hacen los `apply`. Se comprobó listando las
reglas que tenía realmente el clúster:

``` bash
kubectl get prometheusrule -n monitoring -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .spec.groups[*]}{"  "}{.name}{": "}{range .rules[*]}{.alert}{" "}{end}{"\n"}{end}{end}'
```

**Solución.** Añadir la regla al final del archivo del Nodo 5 (el grupo
`servicios` es el último), con la misma sangría que las demás, y volver
a aplicarlo:

``` bash
grep -n "alert:" alertas.yaml | tail -3
cat >> alertas.yaml <<'EOF'
        - alert: ServicioNoDisponible
          ...
EOF
kubectl apply -f alertas.yaml
```

> En la página Alerts, el `summary` y la `description` muestran las
> plantillas (`{{ $labels.instance }}`) sin rellenar: esa vista enseña la
> definición de la regla. Se rellenan por cada alerta concreta en
> Alertmanager.

------------------------------------------------------------------------

## Tarea 5. Validación con una caída real de HAProxy

Configuración de Keepalived de la Pareja 1 (Nodos 1 y 4): el Nodo 1 tiene
prioridad 101 y el Nodo 4, 100, y cada uno suma 2 si su HAProxy está en
marcha. Al detener HAProxy en el Nodo 1 (101 < 102), la IP virtual pasa
al Nodo 4; al volver a arrancarlo (103 > 102), vuelve al Nodo 1.

La prueba se coordinó con la Pareja 1. Las horas del Nodo 5 están en UTC;
en este documento se indican en hora peninsular (UTC+1).

### 5.1. Comprobaciones cada segundo

Los cortes del *failover* duran unos pocos segundos, así que para la
prueba se pasó temporalmente a una comprobación por segundo
(`interval: 1s`, `scrapeTimeout: 900ms`).

#### Incidencia 5: Blackbox comprobaba cada 30 s, no cada 5 s

**Problema.** Al comprobar el intervalo real del ServiceMonitor, era de
**30 s**, y `count_over_time(probe_success[1m])` daba 2:

``` bash
kubectl get servicemonitor -n monitoring blackbox-prometheus-blackbox-exporter-haproxy-vip -o jsonpath='{.spec.endpoints[0].interval}{"\n"}'
```

**Causa.** `helm get values blackbox -n monitoring` mostró que `interval`
y `scrapeTimeout` estaban **dentro de `labels`**, por un error de sangría,
y que `scrapeTimeout` estaba mal escrito (`scrapteTimetout`). Helm los
trataba como etiquetas, y el chart usaba su intervalo por defecto, 30 s.

**Solución.** Colocar `interval` y `scrapeTimeout` al nivel de `defaults`,
corregir la ortografía y aplicar con `helm upgrade ... -f blackbox-values.yaml`.

> Hasta esta corrección, la resolución real de la medición de
> disponibilidad era de 30 s, no de 5 s.

#### Incidencia 6: el operator descarta el ServiceMonitor

**Problema.** Con el intervalo ya en 1 s, `probe_success` dejó de
devolver datos y el objetivo desapareció de `/targets`.

**Causa.** `scrapeTimeout` seguía mal escrito, así que tomaba su valor
por defecto (30 s), mayor que el intervalo (1 s). El operator rechaza esa
combinación y retira el ServiceMonitor sin avisar en ningún otro sitio:

``` bash
kubectl logs -n monitoring deploy/monitor-kube-prometheus-st-operator --since=10m | grep -iE "blackbox|timeout"
```

``` text
level=warn msg="skipping object" kind=ServiceMonitor
error="endpoints[0]: scrapeTimeout \"30s\" greater than scrapeInterval \"1s\""
object=monitoring/blackbox-prometheus-blackbox-exporter-haproxy-vip
```

**Solución.** Escribir bien `scrapeTimeout: 900ms` y volver a aplicar.

**Comprobación:** el ServiceMonitor muestra `1s 900ms` y
`count_over_time(probe_success[1m])` devuelve 60.

<!-- 📷 Blackbox con una comprobación por segundo -->
![Blackbox con 60 comprobaciones por minuto](imgs/blackbox-intervalo-1s-60-comprobaciones-por-minuto.png)

### 5.2. Estado inicial

``` bash
ssh ubuntu@192.168.120.141 "ip -4 addr show eth0 | grep 192.168.120.160"
```

La IP virtual está en el Nodo 1 y el dashboard muestra un 100 % de
disponibilidad.

![IP virtual en el Nodo 1](imgs/failover-estado-inicial-vip-en-nodo1.png)

![Dashboard antes de las pruebas](imgs/failover-estado-inicial-dashboard-100.png)

### 5.3. Prueba A: failover al Nodo 4 y vuelta al Nodo 1

``` bash
date; ssh ubuntu@192.168.120.141 "sudo systemctl stop haproxy"      # 15:24:56
sleep 60
ssh ubuntu@192.168.120.153 "ip -4 addr show eth0 | grep 192.168.120.160"   # la IP está en el Nodo 4
date; ssh ubuntu@192.168.120.141 "sudo systemctl start haproxy"     # 15:26:24
sleep 60
ssh ubuntu@192.168.120.141 "ip -4 addr show eth0 | grep 192.168.120.160"   # la IP vuelve al Nodo 1
```

Las comprobaciones fallidas se cuentan con:

``` promql
count_over_time(probe_success[5m]) - sum_over_time(probe_success[5m])
```

Con una comprobación por segundo, cada comprobación fallida equivale a
un segundo sin servicio aproximadamente. Resultado: **3 comprobaciones
fallidas**.

![Comprobaciones fallidas de la prueba A](imgs/pruebaA-comprobaciones-fallidas-3.png)

En la vista de 3 minutos con resolución de 1 s se ve un único corte de
unos 3 s alrededor de las 15:24:57, que corresponde al paso al Nodo 4.
La vuelta al Nodo 1 no produce ningún corte detectable: en ese momento
HAProxy funcionaba en los dos nodos, así que siempre había uno capaz de
atender mientras la IP cambiaba de máquina.

![Prueba A con resolución de 1 s](imgs/pruebaA-dashboard-3min-intervalo-1s.png)

En la vista de 15 minutos, con la resolución por defecto de 30 s, el mismo
corte aparece como un bloque de 30 s (Incidencia 3):

![Prueba A con resolución de 30 s](imgs/pruebaA-dashboard-15min-resolucion-30s.png)

### 5.4. Prueba B: caída total del punto de entrada

Para comprobar el estado CAÍDO y la alerta, se detuvo HAProxy en los dos
nodos. El corte duró unos **107 s**, más de los 60 s previstos, porque
los comandos se lanzaron por separado sin la pausa de `sleep 60`.

``` bash
ssh ubuntu@192.168.120.141 "sudo systemctl stop haproxy"; ssh ubuntu@192.168.120.153 "sudo systemctl stop haproxy"
# ...
ssh ubuntu@192.168.120.141 "sudo systemctl start haproxy"; ssh ubuntu@192.168.120.153 "sudo systemctl start haproxy"
```

El dashboard pasó a **CAÍDO**:

![Dashboard en estado CAÍDO](imgs/pruebaB-dashboard-estado-caido.png)

La alerta `ServicioNoDisponible` pasó a **Pending** al empezar el corte,
a **Firing** a los 15 s y volvió a **Inactive** al recuperarse el
servicio:

![Alerta en Pending](imgs/pruebaB-alerta-ServicioNoDisponible-pending.png)

![Alerta en Firing](imgs/pruebaB-alerta-ServicioNoDisponible-firing.png)

![Alerta de nuevo en Inactive](imgs/pruebaB-alerta-ServicioNoDisponible-inactive-recuperado.png)

Vista completa del dashboard durante el corte, con la latencia y el
código HTTP (0 = sin respuesta):

![Dashboard completo durante la prueba B](imgs/pruebaB-dashboard-completo-latencia-y-codigo-http.png)

### 5.5. Visión conjunta

Entre las 15:20 y las 15:45, la disponibilidad fue del 92,667 %: unos
110 s sin servicio en 1500 s, que corresponden a los 3 s de la prueba A
más los 107 s de la prueba B.

![Pruebas A y B en el dashboard](imgs/pruebasA-y-B-dashboard-25min.png)

| Corte | Hora | Tiempo sin servicio (Blackbox, 1 s) |
| :--- | :--- | ---: |
| Failover Nodo 1 → Nodo 4 (HAProxy parado en el Nodo 1) | 15:24:56 | ≈ 3 s |
| Vuelta Nodo 4 → Nodo 1 (HAProxy arrancado en el Nodo 1) | 15:26:24 | < 1 s (no detectado) |
| Caída total (HAProxy parado en los Nodos 1 y 4) | ≈ 15:37:30 | ≈ 107 s |

La Pareja 1 midió el mismo *failover* con su propia carga de peticiones
y obtuvo entre 3,8 y 5,2 s sin servicio. Las dos mediciones coinciden en
el orden de magnitud. La diferencia se debe al método: Blackbox hace una
sola comprobación por segundo, mientras que la Pareja 1 mide desde la
primera hasta la última petición fallida con muchas peticiones por
segundo.

### 5.6. Restauración

Al terminar se volvió a `interval: 5s` y `scrapeTimeout: 4s`, y se
comprobó que todo estaba como al principio:

``` bash
kubectl get servicemonitor -n monitoring blackbox-prometheus-blackbox-exporter-haproxy-vip -o jsonpath='{.spec.endpoints[0].interval} {.spec.endpoints[0].scrapeTimeout}{"\n"}'
ssh ubuntu@192.168.120.141 "systemctl is-active haproxy; ip -4 addr show eth0 | grep 192.168.120.160"
ssh ubuntu@192.168.120.153 "systemctl is-active haproxy"
```

``` text
5s 4s
active
    inet 192.168.120.160/24 scope global secondary eth0
active
```

------------------------------------------------------------------------

## Limitaciones

- **Resolución:** la precisión del tiempo caído es la del intervalo de
  comprobación (±5 s en funcionamiento normal, ±1 s durante la prueba).
  Los cortes más cortos que el intervalo pueden no detectarse.
- **Alcance de `/health`:** el endpoint solo comprueba que la API
  responde; no consulta MinIO ni MySQL. Una caída del almacenamiento no
  se refleja en este dashboard (la detectan las alertas `MinIOCaido` y
  `APIErrores5xx`).
- **Hora:** el Nodo 5 trabaja en UTC y Grafana muestra la hora local del
  navegador.

**Comprobación:** el objetivo de Blackbox está activo, el dashboard
"CIMSI — Disponibilidad" muestra el % de disponibilidad y el tiempo
caído, y la alerta `ServicioNoDisponible` se ha disparado y resuelto
durante una caída real.
