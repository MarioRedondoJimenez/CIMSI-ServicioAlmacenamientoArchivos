# Planificación Global de Sprints — Proyecto CIMSI

![Metodología](https://img.shields.io/badge/Metodologia-Scrumban-2563EB?style=flat-square)
![Duración](https://img.shields.io/badge/Cadencia-Sprints_Semanales_(Jueves)-0D9488?style=flat-square)
![Entrega Final](https://img.shields.io/badge/Cierre_Proyecto-10_Diciembre-DC2626?style=flat-square)

Hoja de ruta general dividida en **3 sprints semanales** (de jueves a jueves) para construir, integrar y validar la plataforma distribuida de almacenamiento de archivos entre las **4 parejas** del equipo.

## Resumen de Sprints e Hitos

| Sprint | Fechas | Enfoque principal | Entregable en Sprint Review (Jueves) | Estado |
| :--- | :--- | :--- | :--- | :---: |
| **Sprint 1** | **19 nov – 26 nov** | Cimientos y despliegue aislado | Clúster k3s levantado en los 5 nodos + API, MySQL, MinIO y Grafana funcionando por separado | ✅ Completado |
| **[Sprint 2](./SPRINT_GOALS.md)** | **26 nov – 3 dic** | Integración *end-to-end* y métricas | Subida y descarga real de archivos desde la API guardando metadatos en MySQL y binarios en MinIO + balanceo HAProxy y dashboards en Grafana | ✅ Completado |
| **Sprint 3** | **3 dic – 10 dic** | Resiliencia, estrés y cierre | Pruebas de carga concurrente, simulación de caída de nodo sin pérdida de datos y documentación final cerrada | 🟢 Activo |

---

## Distribución de Responsabilidades por Pareja

| Pareja | Área / Directorio | Responsabilidad técnica a lo largo de los 3 sprints |
| :--- | :--- | :--- |
| **Pareja 1** | Infraestructura (`01-pareja1-infra`) | Automatización con Ansible, particionado/montaje de discos en `/mnt/data`, despliegue de k3s, *load balancer* HAProxy, backups y pruebas de caída de nodos. |
| **Pareja 2** | Core API y BD (`02-pareja2-core`, `src/`) | Desarrollo de API en FastAPI, despliegue de MySQL con persistencia, integración S3/MySQL, validación de errores y optimización de streaming. |
| **Pareja 3** | Almacenamiento (`03-pareja3-storage`) | Despliegue de MinIO sobre `/mnt/data/minio`, exposición de `minio-svc`, gestión de buckets, credenciales (`Secret`), cuotas y tolerancia a fallos. |
| **Pareja 4** | Observabilidad y QA (`04-pareja4-observability`) | Despliegue de Prometheus y Grafana en Nodo 5, scraping de métricas, dashboards, alertas y ejecución de baterías de pruebas de carga (k6 / Locust). |
