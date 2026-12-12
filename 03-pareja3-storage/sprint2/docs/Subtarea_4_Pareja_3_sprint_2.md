# SUBTAREA 4 PAREJA 3

**NetworkPolicy para MySQL**

## 1. Revisión de MySQL y la API

Primero miramos que MySQL y la API están en core. MySQL tiene la etiqueta app.kubernetes.io/name=mysql y la API app.kubernetes.io/name=file-storage-api. Antes de poner la regla, cualquier pod podía conectarse a MySQL, incluso desde default.

## 2. Creación de la regla

Creamos mysql-networkpolicy.yaml, que selecciona MySQL y solo deja entrar al puerto 3306 a los pods de la API dentro de core.

```bash
kubectl apply -f ~/pareja3/sprint2/mysql-networkpolicy.yaml
kubectl -n core get networkpolicy
```

![Captura 1](capturas/sprint2_subtarea4_01.png)

## 3. Prueba de los accesos

Probamos una conexión al puerto 3306 desde la API y después desde dos pods temporales sin la etiqueta de la API, uno en default y otro en core. Desde la API sale CONEXION TCP CORRECTA y los otros dos reciben Connection refused.

```bash
kubectl -n core exec deployment/file-storage-api -- python3 -c 'import socket; c=socket.create_connection(("mysql-svc.core.svc.cluster.local",3306),5); print("CONEXION TCP CORRECTA"); c.close()'
```

![Captura 2](capturas/sprint2_subtarea4_02.png)

**Resultados:**

Desde la API -> CONEXION TCP CORRECTA  
Desde default -> Connection refused  
Desde core sin la etiqueta -> Connection refused

**Incidencias:**

La prueba solo comprueba la conexión al puerto 3306, no hace ninguna consulta SQL.
