# SUBTAREA 2 PAREJA 3

1.  Primero creamos el secret, que es donde se guardan los datos privados, donde guardamos el usuario(admin) y la contraseña de administrador de MinIO, en el namespace storage. Luego comprobamos que el Secret existe:

```bash
ubuntu@TGCIMSI26T06-nodo5:~/pareja3$ kubectl create secret generic minio-root-credentials -n storage --from-literal=MINIO_ROOT_USER=admin --from-literal=MINIO_ROOT_PASSWORD='********'
ubuntu@TGCIMSI26T06-nodo5:~/pareja3$ kubectl get secret minio-root-credentials -n storage
```

![Captura](Imagen1_subtarea2.png)

2.  Ahora redactamos el Deployment(le dice a k3s como tiene que ser MinIO). Importante: qué imagen usar(de dónde se descarga MinIO); coger el usuario y la contraseña del Secret de antes; guardar los archivos en el PVC; el nodeSelector lo ponemos para que se ejecute en el nodo1(donde está PVC):

```bash
ubuntu@TGCIMSI26T06-nodo5:~/pareja3$ nano minio-deployment.yaml
```

![Captura](Imagen2.1_subtarea2.png)

![Captura](Imagen2.2_subtarea2.png)

3.  Aplicamos el manifiesto, entregamos el archivo al clúster para que k3s cree MinIO tal y como lo hemos descrito:

```bash
ubuntu@TGCIMSI26T06-nodo5:~/pareja3$ kubectl apply -f minio-deployment.yaml
```

![Captura](Imagen3_subtarea2.png)

4.  En el criterio de cierre comprobamos que MinIO esté funcionando(Running y 1/1):

```bash
ubuntu@TGCIMSI26T06-nodo5:~/pareja3$ kubectl get pods -n storage -o wide
```

![Captura](Imagen4_subtarea2.png)

## Incidencias encontradas

1.  MinIO ha retirado la imagen minio/minio y ya no se puede descargar, por eso salía ImagePullBackOff. Entonces usamos una copia exacta de la imagen oficial scnd/minio-mirror:

```bash
ubuntu@TGCIMSI26T06-nodo5:~/pareja3$ kubectl describe pod -n storage -l app=minio
```

![Captura](Imagen5.1_subtarea2.png)

![Captura](Imagen5.2_subtarea2.png)

2.  Después el pod arrancaba y se cerraba enseguida, lo que fallaba era el script que arranca MinIO. Entonces la solución fue añadir command /usr/bin/minio, que arranca MinIO directamente:

```bash
ubuntu@TGCIMSI26T06-nodo5:~/pareja3$ kubectl logs -n storage deploy/minio-deployment
```

![Captura](Imagen6_subtarea2.png)

