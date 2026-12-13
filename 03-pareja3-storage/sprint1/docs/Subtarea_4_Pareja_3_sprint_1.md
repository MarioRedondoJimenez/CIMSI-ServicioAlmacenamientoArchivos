# SUBTAREA 4 PAREJA 3

**Credenciales S3 para la API**

## 1. Comprobación del Secret de MinIO

Primero comprobamos que el Secret minio-root-credentials ya está creado en storage. Vamos a usar su usuario y contraseña para que la API se pueda conectar a MinIO.

```bash
kubectl describe secret minio-root-credentials -n storage
```

## 2. Plantilla s3-credentials.yaml.tmpl

Creamos una plantilla para generar el Secret s3-credentials en core, que es donde está la API. Usamos los nombres S3_ACCESS_KEY y S3_SECRET_KEY porque son los que espera la configuración del repositorio.

```bash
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

## 3. Creación del Secret

Con la plantilla generamos el Secret y lo aplicamos. Así se copian los valores del Secret de MinIO sin escribir las claves a mano. Nos sale unchanged porque ya estaba creado con esos valores.

```bash
kubectl get secret minio-root-credentials -n storage -o go-template-file=~/pareja3/s3-credentials.yaml.tmpl | kubectl apply -f -
```

![Captura 1](capturas/sprint1_subtarea4_01.png)

## 4. Comprobación

Por último comprobamos que s3-credentials está en core y tiene los dos campos que necesita la API.

```bash
kubectl get secret s3-credentials -n core
kubectl describe secret s3-credentials -n core
```

![Captura 2](capturas/sprint1_subtarea4_02.png)

**Resultados:**

Secret s3-credentials creado en core con S3_ACCESS_KEY y S3_SECRET_KEY  
Falta que la Pareja 2 confirme que la API usa estas credenciales (tarea #12)

**Incidencias:**

Al principio pusimos ACCESS_KEY y SECRET_KEY, pero la API esperaba S3_ACCESS_KEY y S3_SECRET_KEY. Los cambiamos y al aplicarlo salió configured.

Al lanzar el comando desde Windows por SSH salía un error de permisos con /etc/rancher/k3s/k3s.yaml. Lo solucionamos entrando primero al nodo 5 y ejecutándolo dentro.

![Captura 3](capturas/sprint1_subtarea4_03.png)

![Captura 4](capturas/sprint1_subtarea4_04.png)

![Captura 5](capturas/sprint1_subtarea4_05.png)

![Captura 6](capturas/sprint1_subtarea4_06.png)
