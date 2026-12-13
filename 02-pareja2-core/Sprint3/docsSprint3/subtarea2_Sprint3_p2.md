# Recursos de un pod y que pasa cuando se agotan los recursos
Si se acerca al limite la CPU se frena, todo va mas lento pero el pod sigue vivo. En la memoria se superaría el limite y los Kubernetes mata el pod y lo reinicia.
Mientras que no haya limite de cpu un pod puede gastar lo que quiera.

 
## Paso 1: 
### 1.1 Ver REcursos recursos actuales.
```bash
kubectl get deployment file-storage-api -n core -o jsonpath='{.spec.template.spec.containers[0].resources}'
```
Para que: `jsonpath` extrae solo el bloque `resources` del primer contenedor, sin imprimir todo el Deployment.

### 1.2 Comprobar Gasto Real
```bash
kubectl top pods -n core -l app.kubernetes.io/name=file-storage-api
```
Para qué: ver el consumo real, para que los perfiles no se inventen.

## Paso 2  Definir los perfiles
Son valores que proponemos a partir del consumo en reposo, se pueden cambiar y repetir la prueba cuantas veces quieras.

### 2.1 Aplicar el perfil A 
``` bash
kubectl set resources deployment file-storage-api -n core --limits=cpu=200m,memory=256Mi
kubectl rollout status deployment/file-storage-api -n core --timeout=120s
```
El primer comando cambia los recursos y provoca un **rolling update** (porque cambia la plantilla de los pods); el segundo espera a que termine.

```bash
kubectl get pods -n core -l app.kubernetes.io/name=file-storage-api
kubectl get deployment file-storage-api -n core -o jsonpath='{.spec.template.spec.containers[0].resources}'
curl -s -o /dev/null -w "%{http_code}\n" http://100.97.131.86:30080/health
```
Comprobamos que todo quedas bien.

### Aplicar el perfil B
```bash
kubectl set resources deployment file-storage-api -n core --requests=cpu=100m,memory=192Mi --limits=cpu=250m,memory=512Mi
kubectl rollout status deployment/file-storage-api -n core --timeout=120s
kubectl get pods -n core -l app.kubernetes.io/name=file-storage-api
curl -s -o /dev/null -w "%{http_code}\n" http://100.97.131.86:30080/health
```

### 2.3 Aplicar el perfil C
```bash
kubectl set resources deployment file-storage-api -n core --requests=cpu=250m,memory=384Mi --limits=cpu=500m,memory=768Mi
kubectl rollout status deployment/file-storage-api -n core --timeout=120s
kubectl get pods -n core -l app.kubernetes.io/name=file-storage-api
curl -s -o /dev/null -w "%{http_code}\n" http://100.97.131.86:30080/health
```

Aplicamos tres perfiles distintos de CPU y memoria a la API y comprobamos que cada uno arranca y responde bien. 
Con los 3 vemos que la API funciona con distintos recursos que un límite de CPU de 100m es demasiado bajo para que arranque, y que cuál es el mejor lo decidirá la Pareja 4 al medir el rendimiento de cada uno.

### 2.4 Vuelta a Perfil de Referiencia
Se hace para asegurar que nada se comabia sin la aprobacion del reso de integrabtes.

```bash
kubectl patch deployment file-storage-api -n core -p '{"spec":{"template":{"spec":{"containers":[{"name":"api","resources":{"limits":{"cpu":null,"memory":"512Mi"},"requests":{"cpu":"100m","memory":"192Mi"}}}]}}}}'
```

Un `patch` combina lo que le pasamos con lo que ya hay, y un valor `null` borra esa clave. Así quitamos el límite de CPU. El contenedor se llama `api`, y hay que nombrarlo.




