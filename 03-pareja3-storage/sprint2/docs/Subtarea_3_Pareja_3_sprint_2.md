# SUBTAREA 3 PAREJA 3

**NetworkPolicy para MinIO**

## 1. Creación de la regla

Primero comprobamos que MinIO está en el namespace storage y que tiene la etiqueta app=minio. Después creamos minio-networkpolicy.yaml, que solo deja entrar al puerto 9000 desde core, donde está la API, y desde storage, donde se ejecuta el Job del bucket.

```bash
kubectl apply -f ~/pareja3/sprint2/minio-networkpolicy.yaml
kubectl -n storage get networkpolicy
```

![Captura 1](capturas/sprint2_subtarea3_01.png)

## 2. Prueba desde core

Lanzamos un pod temporal en core y hacemos una petición con wget a MinIO. Nos responde HTTP 200 OK, por lo que la API puede seguir conectándose.

```bash
kubectl run prueba-minio-core -n core --image=busybox:1.37.0-musl --restart=Never --rm -i --command -- sh -c 'sleep 10; wget -S -O /dev/null -T 5 http://minio-svc.storage.svc.cluster.local:9000/minio/health/live'
```

![Captura 2](capturas/sprint2_subtarea3_02.png)

## 3. Prueba desde default

Hacemos la misma prueba desde el namespace default y la conexión es rechazada, que es lo que queríamos, ya que este namespace no tiene que llegar a MinIO.

![Captura 3](capturas/sprint2_subtarea3_03.png)

## 4. Prueba desde storage

Por último probamos desde storage y también responde HTTP 200 OK, así el Job del bucket puede seguir funcionando.

![Captura 4](capturas/sprint2_subtarea3_04.png)

**Resultados:**

Desde core -> HTTP 200 OK  
Desde storage -> HTTP 200 OK  
Desde default -> conexión rechazada

**Incidencias:**

La primera prueba desde core falló. No cambiamos el YAML, solo repetimos la prueba esperando 10 segundos antes de conectar y funcionó.
