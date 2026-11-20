# Proyecto de CIMSI

API REST (FastAPI) para subir, listar, consultar, descargar, verificar y eliminar archivos.
El contenido binario se guarda en un almacenamiento de objetos compatible con S3 (MinIO) y los
metadatos en MySQL.

## Endpoints

| Método | Ruta                         | Finalidad                                   | Éxito |
|--------|------------------------------|---------------------------------------------|-------|
| POST   | `/files`                     | Subir un archivo (`multipart/form-data`, campo `file`) | 201 |
| GET    | `/files`                     | Listar (`limit`, `offset`, `name`, `content_type`)     | 200 |
| GET    | `/files/{file_id}`           | Consultar metadatos                         | 200 |
| GET    | `/files/{file_id}/download`  | Descargar el contenido                      | 200 |
| GET    | `/files/{file_id}/verify`    | Recalcular SHA-256 y compararlo con el registrado | 200 |
| DELETE | `/files/{file_id}`           | Eliminar contenido y metadatos              | 204 |
| GET    | `/health`                    | Comprobación de vida                        | 200 |
| GET    | `/metrics`                   | Métricas en formato Prometheus              | 200 |

Documentación interactiva: `http://localhost:8000/docs` (Swagger UI).

La descarga incluye las cabeceras `Content-Disposition` (nombre original, compatible con UTF-8),
`Content-Length`, `X-Content-SHA256` y `ETag`.

### Errores

Todos los errores de aplicación tienen la forma `{"error": {"code": "...", "message": "..."}}`.

| HTTP | `code`                   | Cuándo |
|------|--------------------------|--------|
| 400  | `invalid_input`          | Nombre vacío, demasiado largo o con caracteres de control |
| 404  | `file_not_found`         | Identificador inexistente |
| 413  | `payload_too_large`      | Supera `MAX_UPLOAD_SIZE` |
| 415  | `unsupported_media_type` | Tipo no incluido en `ALLOWED_CONTENT_TYPES` |
| 422  | —                        | Petición mal formada (UUID inválido, falta el campo `file`, paginación fuera de rango) |
| 500  | `inconsistent_state`     | Hay metadatos pero falta el objeto |
| 503  | `storage_unavailable` / `database_unavailable` | Fallo de MinIO o de MySQL |

## Reglas de validación (configurables)

- Tamaño máximo: `MAX_UPLOAD_SIZE` (100 MiB por defecto). Se comprueba mientras se lee el archivo.
- Tipos permitidos: `ALLOWED_CONTENT_TYPES`, lista separada por comas; vacía = cualquiera.
- Tipo MIME: el declarado por el cliente; si falta o es `application/octet-stream`, se deduce de la extensión.
- Nombre: se descarta cualquier ruta enviada por el cliente; máximo `MAX_FILENAME_LENGTH` caracteres.
- Se admiten archivos vacíos.

## Consistencia entre almacenes

- **Subida**: se guarda primero el objeto y después los metadatos. Si falla la base de datos,
  se elimina el objeto para no dejar huérfanos.
- **Eliminación**: el borrado del registro se prepara en una transacción, se elimina el objeto
  y sólo entonces se confirma. Si falla el almacenamiento, se deshace y el archivo sigue intacto.
- Si una limpieza falla, queda registrada en el log con la clave afectada.

## Base de datos (MySQL)

- Driver: `PyMySQL` (Python puro). URL: `mysql+pymysql://usuario:clave@host:3306/base?charset=utf8mb4`.
  El `charset=utf8mb4` es necesario para guardar bien nombres con tildes, eñes o emojis.
- Las fechas se guardan en UTC, sin zona horaria, como `DATETIME(6)` (con microsegundos); la API
  las devuelve siempre con zona (`...Z`).
- Los identificadores se guardan como `CHAR(32)`.
- La colación por defecto de MySQL 8 (`utf8mb4_0900_ai_ci`) no distingue mayúsculas ni acentos:
  el filtro `?name=ano` encuentra `año.txt`, y `?content_type=` tampoco distingue mayúsculas.
- La conexión se renueva cada hora (`pool_recycle`) para que MySQL no la cierre por inactividad.

## Puesta en marcha con Docker Compose (todo en contenedores)

```bash
cp .env.example .env          # y cambia las credenciales
docker compose up -d --build
```

Levanta `mysql`, `minio`, `migrate` (ejecuta `alembic upgrade head` y termina) y `api`.
La API arranca sólo cuando MySQL y MinIO están sanos y las migraciones han terminado.

- API: `http://localhost:8000` (Swagger en `/docs`)
- Consola de MinIO: `http://localhost:9001`
- Puertos configurables con `API_PORT`, `MYSQL_PORT`, `MINIO_API_PORT`, `MINIO_CONSOLE_PORT`.

Dentro de Compose la API se conecta por nombre de servicio (`mysql`, `minio`) usando las
credenciales `MYSQL_*` y `MINIO_ROOT_*`; `DATABASE_URL` y `S3_ENDPOINT_URL` del `.env` sólo
se usan al ejecutar la API fuera de Docker.

> MinIO ya no publica imágenes en Docker Hub; se usa `pgsty/minio`, una build comunitaria del
> mismo servidor. Puede cambiarse con la variable `MINIO_IMAGE`.

Parar: `docker compose down` (añade `-v` para borrar también los datos).

## Despliegue en Kubernetes (k3s)

`k8s/` contiene los manifiestos para el clúster k3s de 5 nodos. Los nombres, puertos, discos y
etiquetas siguen el [contrato técnico](../CONTRATO.md) del equipo:

| Recurso | Valor |
|---------|-------|
| Etiquetas de nodos | `role/edge=true` (1, 4), `role/db=true` (2, 3), `role/app=true` (2, 3, 4) |
| Discos | MinIO: `/mnt/data/minio` (nodos 1–4). MySQL: `/mnt/data/mysql` (nodos 2–3) |
| DNS de MySQL | `mysql-svc.core.svc.cluster.local:3306` |
| DNS de MinIO | `minio-svc.storage.svc.cluster.local:9000` |
| Credenciales S3 | Secret `s3-credentials` en el namespace `core` |
| Imagen | `ghcr.io/jvalenzal/cimsi-api:latest` |
| Entrada de la API | `NodePort 30080` → puerto `8000` del contenedor, detrás de HAProxy |
| Endpoints | `GET /health`, `POST /files`, `GET /files/{id}`, `GET /metrics` |

```
k8s/
├── core/                       # namespace "core"
│   ├── mysql-pv.yaml           # StorageClass + PV en /mnt/data/mysql (nodos 2 y 3)
│   ├── mysql-secret.yaml       # PLANTILLA de credenciales de MySQL
│   ├── mysql.yaml              # StatefulSet (1 réplica) + Service "mysql-svc"
│   ├── api-config.yaml         # ConfigMap: bucket, URL de MinIO, reglas de validación
│   ├── api-secret.yaml         # PLANTILLA: DATABASE_URL
│   ├── migrate-job.yaml        # Job: alembic upgrade head
│   ├── api.yaml                # Deployment (3 réplicas) + Service NodePort 30080
│   └── api-servicemonitor.yaml # Prometheus recoge /metrics de la API
├── storage/                    # namespace "storage"
│   ├── minio-pv.yaml           # StorageClass + PV en /mnt/data/minio (nodos 1-4)
│   ├── minio-secret.yaml       # PLANTILLA de credenciales de MinIO
│   ├── minio.yaml              # StatefulSet distribuido (4 réplicas, una por nodo) + Services
│   └── s3-credentials.yaml     # PLANTILLA del Secret s3-credentials (namespace "core")
└── monitoring/
    └── values.yaml             # valores de Helm de Prometheus + Grafana (nodo 5)
```

| Componente | Dónde se ejecuta | Cómo se llega a él |
|------------|------------------|--------------------|
| MySQL | 1 pod en el nodo 2 o 3 (`role/db`) | `mysql-svc.core.svc.cluster.local:3306` |
| MinIO | 4 pods, uno en cada nodo 1–4 | `minio-svc.storage.svc.cluster.local:9000` |
| API | 3 pods en los nodos 2–4 (`role/app`) | `http://<IP de un nodo>:30080` |
| HAProxy | Nodos 1 y 4 (`role/edge`), fuera de k3s | Reparte entre los `:30080` de los nodos |
| Prometheus, Grafana, Alertmanager | Nodo 5 | Ver la tarjeta de la Pareja 4 |

Todos los comandos se lanzan desde un equipo con `kubectl` y `helm`, usando el kubeconfig del
clúster (`export KUBECONFIG=k3s-cluster.yaml`).

### 0. Requisitos previos (Pareja 1)

Etiquetas de los nodos:

```bash
kubectl label node tgcimsi26t06-nodo1 role/edge=true
kubectl label node tgcimsi26t06-nodo4 role/edge=true role/app=true
kubectl label node tgcimsi26t06-nodo2 role/db=true role/app=true
kubectl label node tgcimsi26t06-nodo3 role/db=true role/app=true
kubectl get nodes -L role/edge,role/db,role/app
```

Discos montados: `/mnt/data/minio` en los nodos 1–4 y `/mnt/data/mysql` en los nodos 2 y 3.
Los PV son de tipo `local`: si el directorio no existe en el nodo, el pod no arranca.

### 1. Publicar la imagen de la API

Los nodos descargan la imagen de un registro. Con GitHub Container Registry (el nombre debe ir
en minúsculas):

```bash
docker login ghcr.io -u <usuario de GitHub>        # con un token con permiso write:packages
docker build --platform linux/amd64 -t ghcr.io/jvalenzal/cimsi-api:latest .
docker push ghcr.io/jvalenzal/cimsi-api:latest
```

Si usas otro nombre, cámbialo en `k8s/core/api.yaml` y `k8s/core/migrate-job.yaml`.
Si el paquete es privado, crea el Secret de acceso y descomenta `imagePullSecrets` en esos dos
archivos:

```bash
kubectl create secret docker-registry ghcr -n core \
  --docker-server=ghcr.io --docker-username=<usuario> --docker-password=<token de lectura>
```

### 2. Crear los Secrets

Los Secrets del repositorio (`*-secret.yaml` y `s3-credentials.yaml`) son **plantillas** con
claves de ejemplo: no pongas en ellos las claves reales. Créalos con `kubectl`. Las credenciales
deben coincidir entre ellos:

```bash
kubectl create secret generic mysql-secret -n core \
  --from-literal=MYSQL_ROOT_PASSWORD='<clave de root>' \
  --from-literal=MYSQL_DATABASE=files \
  --from-literal=MYSQL_USER=files \
  --from-literal=MYSQL_PASSWORD='<clave>'

kubectl create secret generic minio-secret -n storage \
  --from-literal=MINIO_ROOT_USER='<usuario>' \
  --from-literal=MINIO_ROOT_PASSWORD='<clave de 8+ caracteres>'

# Pareja 3: credenciales S3 para la API (namespace "core")
kubectl create secret generic s3-credentials -n core \
  --from-literal=S3_ACCESS_KEY='<usuario de MinIO>' \
  --from-literal=S3_SECRET_KEY='<clave de MinIO>'

kubectl create secret generic api-secret -n core \
  --from-literal=DATABASE_URL='mysql+pymysql://files:<clave>@mysql-svc.core.svc.cluster.local:3306/files?charset=utf8mb4'
```

> No ejecutes `kubectl apply -f k8s/storage/` ni `-f k8s/core/` sobre la carpeta entera: aplicaría
> también las plantillas y sustituiría tus Secrets por las claves de ejemplo. Aplica los archivos
> uno a uno, como en los pasos siguientes.

### 3. Desplegar MySQL y MinIO

```bash
kubectl apply -f k8s/core/mysql-pv.yaml -f k8s/core/mysql.yaml
kubectl apply -f k8s/storage/minio-pv.yaml -f k8s/storage/minio.yaml
kubectl rollout status statefulset/mysql -n core
kubectl rollout status statefulset/minio -n storage
```

MinIO necesita los 4 nodos disponibles para arrancar por primera vez. El bucket (`files`) lo
crea la API al arrancar (`S3_AUTO_CREATE_BUCKET=true`).

### 4. Aplicar las migraciones

```bash
kubectl apply -f k8s/core/api-config.yaml
kubectl apply -f k8s/core/migrate-job.yaml
kubectl wait --for=condition=complete job/migrate -n core --timeout=300s
kubectl logs job/migrate -n core
```

### 5. Desplegar la API

```bash
kubectl apply -f k8s/core/api.yaml
kubectl rollout status deployment/file-storage-api -n core
```

La API queda en el `NodePort 30080` de cualquier nodo, por ejemplo
`http://192.168.120.145:30080/docs`. HAProxy (Pareja 1) publica la entrada y reparte entre los
nodos. Para permitir subidas grandes (`MAX_UPLOAD_SIZE` = 100 MiB), sus `timeout client` y
`timeout server` deben ser de varios minutos.

### 6. Monitorización

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
kubectl create secret generic grafana-admin -n monitoring \
  --from-literal=admin-user=admin --from-literal=admin-password='<clave>'
helm upgrade --install monitor prometheus-community/kube-prometheus-stack \
  -n monitoring -f k8s/monitoring/values.yaml
```

Con la monitorización ya instalada, se añaden las métricas propias de la API (peticiones,
latencias y códigos de respuesta de `GET /metrics`):

```bash
kubectl apply -f k8s/core/api-servicemonitor.yaml
```

### Comprobación

```bash
kubectl get pods -A -o wide        # qué pod está en qué nodo
curl http://192.168.120.145:30080/health
curl http://192.168.120.145:30080/metrics
```

### Actualizar la API

1. Publica la imagen de nuevo (`docker build` y `docker push` del paso 1).
2. Si la versión incluye migraciones, repite el paso 4 borrando antes el Job anterior:
   `kubectl delete job migrate -n core --ignore-not-found`.
3. `kubectl rollout restart deployment/file-storage-api -n core`. Con `imagePullPolicy: Always`
   cada réplica descarga la última `latest`, y se reemplazan de una en una sin cortar el servicio.

### Limitaciones de esta primera versión

- **MySQL tiene una sola réplica.** Si cae su nodo, la API devuelve 503 hasta que vuelva. Para
  alta disponibilidad hace falta un operador (p. ej. MySQL Operator o Percona); no basta con
  subir `replicas`. El segundo PV de MySQL (nodo 3 o 2) queda de reserva.
- **Volúmenes `local`.** Los datos están en el disco de cada nodo y el pod que los usa queda atado
  a ese nodo. Longhorn replicaría los volúmenes entre nodos.
- **MinIO distribuido** tolera la caída de un nodo, pero sus pods no se reubican: el pod de ese
  nodo vuelve cuando el nodo vuelve.

## Puesta en marcha (desarrollo, API en local)

Requisitos: Python 3.10+ y, para MySQL y MinIO en local, Docker.

```bash
python -m venv .venv
.venv/Scripts/activate        # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
cp .env.example .env          # y cambia las credenciales
docker compose up -d mysql minio
alembic upgrade head
uvicorn app.main:app --reload
```

Al arrancar, la aplicación crea el bucket si no existe (`S3_AUTO_CREATE_BUCKET=true`).
La consola de MinIO queda en `http://localhost:9001`.

## Pruebas

```bash
pytest
```

No necesitan servicios externos: los metadatos usan SQLite en memoria y el almacenamiento usa
el módulo `S3Storage` real contra un S3 simulado con [moto](https://github.com/getmoto/moto).
Cubren los criterios de aceptación y los casos de error (404, 413, 415, caídas de base de
datos o de almacenamiento y limpieza de huérfanos).

> En Windows, si el proyecto está en una ruta muy larga, `pip`/`moto` pueden fallar al cargar
> la DLL de `cryptography` ("nombre de archivo demasiado largo"). Crea el entorno virtual en
> una ruta más corta o activa las rutas largas de Windows.

## Estructura

```
app/
├── main.py                  # creación de la app y gestión de errores
├── config.py                # configuración por variables de entorno
├── exceptions.py            # errores de aplicación → códigos HTTP
├── api/
│   ├── dependencies.py      # inyección de servicio, BD y almacenamiento
│   └── routes/files.py      # endpoints
├── services/file_service.py # lógica de negocio y consistencia
├── storage/s3_storage.py    # acceso a S3/MinIO (sustituible)
├── database/
│   ├── connection.py
│   └── models.py
└── schemas/file.py          # modelos Pydantic
alembic/                     # migraciones del esquema
tests/
k8s/                         # despliegue en Kubernetes (k3s)
├── core/                    # MySQL, API y migraciones
├── storage/                 # MinIO y credenciales S3
└── monitoring/              # valores de Helm de Prometheus + Grafana
```

Para cambiar MinIO por otro proveedor compatible con S3 basta con ajustar `S3_ENDPOINT_URL` y
las credenciales. Para un sistema no compatible con S3, se implementa el protocolo
`ObjectStorage` de `app/storage/s3_storage.py` y se devuelve desde `get_storage()`.
