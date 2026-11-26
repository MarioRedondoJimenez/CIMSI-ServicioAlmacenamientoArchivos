## SUBTAREA 3 PAREJA 2
### Despliegue de la API.

--- 

Como los pods fallan al arrancar si no estás activos MySQL y las credenciales de MinIO, antes de desplegar, comprobamos si todo está en orden:

```bash
kubectl get pods -n core                 # mysql-0 en 1/1 Running
kubectl get secret -n storage            # debe aparecer s3-credentials
kubectl get pods -n storage              # MinIO en Running
```

**PASO 1: Etiquetar los nodos de aplicacion**

Los nodos de aplicacion son los 2, 3, 4 y se deben etiquetar como role/app=true para que los pods los identifiquen correctamente. 

```bash
kubectl label node tgcimsi26t06-nodo2 tgcimsi26t06-nodo3 tgcimsi26t06-nodo4 role/app=true
kubectl get nodes -L role/app,role/db
```
*El resultado esperado será: APP=true en los nodos 2, 3 y 4; DB=true en 2 y 3.*


**PASO 2: Asegurar la conexion con MySQL**

Se emplea un secret con la url de la conexion con SQL y su contraseña:

```bash
read -r -s -p "Clave del usuario files de MySQL (la misma de mysql-secret): " APP_PW; echo

kubectl create secret generic api-secret -n core \
  --from-literal=DATABASE_URL="mysql+pymysql://files:${APP_PW}@mysql-svc.core.svc.cluster.local:3306/files"

unset APP_PW
kubectl get secret -n core
```

**PASO 3: Asegurar la conexion con MySQL**

Se crea el manifiesto de configuracion de la API con el temaño maximo de los archivos, los formatos que aceptará ...

```bash
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-config
  namespace: core
  labels:
    app.kubernetes.io/name: api
    app.kubernetes.io/part-of: file-storage-service
data:
  S3_ENDPOINT_URL: "http://minio-svc.storage.svc.cluster.local:9000"
  S3_BUCKET: "files"
  S3_REGION: "us-east-1"
  S3_AUTO_CREATE_BUCKET: "true"
  MAX_UPLOAD_SIZE: "104857600"
  ALLOWED_CONTENT_TYPES: ""
  MAX_FILENAME_LENGTH: "255"
```

Y se aplica:

```bash
kubectl apply --dry-run=server -f api-config.yaml
kubectl apply -f api-config.yaml
kubectl get configmap api-config -n core
```

**PASO 4: Asegurar el lanzamiento de MySQL**

Se hace *migrate-job.yaml* un Job que ejecuta MySQL hasta que responde y entinces lanza una instruccion para crear las tablas (alembic upgrade head):

```bash
apiVersion: batch/v1
kind: Job
metadata:
  name: migrate
  namespace: core
  labels:
    app.kubernetes.io/name: migrate
    app.kubernetes.io/part-of: file-storage-service
spec:
  backoffLimit: 6
  template:
    metadata:
      labels:
        app.kubernetes.io/name: migrate
    spec:
      restartPolicy: OnFailure
      nodeSelector:
        role/app: "true"
      containers:
      - name: migrate
        image: ghcr.io/jvalenzal/cimsi-api:latest
        command: ["sh", "-c"]
        args:
        - |
          python - <<'EOF'
          import os, time
          from sqlalchemy import create_engine, text
          engine = create_engine(os.environ["DATABASE_URL"])
          for i in range(60):
              try:
                  with engine.connect() as c:
                      c.execute(text("SELECT 1"))
                  print("MySQL listo")
                  break
              except Exception as e:
                  print("Esperando a MySQL...", e)
                  time.sleep(5)
          else:
              raise SystemExit("MySQL no respondió")
          EOF
          alembic upgrade head
        envFrom:
        - configMapRef:
            name: api-config
        - secretRef:
            name: api-secret
        - secretRef:
            name: s3-credentials
```
Y se aplica:

```bash
kubectl apply --dry-run=server -f migrate-job.yaml
kubectl apply -f migrate-job.yaml
kubectl wait --for=condition=complete job/migrate -n core --timeout=180s
kubectl logs job/migrate -n core
```

**PASO 5: Desplegar la API**

Se desarrolla un servicio de despliegue (api.yaml) que se va a desplegar en 3 nodos (2,3,4) para que haya redundancia y que no corre como admin por seguridad.

Su puerto es el 30080.


```bash
apiVersion: v1
kind: Service
metadata:
  name: api-svc
  namespace: core
  labels:
    app.kubernetes.io/name: api
    app.kubernetes.io/part-of: file-storage-service
spec:
  type: NodePort
  selector:
    app.kubernetes.io/name: api
  ports:
  - name: http
    port: 8000
    targetPort: http
    nodePort: 30080
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: core
  labels:
    app.kubernetes.io/name: api
    app.kubernetes.io/part-of: file-storage-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: api
        app.kubernetes.io/part-of: file-storage-service
    spec:
      nodeSelector:
        role/app: "true"
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: kubernetes.io/hostname
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app.kubernetes.io/name: api
      securityContext:
        runAsNonRoot: true
      containers:
      - name: api
        image: ghcr.io/jvalenzal/cimsi-api:latest
        ports:
        - name: http
          containerPort: 8000
        envFrom:
        - configMapRef:
            name: api-config
        - secretRef:
            name: api-secret
        - secretRef:
            name: s3-credentials
        readinessProbe:
          httpGet:
            path: /health
            port: http
          periodSeconds: 10
        livenessProbe:
          httpGet:
            path: /health
            port: http
          periodSeconds: 20
          failureThreshold: 3
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            memory: 512Mi
```

Y se despliega:

```bash
kubectl apply --dry-run=server -f api.yaml
kubectl apply -f api.yaml
kubectl rollout status deployment/api -n core --timeout=180s
kubectl get pods -n core -o wide
```
---

**Para Verificar:**

```bash
kubectl get svc -n core                             # api-svc NodePort 8000:30080/TCP
curl http://192.168.120.145:30080/health            # {"status":"ok"}
curl http://192.168.120.153:30080/metrics | head    # métricas Prometheus
```
