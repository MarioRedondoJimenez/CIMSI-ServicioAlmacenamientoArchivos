# SUBTAREA 62 PAREJA 3

**Prueba de desastre y restauración (RPO y RTO)**

## 1. Comprobación de las copias y preparación

Como hemos hecho en tareas anteriores, hemos creado dos CronJobs que hacen una copia cada 15 min de MySQL y otra de MinIO que se guardan en /mnt/backups del nodo 5. Ahora vamos a comprobar que esto se ejecuta correctamente y lo paramos durante la prueba para que no se meta la copia en medio de la medición.

```bash
kubectl get cronjob -A
kubectl patch cronjob mysql-backup -n core -p '{"spec":{"suspend":true}}'
kubectl patch cronjob minio-backup -n storage -p '{"spec":{"suspend":true}}'
```

## 2. Copia manual y archivos que se perderán

Primero subimos 3 archivos y hacemos una copia. Posteriormente, subimos otros 2 archivos y observamos que estos no están en la copia hecha anteriormente, por lo tanto, se perderán. Estos son el RPO.

```bash
kubectl create job --from=cronjob/mysql-backup backup-manual-mysql -n core
kubectl create job --from=cronjob/minio-backup backup-manual-minio -n storage
curl -i -X POST -F "file=@despues_1.txt" http://192.168.120.157:30080/files
```

![Captura 1](capturas/62_06_copia_manual.png)

![Captura 2](capturas/62_07_subidas_despues.png)

## 3. Simulación del desastre

Después de la copia, borramos la base de datos y vaciamos el bucket con job, en este tiempo la api va a dejar de funcionar.

```bash
kubectl exec -n core mysql-0 -- sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "DROP DATABASE $MYSQL_DATABASE;"'
kubectl apply -f minio-borrar-job.yaml
```

![Captura 3](capturas/62_08_desastre.png)

## 4. Restauración y comprobación

Ahora creamos de nuevo la base de datos y cargamos la última copia que hicimos en el punto 2. Después cargamos con un Job los archivos y vemos cómo se han añadido los 3 archivos creados antes de la copia y los 3 archivos que se habían perdido después.

```bash
kubectl exec -n core mysql-0 -- sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "CREATE DATABASE $MYSQL_DATABASE;"'
sudo cat /mnt/backups/mysql/mysql-20261210-2039.sql | kubectl exec -i -n core mysql-0 -- sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"'
kubectl apply -f minio-restaurar-job.yaml
```

![Captura 4](capturas/62_10_restauracion.png)

![Captura 5](capturas/62_11_comprobacion_final.png)

## Resultados

- RTO -> 5 segundos (21:39:44 → 21:39:49)
- RPO -> 2 archivos
- RPO máximo real -> 15 min (frecuencia de los CronJobs)

## Incidencias

Tuve que usar sudo al listar /mnt/backups ya que me salía “Permission denied”.
