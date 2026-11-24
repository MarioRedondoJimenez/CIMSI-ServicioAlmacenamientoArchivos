# Subtarea 4 — Credenciales S3 centralizadas

Tarea asociada a la issue #12.

Se ha creado el Secret `s3-credentials` en el namespace `core` para proporcionar a FastAPI las credenciales actuales de MinIO.

La plantilla `s3-credentials.yaml.tmpl` obtiene los valores del Secret `minio-root-credentials`, ubicado en `storage`.

| Campo de destino | Campo de origen |
|---|---|
| S3_ACCESS_KEY | MINIO_ROOT_USER |
| S3_SECRET_KEY | MINIO_ROOT_PASSWORD |

Para reproducir la creación se necesita el namespace `core`, el Secret de origen y acceso al clúster mediante `kubectl`.

Desde la raíz del repositorio, en una sesión con `kubectl` configurado para el clúster, ejecutar el siguiente comando completo en una sola línea.

```bash
kubectl get secret minio-root-credentials -n storage -o go-template-file=03-pareja3-storage/sprint1/s3-credentials.yaml.tmpl | kubectl apply -f -
```

El comando rellena la plantilla con los valores Base64 existentes y aplica el manifiesto generado directamente a Kubernetes.

Para comprobar el resultado, ejecutar los siguientes comandos.

```bash
kubectl get secret s3-credentials -n core
kubectl describe secret s3-credentials -n core
```

En Concordia se comprobó la existencia del Secret de tipo `Opaque` con dos campos, `S3_ACCESS_KEY` y `S3_SECRET_KEY`.

También se probó la plantilla copiada en `~/pareja3/s3-credentials.yaml.tmpl` desde la sesión interactiva del nodo 5. Al aplicarla de nuevo, Kubernetes devolvió el siguiente resultado.

```text
secret/s3-credentials unchanged
```

La ejecución directa mediante un comando SSH remoto intentó utilizar `/etc/rancher/k3s/k3s.yaml` y devolvió un error de permisos. La prueba se completó entrando primero al nodo 5 por SSH y ejecutando el comando desde su sesión interactiva, donde `kubectl` tenía acceso al clúster.

Queda pendiente la confirmación de la pareja 2 de que FastAPI puede cargar y utilizar las credenciales.
