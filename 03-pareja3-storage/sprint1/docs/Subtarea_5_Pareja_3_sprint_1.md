# SUBTAREA 5 PAREJA 3

**Job para crear el bucket de MinIO**

## 1. Comprobación de MinIO y del bucket

Primero comprobamos que el pod de MinIO está en Running y que minio-svc expone el puerto 9000. Después miramos en el ConfigMap api-config qué bucket usa la API y vemos S3_BUCKET=files.

```bash
kubectl get pods,svc -n storage
kubectl get configmap api-config -n core -o go-template='{{range $k, $v := .data}}{{printf "%s=%s\n" $k $v}}{{end}}' | grep -Ei '^[^=]*bucket[^=]*='
```

![Captura 1](capturas/sprint1_subtarea5_01.png)

## 2. Creación del Job

Creamos minio-bucket-job.yaml con el Job minio-init-bucket en storage. Tiene un contenedor inicial que configura la conexión a minio-svc con el Secret minio-root-credentials y otro que crea el bucket files con mb --ignore-existing, así no falla si ya existe.

```bash
kubectl delete job minio-init-bucket -n storage
kubectl apply -f ~/pareja3/minio-bucket-job.yaml
kubectl wait --for=condition=complete job/minio-init-bucket -n storage --timeout=180s
kubectl logs -n storage job/minio-init-bucket --all-containers=true
```

![Captura 2](capturas/sprint1_subtarea5_02.png)

## 3. Prueba de subida desde la API

Con Tailscale conectado abrimos Swagger en http://100.97.131.86:30080/docs. En POST /files subimos un archivo de prueba y la API responde 201, sin el error de Bucket not found.

![Captura 3](capturas/sprint1_subtarea5_03.png)

**Resultados:**

Job minio-init-bucket -> Complete 1/1  
Logs -> Bucket created successfully  
Subida desde la API -> 201

**Incidencias:**

Con la imagen minio/mc el pod se quedaba en ImagePullBackOff. La cambiamos por quay.io/minio/aistor/mc:RELEASE.2026-09-19T15-24-59Z.

Con la nueva imagen salía CPU does not support x86-64-v2. Probamos a ejecutar mc directamente sin /bin/sh y funcionó, así que dejamos el Job así.

![Captura 4](capturas/sprint1_subtarea5_04.png)

![Captura 5](capturas/sprint1_subtarea5_05.png)
