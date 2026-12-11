# Documentación Nodos, Namespaces, Etiquetas y Rutas

## 1. Tabla de nodos, etiquetas y rutas

| Nodo | Hostname | IP Interna | Etiquetas k3s | Grupos Ansible | Rutas `/mnt/data/*` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Nodo 1** | `tgcimsi26t06-nodo1` | `192.168.120.141` | `nodo=1`, `role.app=true`, `role.haproxy=true`, `role.storage=true` | `haproxy`, `storage`, `app` | `/mnt/data/minio` (`20G`, `/dev/sdb`) |
| **Nodo 2** | `tgcimsi26t06-nodo2` | `192.168.120.145` | `nodo=2`, `role.app=true`, `role.db=true`, `role.storage=true` | `storage`, `db`, `app` | `/mnt/data/minio` (`20G`, `/dev/sdb`), `/mnt/data/mysql` (`20G`, `/dev/sdc`) |
| **Nodo 3** | `tgcimsi26t06-nodo3` | `192.168.120.149` | `nodo=3`, `role.app=true`, `role.db=true`, `role.storage=true` | `storage`, `db`, `app` | `/mnt/data/minio` (`20G`, `/dev/sdb`), `/mnt/data/mysql` (`20G`, `/dev/sdc`) |
| **Nodo 4** | `tgcimsi26t06-nodo4` | `192.168.120.153` | `nodo=4`, `role.app=true`, `role.haproxy=true`, `role.storage=true` | `haproxy`, `storage`, `app` | `/mnt/data/minio` (`20G`, `/dev/sdb`) |
| **Nodo 5** | `tgcimsi26t06-nodo5` | `192.168.120.157` | `nodo=5`, `role.obs=true` (`control-plane`) | `obs` | `/mnt/data/prometheus` (`40G`, `/dev/sdb`) |

## 2. Espacios de nombres del cluster

- **`core`**: Los componentes principales y servicios base de la aplicación.
- **`storage`**: Recursos y volúmenes/servicios de almacenamiento.
- **`monitoring`**: Monitorización (relacionado con el rol `role.obs=true` en el Nodo 5).

