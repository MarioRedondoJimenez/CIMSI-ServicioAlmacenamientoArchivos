# Tarjeta 4 \[Infra\] – Sprint 2

## 1. Subida real (`POST /files`) y verificación de permisos en los contenedores

Para validar la escritura de extremo a extremo, desde el balanceador hasta los volúmenes, se subió un fichero de prueba a través de la VIP de HAProxy (`192.168.120.160`) y se revisaron los logs de todos los servicios implicados: `file-storage-api`, `mysql` y `minio`.

### 1.1. Subida del fichero de prueba

```bash
echo "prueba permisos" > prueba.txt
curl -i -X POST -F "file=@prueba.txt" http://192.168.120.160/files
```

La API responde con `HTTP/1.1 201 Created`, lo que confirma que HAProxy enruta correctamente hacia el *backend* FastAPI y que el objeto se acepta.

### 1.2. Auditoría de logs en los pods (`core` y `storage`)

```bash
kubectl logs -n core -l app.kubernetes.io/name=mysql --tail=100 | grep -i "permission denied"
kubectl logs -n core -l app.kubernetes.io/name=file-storage-api --tail=100 | grep -i "permission denied"
kubectl logs -n storage -l app=minio --tail=100 | grep -i "permission denied"
```

Los tres comandos devuelven salida vacía, así que no hay errores de `Permission denied` ni al guardar los metadatos en MySQL ni al escribir los objetos en MinIO.

---

## 2. Verificación física en el almacenamiento del host (`/mnt/data/minio/files`)

En el **Nodo 1**, que es donde está el volumen persistente de MinIO, se comprobó la estructura de `/mnt/data/minio` y que el objeto creado con el `POST /files` existe físicamente en disco:

```bash
ubuntu@TGCIMSI26T06-nodo1:~$ sudo ls -la /mnt/data/minio
total 32
drwxr-xr-x 5 65532 65532  4096 Nov 25 19:37 .
drwxr-xr-x 3 root  root   4096 Nov 20 18:24 ..
drwxr-xr-x 7 root  root   4096 Nov 30 23:26 .minio.sys
drwxr-xr-x 3 root  root   4096 Nov 26 01:39 files
drwx------ 2 65532 65532 16384 Nov 20 18:45 lost+found

ubuntu@TGCIMSI26T06-nodo1:~$ sudo ls -laR /mnt/data/minio/files/files/7d602388-28b1-46ce-af19-3eed7f1d9e11
/mnt/data/minio/files/files/7d602388-28b1-46ce-af19-3eed7f1d9e11:
total 20
drwxr-xr-x 2 root root  4096 Dec  5 09:24 .
drwxr-xr-x 4 root root 12288 Dec  5 09:24 ..
-rw-r--r-- 1 root root   431 Dec  5 09:24 xl.meta

ubuntu@TGCIMSI26T06-nodo1:~$ sudo grep -a "prueba permisos" /mnt/data/minio/files/files/7d602388-28b1-46ce-af19-3eed7f1d9e11/xl.meta
XL2 ... Type V2Obj ... MetaSys x-minio-internal-inline-data true MetaUsr etag 20d0970f8f2f4329757c487702a67ae3 content-type text/plain ... prueba permisos
```

El texto `"prueba permisos"` aparece dentro del `xl.meta` del objeto: al ser un fichero tan pequeño, MinIO lo guarda *inline* junto a sus metadatos.

---

## 3. Monitorización del almacenamiento durante las pruebas de carga (Pareja 4)

Para ver cómo se comportan los volúmenes persistentes y el balanceador con concurrencia real, se lanzó desde el **Nodo 5** (`TGCIMSI26T06-nodo5`) la prueba de carga de la Pareja 4 con **k6**, en escenario de rampa y contra la VIP de HAProxy:

```bash
k6 run -e BASE_URL=http://192.168.120.160 -e ESCENARIO=rampa -e DESTINO=haproxy carga.js
```

### 3.1. Resultados de la ejecución (`k6`)

```text
  execution: local
     script: carga.js
     output: -

  scenarios: (100.00%) 1 scenario, 50 max VUs, 6m30s max duration (incl. graceful stop):
           * rampa: Up to 50 looping VUs for 6m0s over 4 stages (gracefulRampDown: 30s, gracefulStop: 30s)

    ✓ POST /files -> 201
    ✓ GET /files/{id} -> 200
    ✓ GET /files?limit=10 -> 200
    ✓ DELETE /files/{id} -> 204
    ✓ GET /files/{id}/download -> 200

    ✓ checks.........................: 100.00% ✓ 24476      ✗ 0
      data_received..................: 1.1 GB  3.1 MB/s
      data_sent......................: 4.6 GB  13 MB/s
      http_req_blocked...............: avg=11.05µs  min=2.26µs   med=8.21µs   max=1.64ms   p(90)=12.26µs  p(95)=14.95µs
      http_req_connecting............: avg=1.39µs   min=0s       med=0s       max=1.53ms   p(90)=0s       p(95)=0s
      http_req_duration..............: avg=128.43ms min=3.94ms   med=24.96ms  max=5.84s    p(90)=330.31ms p(95)=532.73ms
      ✓ { endpoint:consulta }........: avg=13.52ms  min=3.94ms   med=11.62ms  max=167.89ms p(90)=21.46ms  p(95)=27.2ms
      ✓ { endpoint:listado }.........: avg=15.15ms  min=4.82ms   med=13.23ms  max=128.58ms p(90)=24.21ms  p(95)=29.99ms
      ✓ { endpoint:subida }..........: avg=358.96ms min=18.74ms  med=188.37ms max=5.84s    p(90)=802.81ms p(95)=1.21s
        { expected_response:true }...: avg=128.43ms min=3.94ms   med=24.96ms  max=5.84s    p(90)=330.31ms p(95)=532.73ms
    ✓ http_req_failed................: 0.00%   ✓ 0          ✗ 24476
      http_req_receiving.............: avg=3.64ms   min=15.23µs  med=105.59µs max=4.67s    p(90)=166.62µs p(95)=193.13µs
      http_req_sending...............: avg=290.71µs min=6.75µs   med=40.06µs  max=50.32ms  p(90)=84.51µs  p(95)=1.27ms
      http_req_tls_handshaking.......: avg=0s       min=0s       med=0s       max=0s       p(90)=0s       p(95)=0s
      http_req_waiting...............: avg=124.49ms min=3.76ms   med=24.7ms   max=5.83s    p(90)=326.76ms p(95)=516.43ms
      http_reqs......................: 24476   67.814165/s
      iteration_duration.............: avg=1.54s    min=1.05s    med=1.31s    max=10.03s   p(90)=2.18s    p(95)=2.69s
      iterations.....................: 5760    15.958882/s
      vus............................: 1       min=0        max=50

running (6m00.9s), 00/50 VUs, 5760 complete and 0 interrupted iterations
rampa ✓ [======================================] 00/50 VUs  6m0s
```

### 3.2. Evolución del espacio ocupado en MinIO (`Nodo 1`)

Mientras corría la carga se fue midiendo con `du -sb` el espacio que ocupaba MinIO en el **Nodo 1**. Estos son los valores observados el 5 de diciembre:

| Hora (Madrid) | Bytes (`du -sb`) | GB | Observación |
| :--- | :---: | :---: | :--- |
| `10:46:36` | `1.847.950.045` | `1,85` | Carga en marcha |
| `10:47:09` | `660.449.777` | `0,66` | Carga en marcha, con borrados en curso (los errores de trash que saca `du` son inofensivos) |
| `10:52:19` | `2.529.797.762` | `2,53` | Pico observado |
| `10:52:33` | `19.731` | `0,00` | Carga terminada, espacio liberado |

El pico fue de **2,53 GB** y el nodo tiene **15 GB libres**, así que el disco va sobrado. Al acabar la carga el espacio se liberó casi por completo. Hay que tener en cuenta que `du` solo toma fotos puntuales, así que el máximo real pudo ser algo mayor.

---

## 4. Reinicio de los pods de MySQL y de la API y verificación de integridad

Para comprobar que los datos y los metadatos sobreviven a caídas o reinicios de contenedores, se guardó el listado completo de ficheros antes de borrar los pods principales del namespace `core` y se comparó con la respuesta obtenida después de que k3s los recreara.

### 4.1. Captura del estado previo a través de HAProxy

```bash
curl -s "http://192.168.120.160/files?limit=100" > antes.json
```

### 4.2. Eliminación forzada de los pods de base de datos y API

Se borraron el pod del StatefulSet de MySQL (`mysql-0`) y las tres réplicas activas del despliegue `file-storage-api` en el namespace `core`:

```bash
kubectl delete pod mysql-0 -n core
kubectl delete pod -n core -l app.kubernetes.io/name=file-storage-api
```

Salida obtenida:

```text
pod "mysql-0" deleted from core namespace
pod "file-storage-api-6cd889b969-74zp5" deleted from core namespace
pod "file-storage-api-6cd889b969-826sm" deleted from core namespace
pod "file-storage-api-6cd889b969-gw9g9" deleted from core namespace
```

Kubernetes recreó automáticamente `mysql-0` y tres réplicas nuevas de `file-storage-api`, todas en estado `Running` (`1/1 Ready`).

### 4.3. Comprobación tras el reinicio (`GET /files`) y comparación

Con los pods nuevos ya operativos, se volvió a consultar `/files` a través de la VIP de HAProxy y se compararon las dos respuestas con `diff`:

```bash
curl -s "http://192.168.120.160/files?limit=100" > despues.json
diff antes.json despues.json && echo "IGUALES"
```

El comando imprime `IGUALES`: los metadatos de MySQL y los objetos de MinIO siguen íntegros y accesibles después del reinicio.

---

## 5. Criterio de cierre

Como comprobación final, desde el **Nodo 5** se consultó el listado de ficheros a través de HAProxy y el estado de los pods del namespace `core`:

```bash
ubuntu@TGCIMSI26T06-nodo5:~/pareja1$ curl -i "http://192.168.120.160/files?limit=100"
HTTP/1.1 200 OK
date: Sat, 05 Dec 2026 10:18:38 GMT
server: uvicorn
content-length: 641
content-type: application/json

{"items":[{"id":"7d602388-28b1-46ce-af19-3eed7f1d9e11","original_name":"prueba.txt","size":16,"content_type":"text/plain","sha256":"9d2198957fbcb7cd775f39e1d1d390da07e5352bc31eda523723a4641c712d3a","storage_key":"files/7d602388-28b1-46ce-af19-3eed7f1d9e11","uploaded_at":"2026-12-05T09:24:10.200115Z"},{"id":"e5da6625-a875-457f-81fb-bbe5f3d1ab0c","original_name":"Documento de prueba.txt","size":20,"content_type":"text/plain","sha256":"213f419285a7dcab2abf000c86186b0ae294d41153b361d9b21d169f1f53871c","storage_key":"files/e5da6625-a875-457f-81fb-bbe5f3d1ab0c","uploaded_at":"2026-11-26T01:39:03.131738Z"}],"total":2,"limit":100,"offset":0}

ubuntu@TGCIMSI26T06-nodo5:~/pareja1$ kubectl get pods -n core -o wide
NAME                                READY   STATUS    RESTARTS   AGE   IP           NODE                 NOMINATED NODE   READINESS GATES
file-storage-api-6cd889b969-6sjqb   1/1     Running   0          19m   10.42.2.20   tgcimsi26t06-nodo4   <none>           <none>
file-storage-api-6cd889b969-pj7g8   1/1     Running   0          19m   10.42.1.23   tgcimsi26t06-nodo3   <none>           <none>
file-storage-api-6cd889b969-pmkd2   1/1     Running   0          19m   10.42.3.18   tgcimsi26t06-nodo2   <none>           <none>
mysql-0                             1/1     Running   0          19m   10.42.3.17   tgcimsi26t06-nodo2   <none>           <none>
```

La API devuelve los dos ficheros almacenados (`prueba.txt` y `Documento de prueba.txt`) y los cuatro pods de `core` están en `Running`, repartidos entre los nodos 2, 3 y 4.