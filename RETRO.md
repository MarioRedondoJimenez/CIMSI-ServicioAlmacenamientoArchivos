# Retrospectivas Semanales (Scrumban)
 
## Sprint 1 (19 nov – 26 nov)
- **Qué fue bien:** La reunión de revisión y el cierre del sprint fueron muy fluidos; se desplegó y validó toda la infraestructura base del clúster k3s en los 5 nodos junto con los servicios aislados (FastAPI, MySQL, MinIO y Grafana).
- **Qué mejorar:** Falta de sincronización entre los ritmos de trabajo de las parejas, ya que algunas comenzaron y terminaron sus tareas mucho antes que otras.
- **Acciones para Sprint 2:**
  - **Sincronización del equipo:** Marcar hitos intermedios comunes y acordar los contratos técnicos (rutas, puertos y secretos) desde el inicio para avanzar en paralelo sin esperas.
  - **Objetivos técnicos:** Conectar la API FastAPI con MySQL y MinIO para subir y consultar archivos de forma persistente, publicar el acceso externo mediante HAProxy y completar los paneles de Grafana junto con las pruebas de carga.
 
## Sprint 2 (26 nov – 3 dic)
- **Qué fue bien:** El servicio funciona de extremo a extremo: los archivos se suben, consultan, descargan y borran de manera satisfactoria. La observabilidad quedó completa y definida como código, lo que permitió analizar con datos las pruebas de carga. Además, se aplicaron las `NetworkPolicy` de MySQL y MinIO y se prepararon los directorios de backup en el Nodo 5.
- **Qué mejorar:**
  - **Cambios sin revisar el impacto en otras parejas:** por ejemplo, el Service `minio-svc` no tenía etiquetas para su monitorización y la `NetworkPolicy` de MinIO no contemplaba el acceso desde `monitoring`.
  - **Estructura de carpetas distinta en cada pareja** (`archivos/sprint2`, `Sprint2/filesSprint2`, `sprint2/files`…), lo que dificulta encontrar la documentación y enlazarla.
- **Acciones para Sprint 3:**
  - **Revisión de impacto entre parejas:** asegurar que las acciones de una pareja dentro de la infraestructura de servidores no afecten al trabajo del resto sin previo aviso.
  - **Refactorizar el repositorio:** poner una estructura en común en la carpeta de cada pareja para mejorar la legibilidad del proyecto.
  - **Objetivos técnicos:** cuantificar la capacidad y la escalabilidad del servicio con la Ley Universal de Escalabilidad (USL), medir la disponibilidad ante fallos controlados, implantar backups con restauración medida (RPO/RTO) y la réplica de MySQL, y cerrar la memoria final.
 
## Sprint 3 (3 dic – 10 dic)
- **Qué fue bien:** Todos los experimentos de disponibilidad y capacidad se realizaron y quedaron documentados con datos medidos. La conmutación de HAProxy/Keepalived se midió con scripts reproducibles y tres repeticiones, y la caída de un nodo trabajador se comparó con el `tolerationSeconds` por defecto y con uno reducido; los resultados se reflejaron en el panel de disponibilidad de Grafana. Se implantaron los backups automáticos de MySQL y MinIO, con prueba de recuperación ante desastre y réplica de MySQL con su *failover* manual documentado. La API quedó preparada para escalar con HPA y para recuperar la conexión tras un *failover* de MySQL, y se completó el informe de capacidad con el modelo USL. Prometheus mantiene sus datos tras los reinicios y la cuota de 25 GiB para backups en el Nodo 5 quedó automatizada con Ansible. Además, las ventanas de experimentos coordinadas entre parejas evitaron que las pruebas de carga y las de fallos se solaparan.
