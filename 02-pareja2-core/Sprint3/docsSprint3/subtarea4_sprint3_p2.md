# API resistente al failover de MySQL y pool de conexiones.

La API no guarda datos, no tiene memoria. Los metadatos están en la base de datos SQL y los archivos en sí están en MinIO. Si MySQL cae, la API tiene que poder seguir funcionando sin reiniciar los pods manualmente. Esto se denomina, un Failover (un cambio a una réplica de la base de datos de reserva si la principal cae)

Una pool de conexiones es un conjunto de estas que la API va reutilizado para no tener que buscar nuevas cada vez. Cuando MySQL cae, la pool se vacía sin que la API lo sepa por lo que si intenta buscar en ella, falla. Para evitar que esto se hace un `pool_pre_ping` que manda una señal a una conexión de la pool antes de usarla y si no hay respuesta, la descarta y prueba otra. Gracias a eso, cuando MySQL vuelve, la API se recupera sola sin reiniciar nada.

Una API puede abrir 15 · N conexiones con N = NumReplicas. Sin embargo, MySQL solo admite 151 por lo que no puede haber más que esas o el sistema falla.

## PASO 1 - Identificar el Modo de Conexion:

Esto se puede ver dentro de `app/database/connection.py` en el repositorio de GitHub de Jesús.

```python
return create_engine(get_settings().database_url, pool_pre_ping=True)
```

Dentro del archivo, se ve esta línea que muestra lo siguiente:

- `pool_pre_ping` se ha puesto en `True` y el resto de parámetros (`pool_size`, `max_overflow` y `pool_recycle`) por lo tanto, usa sus valores por defecto.
- Con los valores por defecto de `pool_size` y `max_overflow`, el número de conexiones máximas por pod es de 15 (5 +10)

## PASO 2 - Ver a donde va la API para Redirigir el FailOver:

Para verlo, hay que mirar el Secret de la API y ver la url de SQL y qué Services hay listándolos con kubectl.

```bash
kubectl get secret api-secret -n core -o jsonpath='{.data.DATABASE_URL}' | base64 -d | sed 's#//[^@]*@#//***@#'; echo
kubectl get svc -n core
```

La salida es:

```
mysql+pymysql://***@mysql-svc.core.svc.cluster.local:3306/files?charset=utf8mb4

NAME               TYPE        CLUSTER-IP      EXTERNAL-IP   PORT(S)          AGE
file-storage-api   NodePort    10.43.181.246   <none>        8000:30080/TCP   14d
mysql-svc          ClusterIP   10.43.205.191   <none>        3306/TCP         15d
```

Se puede ver que solo hay un Service que conoce la API y es lo único que hay que redirigir en un Failover.

## PASO 3 - Ver el Limite de Conexiones de MySQL

Para esto, usamos *kubectl exec* para ejecutar un comando dentro del pod *mysql-0*

```bash
kubectl exec -n core mysql-0 -- sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "SHOW VARIABLES LIKE \"max_connections\"; SHOW STATUS LIKE \"Threads_connected\";"'
```

De su salida podemos se puede sacar que el máximo de conexiones que admite es 151:

```
mysql: [Warning] Using a password on the command line interface can be insecure.
Variable_name       Value
max_connections     151
Variable_name       Value
Threads_connected   1
```

## Paso 4 - Calcular las conexiones máximas

Sabiendo que el número máximo de conexiones por réplica es 15 y que el máximo de conexiones que puede soportar MySQL es 151, se puede calcular el número de réplicas que podemos hacer antes de llegar al punto de degradación:

| Réplicas | Conexiones máximas | % de 151 |
|---|---|---|
| 1 | 15 | 10 % |
| 2 | 30 | 20 % |
| 3 | 45 | 30 % |
| 6 | 90 | 60 % |
| 9 | 135 | 89 % |

No todas las conexiones pueden ser para la API. Si es el caso, el resto de usuarios de MySQL se quedan sin recursos para peticiones. Por ejemplo, nosotros haciendo pruebas y consultas.

- Se ha decidido dejar entre 10 y 15 conexiones para asuntos que no sean la API. Son más de los que debería ser necesario.

Por lo tanto, el maxReplicas del autoescalado con HPA puede ser como máximo 9. En la subtarea 3 de este sprint se ha puesto en 6 así que todo bien.

## Paso 5 - Comprobar rendimiento de la API sin MySQL

Para esta parte se va a observar el comportamiento de la API provocando una caída de MySQL. Para ver mejor la evolución de los códigos HTTP de la API, se hace un bucle que consulte constantemente la API:

```bash
(for i in $(seq 1 120); do echo "$(date +%T) $(curl -s -o /dev/null -w '%{http_code}' --max-time 3 http://100.97.131.86:30080/files)"; sleep 1; done > /tmp/failover.log 2>&1 &)
```

- Dura 120 segs y cada segundo hace una petición `GET /files` y apunta en un log la hora y el código HTTP. El curl se rinde a los 3 segundos.

Para simular la caída:

```bash
sleep 5
kubectl delete pod mysql-0 -n core
kubectl wait --for=condition=ready pod/mysql-0 -n core --timeout=180s
```

- Se esperan 5 segundos para que en el log aparezca como referencia un primer nodo sano.

Al terminar y comprobar los contenidos del log, se puede ver que:

- De 120 peticiones, 113 fueron 200; 4 fueron 503 (`database_unavailable`) y 3 fueron `000` (la API no contestó en 3 mientras intentaba hablar la base de datos que no respondía).
- **Los tres pods de la API siguen con `RESTARTS 0`** y 11 minutos de vida: nadie los reinició. La API se recuperó *sola*, gracias a `pool_pre_ping`.

**CONCLUSIÓN:** La API puede recuperarse de una caída de MySQL sin reiniciar los pods.


## Pendiente con la Pareja 3

Lo que hemos probado es que la API se recupera cuando MySQL se reinicia en la misma dirección. No hemos probado un failover real, con la promoción de una réplica, porque la réplica es de la Pareja 3.

Para probarlo juntos: ellos nos dan la réplica y redirigen `mysql-svc` al pod promovido, y nosotros miramos la API con el mismo bucle del Paso 5. La API no hay que tocarla: solo conoce `mysql-svc`, y `pool_pre_ping` descarta las conexiones al pod antiguo.
