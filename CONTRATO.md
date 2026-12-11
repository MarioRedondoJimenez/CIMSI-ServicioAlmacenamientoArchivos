# Contrato Técnico de Integración

Cualquier cambio en estos valores debe aprobarse entre las 4 parejas antes de fusionarse en `main`.

| Recurso | Valor fijo | Responsable |
| :--- | :--- | :--- |
| **Discos MinIO (20 GB en Nodos 1–4)** | `/mnt/data/minio` | Pareja 1 (montaje) / Pareja 3 (PV) |
| **Discos MySQL (20 GB en Nodos 2–3)** | `/mnt/data/mysql` | Pareja 1 (montaje) / Pareja 2 (PV) |
| **Etiquetas de nodos k3s** | `role/edge=true` (1,4), `role/db=true` (2,3), `role/app=true` (2,3,4), `role/storage=true` (1,2,3,4), `role/obs=true` (5) | Pareja 1 |
| **DNS interno MySQL** | `mysql-svc.core.svc.cluster.local:3306` | Pareja 2 |
| **DNS interno MinIO** | `minio-svc.storage.svc.cluster.local:9000` | Pareja 3 |
| **Secret credenciales S3** | `s3-credentials` (en namespace `core`) | Pareja 3 (Job) / Pareja 2 (uso) |
| **Imagen Docker FastAPI** | `ghcr.io/TU_USUARIO/cimsi-api:latest` (o Docker Hub público) | Pareja 2 (`src/Dockerfile`) |
| **Puerto entrada FastAPI** | `NodePort 30080` (mapeado al `8000` del contenedor) | Pareja 2 (Service) / Pareja 1 (HAProxy) |
| **Endpoints API obligatorios** | `GET /health`, `POST /files`, `GET /files/{id}`, `GET /metrics` | Pareja 2 (crea) / Parejas 1 y 4 (consumen) |
