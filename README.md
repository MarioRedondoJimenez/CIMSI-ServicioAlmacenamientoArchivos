# CIMSI — Nube Privada de Almacenamiento

Proyecto grupal (8 personas, 4 parejas) desplegado con IaC (Ansible + k3s + MinIO + MySQL + FastAPI + Observabilidad).

## Estructura del Repositorio

- `src/` — Código fuente de la API REST (FastAPI), su `Dockerfile` y los manifiestos de k3s (`src/k8s/`).
- `01-pareja1-infra/` — Aprovisionamiento base, discos, k3s, etiquetas de nodos y *load balancer* HAProxy.
- `02-pareja2-core/` — Despliegue en k3s de MySQL y FastAPI.
- `03-pareja3-storage/` — Clúster MinIO en k3s, buckets y credenciales S3.
- `04-pareja4-observability/` — Monitorización (Nodo 5), pruebas de carga y Chaos Mesh.
- `docs/` — Diagramas, arquitectura y memoria final.

## Reglas de Trabajo (Git & Scrumban)

1. **Prohibido subir directo a `main`:** Cada pareja trabaja en su rama (`feat/p1-infra`, `feat/p2-core`, `feat/p3-storage`, `feat/p4-observability`).
2. **Pull Requests obligatorios:** Todo cambio hacia `main` pasa por PR revisado por al menos otro miembro.
3. **Respetar `CONTRATO.md`:** Cualquier cambio en rutas, DNS internos, puertos o secretos se acuerda antes entre las 4 parejas.
4. **Sprints:** Sprint 1 (19–26 nov: Base & IaC offline) | Sprint 2 (26 nov–3 dic: Integración E2E) | Sprint 3 (3–8 dic: Caos y entrega).
