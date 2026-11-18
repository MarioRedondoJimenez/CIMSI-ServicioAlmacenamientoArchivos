# Sprint Goals — Proyecto CIMSI

![Sprint Activo](https://img.shields.io/badge/Sprint_Activo-Sprint_1-16A34A?style=for-the-badge)
![Fechas](https://img.shields.io/badge/Fechas-19_Nov_--_26_Nov-2563EB?style=for-the-badge)

> [!IMPORTANT]
> Este documento recoge exclusivamente el **Sprint Goal activo**. Al finalizar cada Sprint Review (jueves), se añadirá el objetivo del siguiente sprint en función del estado real del sistema.

---

## Sprint 1: Cimientos y despliegue base (19 nov – 26 nov)

### Sprint Goal Global (Todo el equipo)
> **Tener el clúster k3s operativo en los 5 nodos y los cuatro servicios base (API FastAPI, MySQL, MinIO y Grafana) desplegados y respondiendo de forma aislada.**

### Compromisos por Pareja

* **Pareja 1 — Infraestructura (`01-pareja1-infra`):**
  * Configurar inventario Ansible y acceso SSH sin contraseña a los 5 nodos.
  * Formatear y montar los discos de 20 GB en `/mnt/data/minio` y `/mnt/data/mysql`.
  * Desplegar el clúster k3s y etiquetar cada nodo según su rol (`edge`, `db`, `app`, `storage`, `obs`).

* **Pareja 2 — Core API y Base de Datos (`02-pareja2-core` y `api/`):**
  * Crear el esqueleto de la API en FastAPI (`/health`, `/files`, `/metrics`) y su `Dockerfile`.
  * Desplegar MySQL en k3s con su `PersistentVolume` y servicio interno `mysql-svc`.
  * Desplegar la API FastAPI en k3s expuesta a través de `NodePort 30080`.

* **Pareja 3 — Almacenamiento de Objetos (`03-pareja3-storage`):**
  * Configurar los `PersistentVolumes` sobre `/mnt/data/minio` y desplegar MinIO.
  * Exponer el servicio `minio-svc` en el namespace `storage` (puerto `9000`).
  * Ejecutar el *Job* de inicialización de buckets y crear el `Secret` `s3-credentials` en el namespace `core`.

* **Pareja 4 — Observabilidad y Pruebas (`04-pareja4-observability`):**
  * Desplegar Prometheus y Grafana en el Nodo 5.
  * Configurar la recolección de métricas de hardware de los nodos (*Node Exporter*) y del endpoint `/metrics` de FastAPI.
  * Preparar la estructura base y los primeros scripts de pruebas de carga (k6 / Locust).

### Criterios de Validación (Sprint Review — Jueves 26 nov)
- [ ] `kubectl get nodes --show-labels` muestra los 5 nodos en estado `Ready` con sus etiquetas asignadas.
- [ ] Petición `GET` al puerto `30080/health` responde `200 OK` y `/metrics` expone métricas de Prometheus.
- [ ] Servicio `mysql-svc` accesible dentro del clúster con volumen persistente montado.
- [ ] Servicio `minio-svc` activo en puerto `9000` con el bucket inicial creado y `s3-credentials` disponible en `core`.
- [ ] Panel web de Grafana accesible mostrando métricas activas de Prometheus.
