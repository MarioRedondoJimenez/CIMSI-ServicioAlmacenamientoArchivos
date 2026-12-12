# SUBTAREA 5 PAREJA 3

**Retención y estado del almacenamiento**

## 1. Revisión del volumen

Primero miramos el PVC de MinIO. minio-pvc está Bound al volumen minio-pv, con 20Gi y política Retain.

```bash
kubectl -n storage get pvc -o wide
kubectl get pv
```

![Captura 1](capturas/sprint2_subtarea5_01.png)

## 2. Disco en el nodo 1

Entramos por SSH al nodo 1 y miramos el espacio de /mnt/data/minio. Es el disco /dev/sdb en ext4, con 20G en total y solo un 1% usado.

```bash
df -h /mnt/data/minio
sudo du -sh /mnt/data/minio
findmnt -T /mnt/data/minio -o SOURCE,TARGET,FSTYPE
```

![Captura 2](capturas/sprint2_subtarea5_02.png)

## 3. Consulta del bucket files

Desde la API, con un pequeño script de Python y boto3, que ya venía instalado, listamos los objetos del bucket y miramos el versionado y las reglas de caducidad. Hay un archivo de 20 bytes, el versionado está sin activar y no hay reglas de caducidad.

![Captura 3](capturas/sprint2_subtarea5_03.png)

## 4. Cómo se conservan los datos

Con esta configuración los archivos no se borran solos. Si se borra un objeto, como no hay versionado, se pierde para siempre. Retain solo protege el volumen si se borra el PVC, no recupera archivos borrados ni sustituye a una copia de seguridad.

**Resultados:**

Volumen -> 20Gi, Retain, 1% usado  
Bucket files -> 1 archivo de 20 bytes  
Versionado -> sin activar  
Caducidad -> sin reglas

**Incidencias:**

No borramos el PVC para probar Retain, para no arriesgar los datos.
