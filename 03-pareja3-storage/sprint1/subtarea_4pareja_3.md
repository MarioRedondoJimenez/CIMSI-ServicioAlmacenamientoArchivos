# SUBTAREA 4 PAREJA 3

1. Primero comprobamos el Secret `minio-root-credentials`, que ya estaba creado en el namespace `storage`. Vamos a reutilizar el usuario y la contraseña que contiene para que la API pueda conectarse a MinIO:

```bash
kubectl describe secret minio-root-credentials -n storage
```

2. Después preparamos el archivo `s3-credentials.yaml.tmpl`. Es una plantilla para crear el Secret `s3-credentials` en el namespace `core`, que es donde lo necesita la API. Ponemos los nombres `S3_ACCESS_KEY` y `S3_SECRET_KEY` para que coincidan con los que utiliza la configuración del repositorio:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: s3-credentials
  namespace: core
type: Opaque
data:
  S3_ACCESS_KEY: {{ index .data "MINIO_ROOT_USER" }}
  S3_SECRET_KEY: {{ index .data "MINIO_ROOT_PASSWORD" }}
```

3. Con la plantilla preparada, generamos el manifiesto y lo aplicamos al clúster. Así pasamos los valores en Base64 del Secret de MinIO al que necesita la API, sin copiar las claves a mano. Para hacerlo desde la raíz del repositorio, en una sesión con acceso a Kubernetes, utilizamos este comando:

```bash
kubectl get secret minio-root-credentials -n storage \
  -o go-template-file=03-pareja3-storage/sprint1/s3-credentials.yaml.tmpl \
  | kubectl apply -f -
```

En la prueba del nodo 5 teníamos la plantilla en `~/pareja3/s3-credentials.yaml.tmpl`, por lo que usamos esa ruta. Al volver a aplicarla apareció `secret/s3-credentials unchanged`, porque el Secret ya estaba creado con esos mismos valores:

![Aplicación de la plantilla desde la sesión del nodo 5](capturas/subtarea_4_01_aplicacion.png)

4. Por último, comprobamos que `s3-credentials` aparece en el namespace `core` y contiene los dos campos que necesita la API. Al describirlo vemos `S3_ACCESS_KEY` y `S3_SECRET_KEY`, con 5 y 16 bytes respectivamente:

```bash
kubectl get secret s3-credentials -n core
kubectl describe secret s3-credentials -n core
```

![Comprobación del Secret s3-credentials y sus dos campos](capturas/subtarea_4_02_secret.png)

## Incidencias encontradas

1. Al principio habíamos usado los nombres `ACCESS_KEY` y `SECRET_KEY`. Al revisar la configuración del repositorio vimos que la API esperaba `S3_ACCESS_KEY` y `S3_SECRET_KEY`, así que los cambiamos. En esta captura se ven los nombres ya corregidos, sin mostrar los valores de las credenciales:

![Nombres de los campos corregidos en el archivo de credenciales](capturas/subtarea_4_03_campos.png)

Después volvimos a aplicar el manifiesto y apareció `secret/s3-credentials configured`, indicando que el Secret se había actualizado:

![Actualización del Secret después de corregir los nombres](capturas/subtarea_4_04_configured.png)

2. También nos salió un error de permisos al intentar ejecutar el comando desde Windows mediante SSH. El mensaje indicaba que no se podía leer el archivo `/etc/rancher/k3s/k3s.yaml`:

![Error de permisos al ejecutar el comando desde Windows mediante SSH](capturas/subtarea_4_05_error_ssh.png)

Entramos primero por SSH al nodo 5 y ejecutamos el comando dentro de esa sesión. De esta forma funcionó y volvió a aparecer `secret/s3-credentials unchanged`:

![Ejecución correcta dentro de la sesión del nodo 5](capturas/subtarea_4_01_aplicacion.png)

Con esto hemos comprobado que el Secret está creado y contiene los campos esperados. Queda pendiente que la Pareja 2 confirme que la API puede cargar y utilizar estas credenciales para completar el criterio de cierre de la tarea #12.
