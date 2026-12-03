## Spring 2, Pareja 2, Tarjeta 3:
# Endpoints Funcionales y Sondas

Al terminar esta tarea, se quiere haber comprobado que los Endpoints de la API para la subida, el listado, descarga y borrado de archivos funcionan sin problemas.

Para hacerlo, se va a aprovechar que ya hay al menos un archivo de prueba en la base de datos para manipular durante esta tarea. (*Me refiero a que se ha creado en la tarjeta 2 de este sprint*)

La prueba se va a estructurar de la siguiente forma:

```
subir (ya hecho) ──► listar ──► descargar ──► borrar ──► comprobar que no existe
      201               200          200          204             404
```

Desde el Nodo5 `ssh ubuntu@100.97.131.86`:

### Listar los Elementos de la Base de Datos:

Se hace una peticion GET de HTTP con `curl` y se le añade el `-i` para que muestre el codigo HTTP y ver que sea el adecuado:


```bash
curl -i http://192.168.120.145:30080/files
```
La salida muestra ub 200 OK de HTTP y los items de la base de datos entre los que se encuentra prueba.txt y su Id:

```
HTTP/1.1 200 OK
server: uvicorn
content-type: application/json

{"items":[
  {"id":"9e866710-52be-4b68-99d0-e2f05fad7716","original_name":"prueba.txt","size":16,"content_type":"text/plain","sha256":"1c0b6094184027bfd27b78c0e7e70b4f00b94aaae07f254232c495d2cbfeef9d","storage_key":"files/9e866710-52be-4b68-99d0-e2f05fad7716","uploaded_at":"2026-12-01T08:59:40.571420Z"}, ... }
```

### Descargar el Archivo:

Al descargarlo nos aseguramos que MinIO puede devolver el contenido que se ha guardado correctamente:

```bash
curl -o descargado.txt http://192.168.120.145:30080/9e866710-52be-4b68-99d0-e2f05fad7716/download
cat descargado.txt
```
- En este caso, se va a guardar la respuesta dentro de un archivo nuevo llamado *descargado.txt*
- Se puede ver que se busca el archivo de files con el Id *files/9e866710-52be-4b68-99d0-e2f05fad7716*
- Al decargarlo, el texto dentro de prueba.txt debe ser el mismo que en descargado.txt

Para ver que, efectivamente, los contenidos son los mimsos se puede usar la huella SHA-256. 
- Si es la misma que la API ha guardado como asociada a él, el archivo se ha descargado correctamente:

```bash
sha256sum descargado.txt
```

### Borrar el Archivo:

Se borra tambien con una peticion HTTP. Internamente, borra su espacio en la Base de Datos MySQL y el objeto de MinIO, y solo sale un codigo positivo si ambos pasos salen bien.

```bash
curl -i -X DELETE http://192.168.120.145:30080/files/9e866710-52be-4b68-99d0-e2f05fad7716
```
```
HTTP/1.1 204 No Content
server: uvicorn
```

Para comprobar que se ha borrado, se hace un GET otra vez:

```bash
curl -i http://192.168.120.145:30080/files/9e866710-52be-4b68-99d0-e2f05fad7716
```

La cabecera HTTP que sale es:

```
HTTP/1.1 404 Not Found
server: uvicorn
content-type: application/json
```
- Se puede ver que sale el codigo 404 Not Found por lo que ya no hay un archivo con el identificador que le hemos pasado en la Base de Datos.


Para comprobar que tambien se ha borrado en MinIO se busca en el nodo1:

```bash
ssh ubuntu@192.168.120.141 'sudo find /mnt/data/minio -name "*9e866710*"'
```

- El comando no devuelve ninguna salida por lo que no ha encontrado el objeto:


### Comprobar las sondas del Deployment:

Con las sondas se puede ver el estado de 'salud' de los pods mediante Kubernetes. El pod del que queremos comprobar que esté bien desplegado con sus replicas es `file-storage-api`

```bash
kubectl describe deployment file-storage-api -n core | grep -E "Liveness|Readiness"
```
- Este comando selecciona las secciones de vida y disponibilidad del pod.

```
Liveness:   http-get http://:http/health delay=10s timeout=1s period=15s successThreshold=1 failureThreshold=3
Readiness:  http-get http://:http/health delay=0s  timeout=1s period=5s  successThreshold=1 failureThreshold=3
```

- En la salida se pueden ver que ambas sondas estan definidas.
