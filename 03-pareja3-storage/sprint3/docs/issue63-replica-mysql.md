# SUBTAREA 63 PAREJA 3

**Réplica asíncrona de MySQL**

## 1. Preparación: NetworkPolicy y segunda réplica

Vamos a crear una copia de MySQL (mysql-1, en el nodo 3) el cual reciba todos los cambios que se hagan en el original (mysql-0, en el nodo 2). Tenemos que crear una NetworkPolicy para que el nodo 3 y el nodo 2 puedan hablar. Tenemos que cambiar mysql-svc para que la api solo escriba en mysql-0, el original.

```bash
kubectl apply -f mysql-replication-networkpolicy.yaml
kubectl apply -f mysql.yaml
kubectl get pods -n core -o wide -l app.kubernetes.io/name=mysql
```

![Captura 1](capturas/63_05_apply_mysql1.png)

## 2. Identificador del servidor y usuario de replicación

Para hacer la replicación cada servidor necesita un id distinto, le hemos puesto a mysql-0 el id=1 y a mysql-1 el id=2. En mysql-0 creamos el usuario reply le damos solo permiso para replicar y generamos una contraseña al azar.

```bash
kubectl exec -n core mysql-1 -- sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "SET PERSIST server_id = 2;"'
kubectl create secret generic mysql-repl-secret -n core --from-literal=REPL_PASSWORD="$REPL_PASS"
```

![Captura 2](capturas/63_07_server_id_2.png)

## 3. Copia inicial y arranque de la réplica

La réplica solo copia los datos nuevos, lo que ya tenía los pasa con mysqldump. Para saber la posición exacta de donde tiene que seguir la réplica utiliza –source-data. Después la arrancamos y la ponemos solo en lectura.

```bash
kubectl exec -n core mysql-0 -- sh -c 'mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" --single-transaction --source-data=1 --databases "$MYSQL_DATABASE"' > volcado.sql
kubectl exec -i -n core mysql-1 -- sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD"' < volcado.sql
kubectl exec -n core mysql-1 -- sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "START REPLICA; SET PERSIST super_read_only = ON;"'
```

![Captura 3](capturas/63_09_volcado_y_start.png)

## 4. Comprobación

“SHOW REPLICA STATUS” muestra que está leyendo los cambios y que los está aplicando, con 0 seg de retraso. Lo probamos subiendo un archivo en la API y vemos como aparece en los dos MySQL.

```bash
kubectl exec -n core mysql-1 -- sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "SHOW REPLICA STATUS\G"'
kubectl exec -n core mysql-1 -- sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE" -e "SELECT COUNT(*) FROM files;"'
```

![Captura 4](capturas/63_10_replica_ok_y_prueba.png)

## Incidencias

```bash
kubectl diff -f mysql.yaml
```

Comparamos nuestro fichero con el clúster y vimos que había pequeñas diferencias de nombres en mysql.yaml y los cambiamos: mysql:8.0-debian -> 8.4 y role.db -> de role/db. Se lo comunique a la pareja 2.
