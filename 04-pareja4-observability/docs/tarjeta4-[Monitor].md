# TARJETA 4. Monitorización del clúster k3s con Prometheus y Grafana

## Objetivo

Desplegar una infraestructura de monitorización para el clúster k3s
mediante Helm, permitiendo consultar métricas del clúster desde Grafana
y Prometheus. El servidor máster no dispone de interfaz gráfica, por lo
que el acceso a las interfaces web se realiza desde otro equipo a través
de la red privada Tailscale.

## Tarea 1. Instalación de Prometheus y Grafana mediante Helm

Se utilizó el chart `kube-prometheus-stack` del repositorio
`prometheus-community`. Este chart instala Prometheus, Grafana y
componentes auxiliares de monitorización, como Alertmanager, Node
Exporter y kube-state-metrics.

### 1.1. Añadir el repositorio Helm

Desde el nodo máster:

``` bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
```

Para consultar el chart disponible:

``` bash
helm search repo prometheus-community/kube-prometheus-stack
```

### 1.2. Crear el namespace e instalar el chart

En esta instalación se utilizó el namespace `monitor` y el nombre de
release `monitor`:

``` bash
kubectl create namespace monitor
helm install monitor prometheus-community/kube-prometheus-stack --namespace monitor
```

> Nota: el namespace utilizado en esta instalación es `monitor` (no
> `monitoring`). Por eso los nombres de los servicios generados por Helm
> llevan el prefijo `monitor-`.

### 1.3. Comprobar el despliegue

Se comprobaron los pods:

``` bash
kubectl get pods -n monitor
```

Y los servicios:

``` bash
kubectl get svc -n monitor
```

Entre los servicios desplegados se identificaron:

``` text
alertmanager-operated
monitor-grafana
monitor-kube-prometheus-st-alertmanager
monitor-kube-prometheus-st-operator
monitor-kube-prometheus-st-prometheus
monitor-kube-state-metrics
monitor-prometheus-node-exporter
prometheus-operated
```

El servicio de Grafana es `monitor-grafana` y el servicio de Prometheus
es `monitor-kube-prometheus-st-prometheus`.

------------------------------------------------------------------------

## Tarea 2. Acceso remoto a Grafana mediante Tailscale

Como el nodo máster es un servidor sin entorno gráfico, no se abre el
navegador en él. Se utiliza `kubectl port-forward` para publicar
temporalmente el servicio de Grafana en una dirección accesible desde el
equipo personal.

### 2.1. Consultar la IP Tailscale del nodo máster

``` bash
tailscale ip -4
tailscale status
```

La IP devuelta por `tailscale ip -4` es la que se debe utilizar para
acceder al servidor a través de la red Tailscale.

### 2.2. Redirigir el puerto de Grafana

El primer intento se realizó con:

``` bash
kubectl port-forward -n monitor svc/monitor-grafana 3001:80
```

Este comando mostró que el servicio escuchaba únicamente en
`127.0.0.1:3001` y `::1:3001`. Por defecto, `kubectl port-forward`
escucha en localhost, por lo que no permite conectarse directamente
desde otro equipo mediante Tailscale.

Se corrigió especificando la IP Tailscale del servidor:

``` bash
kubectl port-forward \
  --address <IP_TAILSCALE_DEL_MASTER> \
  -n monitor \
  svc/monitor-grafana 3001:80
```

Se sustituyó `<IP_TAILSCALE_DEL_MASTER>` por la dirección obtenida con
`tailscale ip -4`.

La salida esperada tiene este formato:

``` text
Forwarding from <IP_TAILSCALE_DEL_MASTER>:3001 -> 3000
```

### 2.3. Acceder a Grafana desde el equipo personal

Con Tailscale conectado en el equipo personal, se abrió en el navegador:

``` text
http://<IP_TAILSCALE_DEL_MASTER>:3001
```

### 2.4. Obtener las credenciales de Grafana

El usuario predeterminado es `admin`. La contraseña se obtiene del
Secret creado por Helm:

``` bash
kubectl get secret monitor-grafana \
  -n monitor \
  -o jsonpath="{.data.admin-password}" | base64 -d
```

Si el nombre del Secret no coincide, se pueden listar los secretos del
namespace:

``` bash
kubectl get secrets -n monitor
```

**Comprobación:** se confirmó el acceso a la interfaz web de Grafana
desde el equipo personal a través de Tailscale.

------------------------------------------------------------------------

## Tarea 3. Acceso remoto a Prometheus mediante Tailscale

Se identificó el servicio correcto de Prometheus consultando los
servicios del namespace:

``` bash
kubectl get svc -n monitor
```

El servicio desplegado por Helm tiene el nombre:

``` text
monitor-kube-prometheus-st-prometheus
```

### 3.1. Redirigir el puerto de Prometheus

Se utilizó el siguiente comando, vinculando el puerto a la IP Tailscale
real del nodo máster:

``` bash
kubectl port-forward \
  --address <IP_TAILSCALE_DEL_MASTER> \
  -n monitor \
  svc/monitor-kube-prometheus-st-prometheus 9090:9090
```

La salida esperada cuando el reenvío se inicia correctamente es:

``` text
Forwarding from <IP_TAILSCALE_DEL_MASTER>:9090 -> 9090
```

### 3.2. Acceder a Prometheus desde el equipo personal

Con Tailscale conectado, se abrió en el navegador:

``` text
http://<IP_TAILSCALE_DEL_MASTER>:9090
```

**Comprobación:** se consiguió acceder a la interfaz web de Prometheus
desde otro equipo mediante la IP de Tailscale.

------------------------------------------------------------------------

## Tarea 4. Comprobaciones de funcionamiento y consultas de métricas

Una vez abierta la interfaz de Prometheus, se pueden realizar consultas
desde la sección **Graph**.

### 4.1. Comprobar los objetivos de monitorización

En Prometheus se puede consultar:

``` promql
up
```

La consulta muestra el estado de los objetivos que Prometheus intenta
recopilar. Un valor `1` indica que el objetivo responde correctamente;
un valor `0` indica que no está disponible.

También se puede consultar la página de objetivos:

``` text
http://<IP_TAILSCALE_DEL_MASTER>:9090/targets
```

### 4.2. Consultar información de los nodos y pods

``` promql
kube_node_info
```

``` promql
kube_pod_info
```

### 4.3. Consultar métricas de CPU y memoria de contenedores

``` promql
rate(container_cpu_usage_seconds_total[5m])
```

``` promql
container_memory_working_set_bytes
```

Estas consultas permiten comprobar si están disponibles las métricas de
contenedores. Los resultados dependen de que los componentes
correspondientes estén recopilando métricas.

### 4.4. Comprobaciones desde la terminal

Para consultar los nodos:

``` bash
kubectl get nodes -o wide
```

Para comprobar los pods de monitorización:

``` bash
kubectl get pods -n monitor
```

Para comprobar los servicios:

``` bash
kubectl get svc -n monitor
```