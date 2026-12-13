# Escalado horizontal de la API (1, 2 y 3 réplicas)

## Introduccion y Contexto 

En este sptint, la Pareja 4 va a hacer pruebas de rendimiento despues escalar el sistema horizontalemnte con 1, 2 y 3 replicas de la API para ajustar el modelo USL en consecuencia.

Como la API no guarda ningun tipo de dato, se puede replicar sin problemas de consistencia entre las memorias de las APIs. 

Una vez replicados, el Servicio `file-storage-api` reparte las peticiones entre los pods que manden una sonda de READY.

## Puesta en practica:

### PASO 1 - Comprobar el Estado Inicial: 
Hay que comprobar que `metrics-server` funciona y que los nodos no estan muy sobrecargados para asegugarse de que las pruebas seran fiables. 

```bash
kubectl top nodes
```

Se puede ver en la salida que los nodos tienen la CPU en reposo:

```
NAME                 CPU(cores)   CPU(%)   MEMORY(bytes)   MEMORY(%)
tgcimsi26t06-nodo1   84m          4%       1063Mi          27%
tgcimsi26t06-nodo2   79m          3%       1114Mi          28%
tgcimsi26t06-nodo3   52m          2%       748Mi           19%
tgcimsi26t06-nodo4   50m          2%       733Mi           18%
tgcimsi26t06-nodo5   392m         9%       3690Mi          46%
```

Hay que comprobar tambien el estado inicial del Deployment para ver el estado del que se parte y volver a este al final para asegurarse de que nada se rompe:

```bash
kubectl get deployment file-storage-api -n core
```

Hay ya 3 replicas por lo que hay de bajar la escala del sistema.

```
NAME               READY   UP-TO-DATE   AVAILABLE   AGE
file-storage-api   3/3     3            3           13d
```

### PASO 1 - Escalado del Sistema:

Todo el porceso de esta parte tiene el mismo comando:

- Para una replica:
```bash
kubectl scale deployment file-storage-api -n core --replicas=1
```

Este comando le dice al Deployment cuantos pods quiere *(replicas=1)*

Para cambiar de vuelta a 2 y a 3 se usa el mismo cambiando el numero de replicas:

```bash
kubectl scale deployment file-storage-api -n core --replicas=2
kubectl scale deployment file-storage-api -n core --replicas=3
```

Para comprobar que el cambio ya ha pasado, cada vez que se cambie el numero de replicas (pods) se ejecuta este comando:

```bash
kubectl rollout status deployment/file-storage-api -n core
```

Además, para comprobar que están los pods que se han pedido, se ejecuta el siguiente comando:

```bash
kubectl get pods -n core -l app.kubernetes.io/name=file-storage-api
```

Donde `app.kubernetes.io/name=file-storage-api` es la etiqueta que tiene el pod.

- Para una replica, la salida ha sido:
```
NAME                                READY   STATUS      RESTARTS   AGE
file-storage-api-56795bfcdb-rctqz   1/1     Running     0          3m44s
mysql-0                             1/1     Running     0          2d8h
mysql-backup-29944770-948rh         0/1     Error       0          43h
mysql-backup-29947380-m5hvs         0/1     Completed   0          29m
```
Se puede ver que solo hay un pod de la API y que está *1/1 Running*


### PASO 2 - Comprobacion de la Salud de la API:

Para esto, se mira cual es el codigo HTTP al llamar a /health por el NodePort.

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://100.97.131.86:30080/health
```
- Este comando, descarta todo el contenido de la salida excepto por el código.
  
Si todo está bien, el codigo que devuelva debe ser `200`


### Aclaracion de Cara a las Pruebas:

Puede ser que al hacer las pruebas se vea que los pods no esten en el mismo nodo. Esto pasa porque la API puede ir a cualquier nodo que tenga la etiqueta role.app en True

```
file-storage-api-56795bfcdb-7ndtt   1/1   Running   0   2m13s   10.42.2.24   tgcimsi26t06-nodo4
file-storage-api-56795bfcdb-rctqz   1/1   Running   0   7m45s   10.42.3.21   tgcimsi26t06-nodo2
file-storage-api-56795bfcdb-wch6m   1/1   Running   0   12s     10.42.1.27   tgcimsi26t06-nodo3
```

La API solo puede ir a nodos que tengan activa la estiqueta *role.app*. 

```
kubectl get nodes -L role.app,role.db
```
- Se usa con -L para que se muestre en columnas el valor de las etiquetas

La salida es:
```
NAME                 STATUS   ROLES           VERSION        ROLE.APP   ROLE.DB
tgcimsi26t06-nodo1   Ready    <none>          v1.37.2+k3s1   true
tgcimsi26t06-nodo2   Ready    <none>          v1.37.2+k3s1   true       true
tgcimsi26t06-nodo3   Ready    <none>          v1.37.2+k3s1   true       true
tgcimsi26t06-nodo4   Ready    <none>          v1.37.2+k3s1   true
tgcimsi26t06-nodo5   Ready    control-plane   v1.37.2+k3s1
```

- Se puede ver que los nodos 1, 2, 3 y 4 son accesibles para la API y los nodos 2 y 3 lo son tambien para MySQL
- Se puede ver que el nodo 5 es el de control.

## IMPORTANTE PARA LA PAREJA 4:
La API antes de este sprint ya tenian 3 replicas porque asi se decidió en el manifiesto de api.ymal del repo al princicpio. 

Por precaucion de que todo siga como hasta ahora, al finalizar las pruebas, hay que **VOLVER A PONER LAS 3 REPLICAS**


