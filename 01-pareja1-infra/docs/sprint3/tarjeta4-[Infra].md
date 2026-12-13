# Tarjeta 4. Sprint 3

Creación del archivo `.sh` llamado `experimento_caida_pods.sh`.

`experimento_caida_pods.sh` : simula la caída del Nodo 3 parando su k3s-agent, y mide cuánto tarda Kubernetes en notarlo (NotReady), crear un pod nuevo de la API en otro nodo y dejarlo Ready. Luego recupera el nodo, y guarda los tiempos, las peticiones perdidas y los eventos del clúster en resultados2.txt. El valor que se le pasa al lanzarlo (300 o 30) es el tolerationSeconds de esa prueba.

## CRITERIO DE CIERRE:

Comparativa tolerationSeconds : 300 y tolerationSeconds : 20

tolerationSeconds:300 vs tolerationSeconds : 20

```text
-----------------------------------------------------------------------------------------
Resultados del test 1796841114 (tolerationSeconds 300)
hasta NotReady: 44098 ms
reubicacion (NotReady -> pod creado): 299961 ms
pod creado -> Ready: 7788 ms
total hasta Ready: 351847 ms
ventana caida: 3594 ms | perdidas: 30
-----------------------------------------------------------------------------------------
Resultados del test 1796844259 (tolerationSeconds 20)
hasta NotReady: 50629 ms
reubicacion (NotReady -> pod creado): 19116 ms
pod creado -> Ready: 6595 ms
total hasta Ready: 76340 ms
ventana caida: 5220 ms | perdidas: 43
TEST FINALIZADO
```