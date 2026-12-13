## Spring 2, Pareja 2, Tarjeta 1:
# Esquema de tablas en MySQL para los metadatos de los archivos


En esta subtarea se busca comprobar que las tablas SQL donde se guardan los metadatos de los archivos almacenados en MinIO sean los correctos despues de crearlos en el sprint pasado.

La tabla ya estaba creada desde el Sprint 1: el Job migrate ejecutó Alembic contra MySQL cuando desplegamos la API.

**PREPARATIVOS:**

Para poder ejecutar comandos de kubectl hay que entar en el nodo 5: Esto es porque kubectl está solo configurado en el nodo5.

```bash
ssh ubuntu@100.97.131.86
```

### Comprobacion de la BD 'files'

Para comprobar que el esquema de tablas existe se ejecuta dentro del pod `mysql-0` la sentencia  "SHOW TABLES;":

```bash
kubectl exec -n core mysql-0 -- sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" files -e "SHOW TABLES;"' 2>/dev/null
```

Para comprobar la estructura de la tabla se ejecuta el mismo comando pero con la sentencia "DESCRIBE files;":

```bash
kubectl exec -n core mysql-0 -- sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" files -e "DESCRIBE files;"' 2>/dev/null
```

- Con esto comprobamos si cada columna coincide con la estructura descrita en ´models.py´
- Los metadatos que guarda la Base de Datos son:
```
Field          Type          Null  Key  Default  Extra
id             char(32)      NO    PRI  NULL
original_name  varchar(255)  NO    MUL  NULL
size           bigint        NO         NULL
content_type   varchar(255)  YES   MUL  NULL
sha256         varchar(64)   NO         NULL
storage_key    varchar(512)  NO    UNI  NULL
uploaded_at    datetime(6)   NO    MUL  NULL
```


### Comprobacion de la Persistencia


Se simula una caida de SQL borrando el pod. El pod estña gestionado por un **StatefulSet** por lo que Kubernetes deberia volver a crearlo con el mismo nombre y en el mismo volumen. 
- Esto se da hecho así para no perder los datos (se mantienen en el volumen)

Para borrar el pod:

```bash
kubectl delete pod mysql-0 -n core
```

Para comprobar que, efectivamente, el pod ha vuelto, se ejecuta de forma repetida el siguiente comando:

```bash
kubectl get pods -n core
```
Esto se hace hasta que se pueda ver de nuevo el pod en la salida:

```
NAME      READY   STATUS    RESTARTS   AGE
    ·
    ·
mysql-0   1/1     Running   0          4m27s
    ·
    ·
```
- Se puede ver que es el nuevo porque tiene poco tiempo de vida y no tiene restarts.


Una vez el pod ha vuelto, se comprueba la estructura de la Base de Datos otra vez para comprobar que todo sigue igual. 
Para eso, se emplea el mismo comando que antes con `"SHOW TABLES;"`:

```bash
kubectl exec -n core mysql-0 -- sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" files -e "SHOW TABLES;"' 2>/dev/null
```

**Evidencia Extra:**
El archivo `Documento de prueba.txt` seguía apareciendo en el listado de la API tras el reinicio.  
El metadato de la fecha de publicacion muestra que fue insertado en la BD el 26 de noviembre (una fecha anterior a en la que se ha hecho esta prueba)
