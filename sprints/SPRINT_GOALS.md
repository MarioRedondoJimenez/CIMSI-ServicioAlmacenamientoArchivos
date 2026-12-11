# Sprint Goals — Proyecto CIMSI

![Estado Proyecto](https://img.shields.io/badge/Sprint_Actual-Sprint_3-16A34A?style=for-the-badge)
![Fechas](https://img.shields.io/badge/Fechas-3_Dic_--_10_Dic-2563EB?style=for-the-badge)

> [!NOTE]
> Este documento recoge la evolución cronológica y el objetivo activo de cada sprint del proyecto. Al finalizar cada **Sprint Review (jueves)**, se actualiza el estado del sprint cerrado y se incorpora el nuevo objetivo.

---

## Resumen de Sprint Goals

| Sprint | Fechas | Estado | Sprint Goal Global |
| :--- | :--- | :--- | :--- |
| **Sprint 1** | 19 nov – 26 nov | ✅ Completado | Tener el clúster k3s operativo en los 5 nodos y los cuatro servicios base (API FastAPI, MySQL, MinIO y Grafana) desplegados y respondiendo de forma aislada. |
| **Sprint 2** | 26 nov – 3 dic | ✅ Completado | Integrar la API FastAPI con MySQL y MinIO para permitir la subida y consulta persistente de archivos, exponer el acceso externo a través de HAProxy y completar el cuadro de mandos y pruebas de carga. |
| **Sprint 3** | 3 dic – 10 dic | 🔄 En curso | Cuantificar la capacidad, la escalabilidad y la disponibilidad del servicio con experimentos reproducibles (modelo USL, fallos controlados y recuperación de datos) y cerrar la memoria final. |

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
- [x] Petición externa a través de HAProxy permite subir un archivo (`POST /files` → `201 Created`) y recuperarlo (`GET /files`).
- [x] El archivo queda almacenado físicamente en `/mnt/data/minio/files` y sus metadatos persisten en MySQL tras reiniciar los pods `mysql-0` o de la API.
- [ ] Todos los despliegues cuentan con `requests`/`limits` definidos y `NetworkPolicy` aplicadas.
- [x] Cuadro de mandos en Grafana muestra en tiempo real métricas de hardware, k3s, FastAPI y uso de discos `/mnt/data/*`.
- [x] Informe de pruebas de carga (k6 / Locust) ejecutadas contra HAProxy incorporado en el repositorio.

---

## Sprint 3: Capacidad, disponibilidad y cierre (3 dic – 10 dic)

### Sprint Goal Global
> **Cuantificar la capacidad, la escalabilidad y la disponibilidad del servicio con experimentos reproducibles (modelo USL, fallos controlados y recuperación de datos) y cerrar la memoria final.**

### Tareas previas (todas las parejas, antes de los experimentos)
- **Pareja 3:** permitir el namespace `monitoring` en la `NetworkPolicy` `minio-allow-core-storage` (puerto `9000`) para no cortar la recogida de métricas de MinIO.
- **Parejas 1 y 4:** repartir el disco de 40 GB del Nodo 5 (`/mnt/data/prometheus`) entre los backups (cuota de 25 GiB) y los datos de Prometheus (`retentionSize`).
- **Pareja 1:** unificar las etiquetas de los nodos (`role.obs` / `role/obs`) y corregir `CONTRATO.md`.
- **Todas:** respetar el calendario de experimentos para que las pruebas de carga y las de fallos no coincidan.

### Compromisos por Pareja

- **Pareja 1 — Infraestructura y alta disponibilidad de la entrada (`01-pareja1-infra`):**
  - Probar el *failover* de HAProxy/Keepalived: detener HAProxy en el Nodo 1 con carga constante y medir el tiempo de conmutación de la IP virtual `192.168.120.160` al Nodo 4 y las peticiones perdidas.
  - Simular la caída de un nodo trabajador y medir el tiempo de reubicación de los pods, con el valor por defecto (`tolerationSeconds: 300`) y con un valor reducido.
  - Preparar y automatizar con Ansible los directorios de backup `/mnt/backups/{mysql,minio}` (permisos y espacio) para la Pareja 3.

- **Pareja 2 — Escalado de la API (`02-pareja2-core` y `src/`):**
  - Escalado horizontal: preparar la API para ejecutarse con 1, 2 y 3 réplicas durante el estudio USL de la Pareja 4.
  - Escalado vertical: definir 2–3 perfiles de `requests`/`limits` de CPU y memoria y medirlos con la Pareja 4.
  - Configurar un `HorizontalPodAutoscaler` por CPU y demostrar que escala bajo carga y vuelve a reducirse.
  - Preparar la API para el *failover* de MySQL (reconexión con `pool_pre_ping` y reintentos) y revisar el tamaño del *pool* de conexiones.

- **Pareja 3 — Protección de datos y rendimiento del almacenamiento (`03-pareja3-storage`):**
  - Backups automáticos: `CronJob` de `mysqldump` hacia `/mnt/backups/mysql` y `CronJob` de `mc mirror` del bucket `files` hacia `/mnt/backups/minio`.
  - Prueba de recuperación ante desastre: borrar datos, restaurar y medir el **RPO** (datos perdidos) y el **RTO** (tiempo de recuperación).
  - Réplica de MySQL: replicación asíncrona `mysql-0` (Nodo 2) → `mysql-1` (Nodo 3) usando el segundo disco `/mnt/data/mysql`, con *failover* manual documentado y medido (en coordinación con la Pareja 2).
  - Benchmark de MinIO con `warp` a distintos tamaños de objeto y niveles de concurrencia, como datos de entrada para el modelo USL de MinIO.

- **Pareja 4 — Estudio de capacidad y observabilidad de los experimentos (`04-pareja4-observability`):**
  - Persistencia de Prometheus en `/mnt/data/prometheus` con `retentionSize` acordado con la Pareja 1.
  - Medir la disponibilidad con *blackbox exporter* (sondeo de `http://192.168.120.160/health` cada 5 s) y añadir un panel de disponibilidad (% de *uptime* y tiempos de caída) para todos los experimentos de fallo.
  - Ampliar el dashboard y las alertas: estado de los `CronJob` de backup, retraso de la réplica de MySQL (opcional, con `mysqld_exporter`) y anotaciones de inicio y fin de cada experimento.
  - Estudio de capacidad con la **Ley Universal de Escalabilidad (USL)**: barrido de concurrencia con k6 (`constant-vus`, N = 1 … 128, sin tiempo de espera), separando lectura y escritura, con 1, 2 y 3 réplicas de la API.
  - Ajustar los parámetros λ, σ y κ, calcular la concurrencia óptima N\* y el rendimiento máximo X_max, y compararlos con el modelo USL de MinIO obtenido con `warp`.
  - Redactar el informe final de capacidad: cuello de botella, aportación de cada réplica, perfiles verticales y HPA.
  - *(Opcional)* Experimentos de caos con Chaos Mesh (eliminación de pods, latencia de red hacia MinIO).

### Criterios de Validación (Entrega final — Jueves 10 dic)
- [ ] La conmutación de HAProxy/Keepalived y la caída de un nodo trabajador están medidas (tiempo de caída y peticiones perdidas) y documentadas.
- [ ] El HPA escala la API bajo carga y la API recupera la conexión tras un *failover* de MySQL sin reiniciar los pods.
- [ ] Existen backups automáticos de MySQL y MinIO y se ha completado una restauración con RPO y RTO medidos.
- [ ] La réplica de MySQL está sincronizada y su *failover* manual está documentado con tiempos.
- [ ] Informe USL con gráficas, parámetros (λ, σ, κ, N\*, X_max) y R² para lectura, escritura, 1–3 réplicas y MinIO.
- [ ] Prometheus conserva sus datos tras reiniciarse y el panel de disponibilidad muestra los experimentos de fallo.
- [ ] Memoria final incorporada en `docs/` y todas las *issues* del sprint cerradas.
