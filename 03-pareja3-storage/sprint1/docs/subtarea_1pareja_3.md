# SUBTAREA 1 PAREJA 3

Lo primero que hemos hecho es crear un directorio y acceder a él en el nodo 5 llamado “pareja3” para mantenernos aislados y organizados los manifiestos de la Pareja 3:

```bash
mkdir pareja3
cd pareja3
```

Redactamos el archivo YAML, en donde definimos el PersistentVolume (PV) apuntando a /mnt/data/minio y el PersistentVolumeClaim (PVC), con un dato importante, añadimos la directiva storageClassName: manual en ambos para forzar el enlazado inmediato:

```bash
ubuntu@TGCIMSI26T06-nodo5:~/pareja3$ nano minio-storage.yaml
```

![Captura del editor nano con el YAML](Imagen1_subtarea1.png)

Desplegamos los recursos en kubernetes, es decir, enviamos el manifiesto al clúster para aprovisionar el volumen físico y registrar la reserva de espacio requerida para el servicio:

```bash
ubuntu@TGCIMSI26T06-nodo5:~/pareja3$ kubectl apply -f minio-storage.yaml
```

![Captura del resultado unchaged/created](Imagen2_subtarea1.png)

Comprobamos el criterio de cierre, por lo tanto verificamos la correcta creación y asignación del almacenamiento persistente, donde se confirma que el sistema devuelve el valor Bound en la columna de estado:

```bash
ubuntu@TGCIMSI26T06-nodo5:~/pareja3$ kubectl get pvc -n storage
```

![Captura del estado Bound](Imagen3_subtarea1.png)
