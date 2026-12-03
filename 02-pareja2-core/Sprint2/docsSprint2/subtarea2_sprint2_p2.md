## Spring 2, Pareja 2, Tarjeta 2:
# Conectar la API con MySQL y MinIO


Esta tarea busca comprobar que la API FastAPI está conectada con MySQL  y con MinIO, de modo que cada archivo subido guarde su contenido en MinIO y sus metadatos en MySQL.

Los despliegues de la API y de SQL fueron hechos en el sprint1.

Para comprobarlo, hemos subido un archivo de prueba y estudiado su recorrido:

```
curl ──► NodePort 30080 ──► API (pod) ──┬──► MinIO ──► objeto en /mnt/data/minio
                                        └──► MySQL ──► metadatos asociados en la Base de Datos
```

**Desde el nodo 5:** 

### Verificacion de lo necesasario para en funcionamiento de la API:

Hay que asegurarse de que todo lo que necesita la API para conectarse está en orden:

- **Secrets y configuracion:**

```bash
kubectl get secret,configmap -n core
```
- **Comprobar que los 3 pods** de la API estan activos y en distintos nodos para que haya redundancia. Y ver que SQL está corriendo:

```bash
kubectl get pods -n core -o wide
```

- **Mirar los logs de la API**

Se descarta todo menos el final para ver si ha acabado correctamente:

```bash
kubectl logs file-storage-api-6cd889b969-7njzp -n core --tail=30
```
Debe salir algo como:

```
            ·
            ·
INFO:     10.42.3.1:51568 - "GET /health HTTP/1.1" 200 OK
INFO:     10.42.2.0:23342 - "GET /health HTTP/1.0" 200 OK
            ·
            ·
```

### Verificacion la existencia y la salud de MinIO:

Hay que identificar si MinIO está en marcha, si el Job que crea el bukect (realizado por la pareja 3 en el sprint1) ha funcionado correctamente y en que nodo se encuentra puesto que los archivos se guardan en el disco del nodo.

```bash
kubectl get pods -n storage
kubectl get pods -n storage -o wide
```

```
NAME                                READY   STATUS      RESTARTS   AGE    NODE
minio-deployment-7fb4989d47-wcpvb   1/1     Running     0          9h     tgcimsi26t06-nodo1
minio-init-bucket-lx8zg             0/1     Completed   0          5d7h   tgcimsi26t06-nodo5
```
- Se puede ver que `minio` está activo en el nodo 1
- Se puede ver que el Job que inicia el bucket está parado porque ha termiando con exito.
  
### Subida de un Archivo de Prueba:

Al subir un fichero al Drive, la API almacena el contenido en MinIO y guarda los metadatos en la base de datos.
Si MinIO o SQL fallan, la consola devuelve el codigo `503`

```bash
echo "prueba sprint 2" > prueba.txt
curl -i -F "file=@prueba.txt" http://192.168.120.145:30080/files
```

```
HTTP/1.1 201 Created
server: uvicorn
content-type: application/json
location: /files/9e866710-52be-4b68-99d0-e2f05fad7716

{"id":"9e866710-52be-4b68-99d0-e2f05fad7716","original_name":"prueba.txt","size":16,"content_type":"text/plain","sha256":"1c0b6094184027bfd27b78c0e7e70b4f00b94aaae07f254232c495d2cbfeef9d","storage_key":"files/9e866710-52be-4b68-99d0-e2f05fad7716","uploaded_at":"2026-12-01T08:59:40.571420Z"}
```


Una vez se ha devuelto un codigo pisitivo, se procede a comprobar los procesos internos de la subida. 

**Lado de MySQL**

Se hace un `SELECT` a la base de batos mediante el pod de MySQL:

```bash
kubectl exec -n core mysql-0 -- sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" files -e "SELECT id, original_name, size, storage_key FROM files;"' 2>/dev/null
```
Con esto, se quiere comprobar que los metadatos del nuevo archivo se han guardado correctamente incluyndo el ID que debe ser el mismo que ha mostrado la respuesta de la API


```
id                                original_name            size  storage_key
9e86671052be4b6899d0e2f05fad7716  prueba.txt               16    files/9e866710-52be-4b68-99d0-e2f05fad7716
e5da6625a875457f81fbbbe5f3d1ab0c  Documento de prueba.txt  20    files/e5da6625-a875-457f-81fb-bbe5f3d1ab0c
```

Como se puede ver ambas storeage_key son iguales:       
`9e86671052be4b6899d0e2f05fad7716` == `9e866710-52be-4b68-99d0-e2f05fad7716`


**Lado de MinIO**


```bash
ssh ubuntu@192.168.120.141 'sudo find /mnt/data/minio -name "*9e866710*"'
```

Con esto se quiere comprobar que el archivo existe fisicamente dentro del volumen de MinIO

En la salida, se puede indetificar el volumen `/mnt/data/minio`, el bucket `files` y el Id del archivo `files/9e866710-...`


```
/mnt/data/minio/files/files/9e866710-52be-4b68-99d0-e2f05fad7716
```

#### A tener en cuenta:

- La prueba se ha hecho **directamente contra el NodePort 30080**, no a través de HAProxy.
- Se ha probado con un archivo de 16 bytes. No se ha probado el límite de 100 MiB ni subidas simultáneas.
- El MinIO está solo en el node1 en vez de tener 4 replicas como pone en la planificacion del proyecto. Si el nodo1 cae, se pierden los servidores.
