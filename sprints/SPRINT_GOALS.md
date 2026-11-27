# Sprint Goals — Proyecto CIMSI

![Estado Proyecto](https://img.shields.io/badge/Sprint_Actual-Sprint_2-16A34A?style=for-the-badge)
![Fechas](https://img.shields.io/badge/Fechas-26_Nov_--_3_Dic-2563EB?style=for-the-badge)

> [!NOTE]
> Este documento recoge la evolución cronológica y el objetivo activo de cada sprint del proyecto. Al finalizar cada **Sprint Review (jueves)**, se actualiza el estado del sprint cerrado y se incorpora el nuevo objetivo.

---

## Resumen de Sprint Goals

| Sprint | Fechas | Estado | Sprint Goal Global |
| :--- | :--- | :--- | :--- |
| **Sprint 1** | 19 nov – 26 nov | ✅ Completado | Tener el clúster k3s operativo en los 5 nodos y los cuatro servicios base (API FastAPI, MySQL, MinIO y Grafana) desplegados y respondiendo de forma aislada. |
| **Sprint 2** | 26 nov – 3 dic | 🔄 En curso | Integrar la API FastAPI con MySQL y MinIO para permitir la subida y consulta persistente de archivos, exponer el acceso externo a través de HAProxy y completar el cuadro de mandos y pruebas de carga. |

---

## Sprint 1: Cimientos y despliegue base (19 nov – 26 nov)

### Sprint Goal Global
> **Tener el clúster k3s operativo en los 5 nodos y los cuatro servicios base (API FastAPI, MySQL, MinIO y Grafana) desplegados y respondiendo de forma aislada.**

### Compromisos por Pareja

- **Pareja 1 — Infraestructura (`01-pareja1-infra`):**
  - Configurar inventario Ansible y acceso SSH sin contraseña a los 5 nodos.
  - Formatear y montar los discos de 20 GB en `/mnt/data/minio` y `/mnt/data/mysql`.
  - Desplegar el clúster k3s y etiquetar cada nodo según su rol (`edge`, `db`, `app`, `storage`, `obs`).

- **Pareja 2 — Core API y Base de Datos (`02-pareja2-core` y `src/`):**
  - Crear el esqueleto de la API en FastAPI (`/health`, `/files`, `/metrics`) y su `Dockerfile`.
  - Desplegar MySQL en k3s con su `PersistentVolume` y servicio interno `mysql-svc`.
  - Desplegar la API FastAPI en k3s expuesta a través de `NodePort 30080`.

- **Pareja 3 — Almacenamiento de Objetos (`03-pareja3-storage`):**
  - Configurar los `PersistentVolumes` sobre `/mnt/data/minio` y desplegar MinIO.
  - Exponer el servicio `minio-svc` en el namespace `storage` (puerto `9000`).
  - Ejecutar el *Job* de inicialización de buckets y crear el `Secret` `s3-credentials` en el namespace `core`.

- **Pareja 4 — Observabilidad y Pruebas (`04-pareja4-observability`):**
  - Desplegar Prometheus y Grafana en el Nodo 5.
  - Configurar la recolección de métricas de hardware de los nodos (*Node Exporter*) y del endpoint `/metrics` de FastAPI.
  - Preparar la estructura base y los primeros scripts de pruebas de carga (k6 / Locust).

### Criterios de Validación (Sprint Review — Jueves 26 nov)
- [x] `kubectl get nodes --show-labels` muestra los 5 nodos en estado `Ready` con sus etiquetas asignadas.
- [x] Petición `GET` al puerto `30080/health` responde `200 OK` y `/metrics` expone métricas de Prometheus.
- [x] Servicio `mysql-svc` accesible dentro del clúster con volumen persistente montado.
- [x] Servicio `minio-svc` activo en puerto `9000` con el bucket inicial creado y `s3-credentials` disponible en `core`.
- [x] Panel web de Grafana accesible mostrando métricas activas de Prometheus.

---

## Sprint 2: Integración extremo a extremo, balanceo y observabilidad completa (26 nov – 3 dic)

### Sprint Goal Global
> **Integrar la API FastAPI con MySQL y MinIO para permitir la subida y consulta persistente de archivos, exponer el acceso externo a través de HAProxy y completar el cuadro de mandos y pruebas de carga.**

### Compromisos por Pareja

- **Pareja 1 — Infraestructura y Balanceo (`01-pareja1-infra`):**
  - Configurar y desplegar HAProxy como punto de entrada externo enrutando el tráfico hacia la API FastAPI (`NodePort 30080`).
  - Verificar la persistencia física y permisos de los volúmenes `/mnt/data/mysql` y `/mnt/data/minio` bajo carga real.
  - Automatizar mediante Ansible cualquier ajuste de red o configuración en los nodos del clúster.

- **Pareja 2 — Core API y Base de Datos (`02-pareja2-core` y `src/`):**
  - Crear el esquema de tablas en MySQL (`mysql-svc:3306`) para almacenar los metadatos de los archivos subidos.
  - Conectar la API FastAPI con MySQL y con MinIO (`minio-svc.storage.svc.cluster.local:9000`) usando el secreto `s3-credentials`.
  - Implementar los endpoints funcionales de subida (`POST /files`), listado (`GET /files`) y descarga/borrado, además de sondas `livenessProbe` y `readinessProbe`.

- **Pareja 3 — Almacenamiento de Objetos y Seguridad (`03-pareja3-storage`):**
  - Validar la subida, lectura y borrado de objetos sobre el bucket `files` desde la API y controlar límites de tamaño y errores HTTP (`201`, `404`, `500`).
  - Definir `requests`/`limits` de recursos y políticas de red (`NetworkPolicy`) para aislar el acceso a MinIO y MySQL únicamente desde el namespace `core`.
  - Documentar las políticas de retención y el estado del almacenamiento en `docs/`.

- **Pareja 4 — Observabilidad y Pruebas (`04-pareja4-observability`):**
  - Completar los dashboards de Grafana en el Nodo 5 con métricas de los 5 nodos (*Node Exporter*), estado de pods de k3s, almacenamiento (`/mnt/data/*`), MinIO y FastAPI (`/metrics`).
  - Configurar alertas visuales de saturación de disco, CPU/RAM y reinicios de contenedores.
  - Ejecutar la suite de pruebas de carga y resiliencia (k6 / Locust) contra el punto de entrada de HAProxy y documentar los resultados.

### Criterios de Validación (Sprint Review — Jueves 3 dic)
- [ ] Petición externa a través de HAProxy permite subir un archivo (`POST /files` → `201 Created`) y recuperarlo (`GET /files`).
- [ ] El archivo queda almacenado físicamente en `/mnt/data/minio/files` y sus metadatos persisten en MySQL tras reiniciar los pods `mysql-0` o de la API.
- [ ] Todos los despliegues cuentan con `requests`/`limits` definidos y `NetworkPolicy` aplicadas.
- [ ] Cuadro de mandos en Grafana muestra en tiempo real métricas de hardware, k3s, FastAPI y uso de discos `/mnt/data/*`.
- [ ] Informe de pruebas de carga (k6 / Locust) ejecutadas contra HAProxy incorporado en el repositorio.