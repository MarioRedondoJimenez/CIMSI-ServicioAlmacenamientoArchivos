# SUBTAREA 64 PAREJA 3

**Failover manual de MySQL**

## 1. Escrituras constantes

Esto es un bucle que va apuntando cada medio segundo la hora, el número y código http de la api (201 si es correcto). Lo apunta en escrituras.csv. Para ver que pasa cuando cae MySQL principal.

```bash
while true; do
  i=$((i+1)); echo "escritura $i" > w.txt
  codigo=$(curl -s -o /dev/null -w "%{http_code}" -m 3 -X POST -F "file=@w.txt;filename=failover_$i.txt" http://192.168.120.157:30080/files)
  echo "$(date +%H:%M:%S),$i,$codigo" | tee -a escrituras.csv
  sleep 0.5
done
```

![Captura 1](capturas/64_01_ventanaA_escrituras.png)

## 2. Caída del nodo principal

Simulamos la caída del nodo 2 con “cordon” y borramos mysql-0. Después cambiamos para que lo que era la réplica mysql-1 pase a ser el principal y la API lo use como principal.

```bash
kubectl cordon tgcimsi26t06-nodo2
kubectl delete pod mysql-0 -n core --wait=false
kubectl exec -n core mysql-1 -- sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "STOP REPLICA; RESET REPLICA ALL; SET PERSIST super_read_only = OFF; SET PERSIST read_only = OFF;"'
kubectl patch svc mysql-svc -n core -p '{"spec":{"selector":{"statefulset.kubernetes.io/pod-name":"mysql-1"}}}'
```

![Captura 2](capturas/64_02_ventanaB_failover.png)

## 3. Medición

Vemos como mysql-0 cayó y en cuestión de 1 segundo ya estaba mysql-1 otra vez funcionando, solo fallaron 3 subidas (503) y en 3 segundos ya estaba otra vez señalando (201). Después comparamos las escrituras confirmadas con 201 con los failover_ y en los dos casos son 594 así que no hay ninguna pérdida.

```bash
grep -c ",201$" escrituras.csv
kubectl exec -n core mysql-1 -- sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE" -e "SELECT COUNT(*) FROM files WHERE original_name LIKE \"failover_%\";"'
```

![Captura 3](capturas/64_03_escrituras_perdidas.png)

## 4. Vuelta a como estaba antes

Para dejarlo como estaba antes de la prueba, hacemos lo que hicimos en la tarea #63 pero al revés. Ponemos mysql-0 como copia de mysql-1, y una vez esté al día con todo el contenido, volvemos a establecer mysql-0 como principal y mysql-1 como copia.

```bash
kubectl uncordon tgcimsi26t06-nodo2
kubectl patch svc mysql-svc -n core -p '{"spec":{"selector":{"statefulset.kubernetes.io/pod-name":"mysql-0"}}}'
```

![Captura 4](capturas/64_09_cambio_papeles.png)

## Resultados

- Tiempo sin servicio -> 2-3 seg
- Escrituras fallidas -> 3 que respondieron 503
- Escrituras perdidas -> 0
