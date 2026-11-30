## SUBTAREA 2 PAREJA 2
### Despliegue de MySQL con volumen persistente.

--- 

Antes de empezar a alterar el cluster, decidimos comprobar el estado y los contenidos de este con comandos imformativos como:

```bash
kubectl get nodes -o wide --show-labels   # nodos, IPs y etiquetas
kubectl get ns                            # namespaces existentes
kubectl get pods -A                       # pods de todos los namespaces (-A)
kubectl get pv,pvc -A                     # volúmenes y peticiones
kubectl get svc -A                        # servicios
kubectl get secret -n core                # secretos del namespace core
kubectl get storageclass                  # categorías de almacenamiento
```

Decidimos tambien comprobar tambien que los discos estaban bien montados tanto en el nodo 2 como en el 3:

```bash

ssh ubuntu@192.168.120.145 'df -h | grep /mnt/data'
ssh ubuntu@192.168.120.149 'df -h | grep /mnt/data'

```

**Paso 1 : Crear la StorageClass y los volúmenes**

La categoria de almacenamiento es 'mysql-local' y se crea un volumen por cada nodo que vaya a alojar la base de datos.

Escribimos el manifiesto para describir que en el cluster debe contener mysql-nodo2 y mysql-nodo3.

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: mysql-local
  labels:
    app.kubernetes.io/part-of: file-storage-service
provisioner: kubernetes.io/no-provisioner
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Retain
---
apiVersion: v1
kind: PersistentVolume
metadata:
  name: mysql-nodo2
  labels:
    app.kubernetes.io/name: mysql
    app.kubernetes.io/part-of: file-storage-service
spec:
  capacity:
    storage: 20Gi
  accessModes: ["ReadWriteOnce"]
  persistentVolumeReclaimPolicy: Retain
  storageClassName: mysql-local
  local:
    path: /mnt/data/mysql
  nodeAffinity:
    required:
      nodeSelectorTerms:
      - matchExpressions:
        - key: kubernetes.io/hostname
          operator: In
          values: ["tgcimsi26t06-nodo2"]
---
apiVersion: v1
kind: PersistentVolume
metadata:
  name: mysql-nodo3
  labels:
    app.kubernetes.io/name: mysql
    app.kubernetes.io/part-of: file-storage-service
spec:
  capacity:
    storage: 20Gi
  accessModes: ["ReadWriteOnce"]
  persistentVolumeReclaimPolicy: Retain
  storageClassName: mysql-local
  local:
    path: /mnt/data/mysql
  nodeAffinity:
    required:
      nodeSelectorTerms:
      - matchExpressions:
        - key: kubernetes.io/hostname
          operator: In
          values: ["tgcimsi26t06-nodo3"]
```

Una vez descrito el manifiesto, se aplica:

```bash
kubectl apply -f mysql-pv.yaml      #Aplica el manifiesto
kubectl get storageclass
kubectl get pv
```

**Paso 2 : Etiquetar los nodos de DB**

Se van a emplear los nodos 2 y 3 para la base de datos de modo que haya redundancia. 

Debido que el manifiesto selecciona como nodos para base de datos aquellos que tengan la eqtiqueta role/db: "true", esta se debe activar en los nodos 2 y 3.

```bash
kubectl label node tgcimsi26t06-nodo2 tgcimsi26t06-nodo3 role/db=true
kubectl get nodes -L role/db  
```


*Hacer esto hizo saltar un fallo:* 
*Los nodos ya traían etiquetas (role.db=true), pero el manifiestos usa barra (role/db). Se añadieron las del contrato sin quitar las existentes, de modo que no se rompe nada de la Pareja 1. Se revierte con role/db-.*


**Paso 3. Credenciales SQL fuera del manifiesto**

Para no tener datos sensibles subidos al repositorio, se emplea un Secret que se guarda en el cluster con el nombre de la base de datos, el user y su clave. 

```bash 
read -r -s -p "Clave de root de MySQL: " ROOT_PW; echo #Apuntada por Pareja 2
read -r -s -p "Clave del usuario files: " APP_PW; echo #Apuntada por Pareja 2

kubectl create secret generic mysql-secret -n core \
  --from-literal=MYSQL_ROOT_PASSWORD="$ROOT_PW" \
  --from-literal=MYSQL_DATABASE=files \
  --from-literal=MYSQL_USER=files \
  --from-literal=MYSQL_PASSWORD="$APP_PW"

unset ROOT_PW APP_PW        # Para borrar las claves de la memoria ahora que estan en el cluster
kubectl get secret -n core  # comprobar que existe el secret que acabamos de crear
```

**Paso 4. Desplegar MySQL**

Se va a desplegar mediante un servicio para que se pueda acceder a SQL sin depender de un pod.

```yml
apiVersion: v1
kind: Service
metadata:
  name: mysql-svc
  namespace: core
  labels:
    app.kubernetes.io/name: mysql
    app.kubernetes.io/part-of: file-storage-service
spec:
  selector:
    app.kubernetes.io/name: mysql
  ports:
  - name: mysql
    port: 3306
    targetPort: mysql
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: mysql
  namespace: core
  labels:
    app.kubernetes.io/name: mysql
    app.kubernetes.io/part-of: file-storage-service
spec:
  serviceName: mysql-svc
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: mysql
  template:
    metadata:
      labels:
        app.kubernetes.io/name: mysql
        app.kubernetes.io/part-of: file-storage-service
    spec:
      nodeSelector:
        role/db: "true"
      terminationGracePeriodSeconds: 60
      containers:
      - name: mysql
        image: mysql:8.0-debian
        args:
        - --character-set-server=utf8mb4
        - --collation-server=utf8mb4_0900_ai_ci
        envFrom:
        - secretRef:
            name: mysql-secret
        ports:
        - name: mysql
          containerPort: 3306
        volumeMounts:
        - name: data
          mountPath: /var/lib/mysql
        startupProbe:
          exec:
            command: ["sh", "-c", "mysqladmin ping -h 127.0.0.1 -u\"$MYSQL_USER\" -p\"$MYSQL_PASSWORD\" --silent"]
          periodSeconds: 5
          failureThreshold: 60
        readinessProbe:
          exec:
            command: ["sh", "-c", "mysqladmin ping -h 127.0.0.1 -u\"$MYSQL_USER\" -p\"$MYSQL_PASSWORD\" --silent"]
          periodSeconds: 10
          timeoutSeconds: 5
        livenessProbe:
          exec:
            command: ["sh", "-c", "mysqladmin ping -h 127.0.0.1 -u\"$MYSQL_USER\" -p\"$MYSQL_PASSWORD\" --silent"]
          periodSeconds: 20
          timeoutSeconds: 5
          failureThreshold: 3
        resources:
          requests:
            cpu: 250m
            memory: 512Mi
          limits:
            memory: 1Gi
  volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes: ["ReadWriteOnce"]
      storageClassName: mysql-local
      resources:
        requests:
          storage: 20Gi
```

El archivo .yaml que decribe el servicio consta de una replica, un enlace automatico al PV del nodo donde se programe el pod y 3 pruebas de conectividad *ping*:
- startupProbe: Da hasta 5 minutos (60 intentos × 5 s) para el primer arranque, que es lento.
- readinessProbe: Indica cuándo el pod puede recibir conexiones.
- livenessProbe: Reinicia el pod si deja de responder.


Para aplicarlo:

```bash
kubectl apply --dry-run=server -f mysql.yaml
kubectl apply -f mysql.yaml
kubectl get pods -n core -o wide #comprueba que se ha creado el pod
```

**Para Verificar**

```bash
kubectl get pods -n core -o wide         
kubectl get pvc,pv -n core                
kubectl logs mysql-0 -n core --tail=20    
kubectl get svc,endpoints -n core         
```
