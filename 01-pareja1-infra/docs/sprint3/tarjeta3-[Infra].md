# Tarjeta 3 [Infra] - Sprint 3

Para esta tarjeta hemos creado un archivo llamado `experimento_haproxy_keepalived.sh` y `carga.sh` que realizan las siguientes cosas de forma automática.

* `carga.sh`: Envía peticiones a la VIP (http://192.168.120.160/health) sin parar, unas 10 por segundo, y apunta la hora y el código de respuesta de cada una en un archivo denominado carga.log si la petición fue aceptada (código http 200), sino es enviada a `fallos.log`. Así se ve cuántas fallan y durante cuánto tiempo mientras se cae el nodo trabajador. Cuando `experimento_haproxy_keepalived.sh` crea el archivo parar, deja de enviar.



* `experimento_haproxy_keepalived.sh`: Provoca el fallo del balanceador y mide cuánto tarda en recuperarse. Para `HAProxy` en el Nodo 1, espera a que la VIP pase al Nodo 4, y luego lo vuelve a arrancar y espera a que la VIP regrese al Nodo 1. Mientras tanto lanza la carga de peticiones, y al acabar guarda el tiempo de conmutación, la ventana de caída y las peticiones perdidas en `resultados.txt`, junto con los logs de `Keepalived` de los dos nodos. 




CRITERIO DE CIERRE:

Para el criterio de cierre, la pareja 4 ha sido dotada del archivo `resultado.txt` y han representado en `Grafana` los resultados. El contenido de `resultado.txt` fue:

```
-----------------------------------------------------------------------------------------
Resultados del test 1796840200
conmutacion: 5187 ms | ventana caida: 3790 ms | perdidas: 64
-----------------------------------------------------------------------------------------
Resultados del test 1796840602
conmutacion: 4727 ms | ventana caida: 3594 ms | perdidas: 30
-----------------------------------------------------------------------------------------
Resultados del test 1796843487
conmutacion: 6304 ms | ventana caida: 5220 ms | perdidas: 43
