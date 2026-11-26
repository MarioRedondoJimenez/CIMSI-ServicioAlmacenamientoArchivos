## SUBTAREA 1 PAREJA 2
### Preparacion de la FastAPI y sus endpoints en el nodo correspondiente

---

La Mayor parte de esta tarea ya estaba hecha por la pareja 3 por lo que solo había que descargar la imagen en el nodo 2 (que es en el que se va a alojar la base de datos)

1.  Para pasar al nodo2 :

```bash
ssh ubuntu@192.168.120.145 mailto:ubuntu@192.168.120.145
```

1.  Para descargar la imagen:  
Se decarga con containerd mediante ghcr.io con una herramienta de k3s

```bash
sudo k3s crictl pull ghcr.io/jvalenzal/cimsi-api:latest
```
