# SUBTAREA 5 PAREJA 3

1. Primero comprobamos que MinIO seguía funcionando y que teníamos el Secret con sus credenciales en el namespace `storage`. El pod aparecía en `Running`, con `1/1`, y el Service `minio-svc` exponía el puerto `9000`:

```bash
kubectl get pods,svc -n storage
kubectl get secret minio-root-credentials -n storage
```

2. Después buscamos el nombre del bucket que utiliza la API, para crear el mismo. En el ConfigMap `api-config`, dentro de `core`, encontramos `S3_BUCKET=files`. También vimos que `S3_AUTO_CREATE_BUCKET` estaba en `true`, por lo que el bucket podía existir ya:

```bash
kubectl get configmap api-config -n core \
  -o go-template='{{range $k, $v := .data}}{{printf "%s=%s\n" $k $v}}{{end}}' \
  | grep -Ei '^[^=]*bucket[^=]*='
```

![Configuración del bucket files en el ConfigMap de la API](capturas/subtarea5-configuracion-bucket.png)

3. Preparamos el archivo `minio-bucket-job.yaml` para crear el Job `minio-init-bucket` en `storage`. La versión que dejamos funcionando utiliza la imagen `quay.io/minio/aistor/mc:RELEASE.2026-09-19T15-24-59Z` y ejecuta el cliente `mc` directamente.

Primero se ejecuta el contenedor inicial `configure-minio`, que configura la conexión a `http://minio-svc:9000` utilizando los campos `MINIO_ROOT_USER` y `MINIO_ROOT_PASSWORD` del Secret `minio-root-credentials`. Después se ejecuta `create-bucket`, que crea `files` si todavía no existe.

Los dos comparten la carpeta `/mc-config` mediante un volumen temporal `emptyDir`. Así el segundo puede utilizar la conexión que ha preparado el primero. En el contenedor principal dejamos estos argumentos:

```yaml
command: ["mc"]
args:
  - "--config-dir"
  - "/mc-config"
  - "mb"
  - "--ignore-existing"
  - "minio/files"
```

Con `--ignore-existing` el Job también puede terminar correctamente si el bucket ya estaba creado. Las credenciales se toman del Secret, sin escribir sus valores en el manifiesto.

4. Para aplicar la versión corregida, eliminamos el Job anterior y volvimos a crearlo con el archivo que teníamos guardado en `~/pareja3`. Después esperamos a que terminara y revisamos su estado y los logs:

```bash
kubectl delete job minio-init-bucket -n storage
kubectl apply -f ~/pareja3/minio-bucket-job.yaml
kubectl wait --for=condition=complete job/minio-init-bucket \
  -n storage --timeout=180s
kubectl get jobs,pods -n storage
kubectl logs -n storage job/minio-init-bucket --all-containers=true
```

El Job terminó en `Complete`, con `1/1`, y su pod apareció en `Completed`. En los logs vimos `Bucket created successfully` para `minio/files` y la confirmación de que se había añadido el alias `minio`.

![Job completado y confirmación del bucket files en los logs](capturas/subtarea5-job-completado.png)

5. Para comprobar la subida de archivos utilizamos la API que ya estaba desplegada. Consultamos su Service y vimos que `file-storage-api` estaba publicado como NodePort en el puerto `30080`:

```bash
kubectl get svc -n core
```

Con Tailscale conectado, abrimos `http://100.97.131.86:30080/docs` desde nuestro ordenador. Esta página es Swagger, la interfaz de pruebas de la API, y permite llamar a sus operaciones directamente.

6. Desplegamos `POST /files`, pulsamos `Try it out`, seleccionamos `Documento de prueba.txt` y ejecutamos la petición. La API respondió con `201` y devolvió los datos del archivo: 20 bytes, tipo `text/plain` y la clave de almacenamiento `files/e5da6625-a875-457f-81fb-bbe5f3d1ab0c`.

Con esta prueba comprobamos que la API podía subir el archivo sin el error de `Bucket not found`.

![Subida del archivo de prueba desde Swagger con respuesta 201](capturas/subtarea5-subida-api-201.png)

## Incidencias encontradas

1. Al principio utilizamos la imagen `minio/mc`, pero el pod quedó en `ImagePullBackOff`. En los eventos aparecían los errores `pull access denied` e `insufficient_scope: authorization failed`. Cambiamos la referencia por la imagen oficial del cliente disponible en Quay y fijamos su versión en el YAML.

2. Con la nueva imagen la descarga funcionó, pero los contenedores terminaron en `Error`. Los logs mostraban `Fatal glibc error: CPU does not support x86-64-v2`.

![Error de compatibilidad de CPU al ejecutar el Job](capturas/subtarea5-error-cpu.png)

Para comprobar si podíamos ejecutar el cliente sin pasar por `/bin/sh`, lanzamos esta prueba:

```bash
kubectl run mc-cpu-test -n storage \
  --image=quay.io/minio/aistor/mc:RELEASE.2026-09-19T15-24-59Z \
  --restart=Never --rm -i --command -- mc --version
```

La prueba mostró la versión de `mc` y terminó correctamente. Por eso adaptamos el Job para ejecutar `mc` directamente, separando la configuración del alias y la creación del bucket en los dos contenedores descritos en el paso 3. Al volver a aplicarlo, el Job terminó correctamente.

![Comprobación del cliente mc ejecutado directamente en el nodo 5](capturas/subtarea5-prueba-mc.png)

Quedan comprobadas las dos condiciones técnicas de la tarea #13: el Job finaliza correctamente y la API permite subir archivos al bucket `files` sin errores de bucket inexistente.
