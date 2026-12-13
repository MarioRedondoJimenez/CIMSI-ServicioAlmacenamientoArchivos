# Qué es el HPA y cómo decide cuántas réplicas hay
El HPA (HorizontalPodAutoscaler) vigila el uso de CPU de los pods y cambia el número de réplicas del Deployment. Le damos un objetivo (50 % de CPU), un mínimo de 2 replicas y un máximo de 6. Si el uso medio supera el objetivo, sube réplicas pero si está muy por debajo, las baja.
Cada 15 segundos aproximadamente calcula: réplicas nuevas = réplicas actuales × (uso medio / objetivo), redondeado hacia arriba, siempre entre el mínimo y el máximo.
El porcentaje es respecto al request de CPU del pod (100m), no respecto al nodo. Un 400 % son unos 400m por pod.
Mientras el HPA exista manda él sobre las réplicas: si haces `kubectl scale`, lo deshace.


## Paso 1: Comprobaciones previas
### 1.1 Medidor de recursos
```bash
kubectl top nodes
```
Eel HPA depende del metrics-server. Si este comando devuelve datos, el HPA podrá leer la CPU.

### 1.2 ¿Hay ya algún HPA?
```bash
kubectl get hpa -A
```
-A busca en todos los namespaces. debe salir `No resources found` para saber que partimos de cero.

### 1.3 ¿Tiene el Deployment request de CPU?
```bash
kubectl get deployment file-storage-api -n core -o jsonpath='{.spec.template.spec.containers[0].resources}'
```
Para qué: sin request de CPU el HPA no puede calcular el porcentaje. Debe aparecer "cpu":"100m" dentro de requests.

## Paso 2: Crear el HPA
Son valores que proponemos nosotros (mínimo 2, máximo 6, objetivo 50 %), se pueden cambiar y repetir la prueba cuantas veces quieras. El máximo de 6 sale del cálculo del pool de conexiones de la tarjeta 4 (6 réplicas son 90 de las 151 conexiones de MySQL).

### 2.1 Escribir el manifiesto
```bash
cat > ~/hpa-api.yaml <<'EOF'
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: file-storage-api
  namespace: core
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: file-storage-api
  minReplicas: 2
  maxReplicas: 6
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 50
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 60
EOF
```
Para qué: cat > archivo <<'EOF' … EOF crea un archivo con el texto que hay entre las dos marcas EOF. Qué dice cada bloque:
- scaleTargetRef: el HPA controla el Deployment file-storage-api.
- minReplicas / maxReplicas: entre 2 y 6 réplicas.
- metrics: la métrica es la CPU, con un objetivo del 50 % de utilización.
- behavior.scaleDown: espera 60 segundos antes de quitar réplicas (por defecto serían 5 minutos).

### 2.2 Crear el HPA en el cluster
```bash
kubectl apply -f ~/hpa-api.yaml
kubectl get hpa -n core
```
Para qué: apply crea el objeto a partir del archivo; get hpa muestra su estado. En la columna TARGETS, cpu: 6%/50% significa uso actual / objetivo. Los primeros segundos puede salir <unknown> mientras lee las métricas.

## Paso 3: Comportamiento en reposo
```bash
sleep 100
kubectl get hpa -n core
kubectl get pods -n core -l app.kubernetes.io/name=file-storage-api
```
Para qué: sleep 100 espera 100 segundos; luego miramos el HPA y los pods. Sin carga el uso es muy bajo (unos 8 %), así que el HPA baja solo de 3 a 2 réplicas (el mínimo).

## Paso 4: Generar carga y ver cómo sube
```bash
(yes | head -n 300000 | timeout 150 xargs -P 30 -I{} curl -s -o /dev/null "http://100.97.131.86:30080/files?limit=100" &)
sleep 45
kubectl get hpa -n core
kubectl top pods -n core -l app.kubernetes.io/name=file-storage-api
```
Para qué, pieza a pieza:
- yes | head -n 300000: produce 300 000 líneas de texto; cada línea será una petición.
- xargs -P 30 -I{} curl …: por cada línea ejecuta un curl, 30 a la vez (-P 30). Pide GET /files?limit=100 a la API.
- timeout 150: corta todo a los 150 segundos, para que la carga acabe sola.
- ( … &): el & lo deja en segundo plano. Ctrl+C **no** lo detiene.
- sleep 45`: esperamos a que el HPA reaccione.
- kubectl get hpa y kubectl top pods: miramos el HPA y el consumo real de cada pod.

Lo que vemos: el uso sube hasta el 419 % del objetivo, el HPA sube de 2 a **6 réplicas** (el máximo) en menos de 45 segundos, y cada pod gasta entre 387m y 522m de CPU. La memoria no se mueve (~86Mi).

## Paso 5: Conexiones a MySQL bajo carga
```bash
kubectl exec -n core mysql-0 -- sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "SHOW STATUS LIKE \"Threads_connected\"; SHOW STATUS LIKE \"Max_used_connections\";" 2>/dev/null'
```
Para qué: `kubectl exec` ejecuta un comando dentro del pod `mysql-0`. `Threads_connected` son las conexiones abiertas ahora y `Max_used_connections` el pico. La contraseña se lee de una variable del propio pod y `2>/dev/null` oculta el aviso de usar contraseña en la línea de comandos.

Lo que vemos: con 6 réplicas y carga hay 31 conexiones abiertas (pico 41), muy por debajo de las 151 que admite MySQL.

## Paso 6: Quitar la carga y ver cómo baja
```bash
sleep 150
kubectl get hpa -n core
kubectl get pods -n core -l app.kubernetes.io/name=file-storage-api
```
Esperamos a que acabe la carga y miramos si el HPA vuelve al mínimo. Sin carga el uso baja al 9 % y el HPA devuelve las réplicas a 2 en unos dos minutos, sin reinicios.

Creamos un HPA con mínimo 2, máximo 6 y objetivo del 50 % de CPU, y comprobamos que la API escala sola: con carga sube de 2 a 6 réplicas (CPU al 419 % del objetivo) y sin carga vuelve a 2. También vemos que la memoria no cambia, que el recurso que limita es la CPU y que con 6 réplicas MySQL va muy holgado (31 conexiones de 151).

## Paso 7: Borrar el HPA - IMPORTANTE
Mientras el HPA exista, decide él las réplicas y deshace cualquier kubectl scale, así que estropearía las pruebas de escalado a mano (las de la tarjeta 1 y las de la Pareja 4). Por eso lo borramos al terminar la prueba del HPA.

```bash
kubectl delete hpa file-storage-api -n core
```
Elimina el HPA. Las réplicas se quedan como estén en ese momento y dejan de cambiar solas.

### 7.2 Comprobar que ya no existe
```bash
kubectl get hpa -n core
```
Debe salir No resources found in core namespace. Si todavía aparece, el borrado no se ha hecho.

### 7.3 Comprobar que el escalado a mano vuelve a funcionar
```bash
kubectl scale deployment file-storage-api -n core --replicas=1
kubectl rollout status deployment/file-storage-api -n core
kubectl get pods -n core -l app.kubernetes.io/name=file-storage-api
```
Escalamos a 1 réplica (algo que el HPA no permitía) y esperamos a que termine. Debe quedar un solo pod en 1/1 Running, y seguir así pasados unos segundos. Si el HPA siguiera activo, volvería a subir a 2.

## Para volver a crear el HPA cuando haga falta
```bash
kubectl apply -f ~/hpa-api.yaml
```
Ccrea el HPA a partir del manifiesto que guardamos en nodo5. El archivo sigue ahí aunque borres el HPA.

