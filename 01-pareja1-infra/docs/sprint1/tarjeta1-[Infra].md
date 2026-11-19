# TARJETA 1. Despliegue inicial del clúster k3s y entrega de kubeconfig

## Tarea 1. Identificación de direcciones IP de los nodos y Configuración de Acceso SSH sin Contraseña (Nodo 5 → Nodos 1–4)

En cada nodo de Proxmox ejecutamos `hostname -I` para conseguir la IP de cada uno de ellos.

### Rango de IPs
* **Nodo 1:** `192.168.120.141`
* **Nodo 2:** `192.168.120.145`
* **Nodo 3:** `192.168.120.149`
* **Nodo 4:** `192.168.120.153`
* **Nodo 5:** `192.168.120.157`

### Configuración SSH sin contraseña
1. **Generación del par de claves en el Nodo 5:** Desde la terminal del Nodo 5, se ejecutó el generador de claves SSH `ssh-keygen`.
   ```bash
   ssh-keygen -t ed25519
   ```

2. **Obtención de la clave pública:** Se visualizó y copió el contenido de la clave pública generada en el Nodo 5:
   ```bash
   cat ~/.ssh/id_ed25519.pub
   ```
   *Salida obtenida:*
   ```text
   ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOIxyLzdExLZoHlSIFc4RulIij6EbGshTQIZR0vK/oia ubuntu@TGCIMSI26T06-nodo5
   ```

3. **Distribución y autorización en los Nodos 1, 2, 3 y 4:** En cada uno de los nodos gestionados, se accedió al directorio de configuración `~/.ssh/` y se editó el archivo de claves autorizadas:
   ```bash
   nano ~/.ssh/authorized_keys
   ```
   Se pegó la clave pública del Nodo 5 en una nueva línea y se guardaron los cambios.

4. **Validación:** Se verificó la conectividad desde el Nodo 5 ejecutando `ssh ubuntu@<IP_NODO>` hacia cada máquina, comprobando el acceso directo a la sesión remota sin solicitud de contraseña.

---

## Tarea 2. Instalación del servidor K3s (Control-Plane) en el Nodo 5

### 2.1. Instalación de K3s en modo Server
Desde la terminal del Nodo 5 se ejecuta:
```bash
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="server --tls-san 192.168.120.157 --disable traefik" sh -
```

### 2.2. Configuración de permisos de `kubectl` para el usuario
```bash
mkdir -p ~/.kube
sudo cp /etc/rancher/k3s/k3s.yaml ~/.kube/config
sudo chown $USER:$USER ~/.kube/config
echo "export KUBECONFIG=~/.kube/config" >> ~/.bashrc
source ~/.bashrc
```

Se comprueba que el servicio de `control-plane` se ha iniciado correctamente:

```text
ubuntu@TGCIMSI26T06-nodo5:~$ systemctl status k3s
● k3s.service - Lightweight Kubernetes
     Loaded: loaded (/etc/systemd/system/k3s.service; enabled; preset: enab>
     Active: active (running) since Thu 2026-11-19 08:45:37 UTC; 26min ago
```

---

## Tarea 3. Unir los Nodos 1, 2, 3 y 4 como agentes bajo el control del Nodo 5

### Obtención del token de autenticación
Se accede mediante SSH al Nodo 5 y se obtiene el token de seguridad:
```bash
sudo cat /var/lib/rancher/k3s/server/node-token
```

### Unión de los agentes
En cada una de las máquinas correspondientes a los **Nodos 1, 2, 3 y 4** ejecutamos el instalador de K3s en modo agente, apuntando a la dirección IP y puerto del Nodo 5 (`control-plane`):
```bash
curl -sfL https://get.k3s.io | K3S_URL=https://192.168.120.157:6443 K3S_TOKEN=<TOKEN_DEL_MASTER> sh -
```
*(Sustituyendo `<TOKEN_DEL_MASTER>` por el token obtenido en `K3S_TOKEN`).*

### Verificación del clúster
Por último, para comprobar que todos los nodos se han incorporado correctamente, ejecutamos:
```bash
kubectl get nodes -o wide
```

```text
ubuntu@TGCIMSI26T06-nodo5:~$ kubectl get nodes -o wide
NAME                 STATUS   ROLES           AGE     VERSION        INTERNAL-IP       EXTERNAL-IP   OS-IMAGE             KERNEL-VERSION              CONTAINER-RUNTIME
tgcimsi26t06-nodo1   Ready    <none>          47s     v1.37.2+k3s1   192.168.120.141   <none>        Ubuntu 24.04.5 LTS   6.8.0-48-generic (amd64)    containerd://2.3.7-k3s1
tgcimsi26t06-nodo2   Ready    <none>          59s     v1.37.2+k3s1   192.168.120.145   <none>        Ubuntu 24.04.5 LTS   6.8.0-48-generic (amd64)    containerd://2.3.7-k3s1
tgcimsi26t06-nodo3   Ready    <none>          85s     v1.37.2+k3s1   192.168.120.149   <none>        Ubuntu 24.04.5 LTS   6.8.0-48-generic (amd64)    containerd://2.3.7-k3s1
tgcimsi26t06-nodo4   Ready    <none>          69s     v1.37.2+k3s1   192.168.120.153   <none>        Ubuntu 24.04.5 LTS   6.8.0-48-generic (amd64)    containerd://2.3.7-k3s1
tgcimsi26t06-nodo5   Ready    control-plane   7m26s   v1.37.2+k3s1   192.168.120.157   <none>        Ubuntu 24.04.5 LTS   6.8.0-149-generic (amd64)   containerd://2.3.7-k3s1
```

---

## Tarea 4. Etiquetado de los Nodos del Clúster y Namespaces

### Etiquetado de nodos
Para identificar de forma inequívoca el rol y número de cada máquina dentro del clúster de Kubernetes, se procedió a etiquetar los nodos individualmente desde el Nodo 5:
```bash
kubectl label node tgcimsi26t06-nodo1 nodo=1
kubectl label node tgcimsi26t06-nodo2 nodo=2
kubectl label node tgcimsi26t06-nodo3 nodo=3
kubectl label node tgcimsi26t06-nodo4 nodo=4
kubectl label node tgcimsi26t06-nodo5 nodo=5
```
* **Verificación:** Se ejecuta el comando `kubectl get nodes --show-labels` para comprobar que los nodos tienen sus correspondientes etiquetas.

### Creación de Namespaces Base desde el Nodo 5
```bash
kubectl create namespace core
kubectl create namespace storage
kubectl create namespace monitoring
```
* **Verificación:** Ejecutar el comando `kubectl get namespaces` y `kubectl get nodes -L nodo` .


```
ubuntu@TGCIMSI26T06-nodo5:~$ kubectl get nodes -L nodo
NAME                 STATUS     ROLES           AGE   VERSION        NODO
tgcimsi26t06-nodo1   Ready      <none>          5min   v1.37.2+k3s1   1
tgcimsi26t06-nodo2   Ready      <none>          5min   v1.37.2+k3s1   2
tgcimsi26t06-nodo3   Ready      <none>          5min   v1.37.2+k3s1   3
tgcimsi26t06-nodo4   Ready      <none>          5min   v1.37.2+k3s1   4
tgcimsi26t06-nodo5   Ready      control-plane   8min   v1.37.2+k3s1   5

```


```
ubuntu@TGCIMSI26T06-nodo5:~$ kubectl get namespaces

NAME              STATUS   AGE
core              Active   3min
default           Active   10min
kube-node-lease   Active   10min
kube-public       Active   10min
kube-system       Active   10min
monitoring        Active   3min
storage           Active   3min

```


---

## Tarea 5. Configuración de Acceso Remoto Mediante Tailscale y Extracción del Kubeconfig

Para permitir que todos los miembros del equipo puedan conectarse en paralelo al nodo máster (`tgcimsi26t06-nodo5`) desde sus ordenadores personales de forma segura y sin depender de la consola web de Proxmox, se implementó una red privada virtual (*mesh VPN*) utilizando **Tailscale** y se configuró el acceso remoto para la gestión del clúster.

### 1. Instalación y Vinculación de Tailscale en el Nodo 5
* **Instalación del cliente en Ubuntu:** Se descargó e instaló el paquete oficial ejecutando en el nodo máster:
  ```bash
  curl -fsSL https://tailscale.com/install.sh | sh
  ```
* **Inicio del servicio:** Se inicializó el demonio y se vinculó a la red mediante la autenticación web generada por la consola:
  ```bash
  sudo tailscale up
  ```
* **Identificación de la IP privada:** Se obtuvo la dirección IP estática asignada dentro de la red mallada (`100.97.131.86`):
  ```bash
  tailscale ip -4
  ```
* **Ajustes en el panel de administración:**
  * Se configuró la opción *Disable key expiry* sobre el nodo para evitar la caducidad automática de la sesión.
  * Se generó un enlace de invitación reutilizable (`Share -> Reusable link`) para facilitar la incorporación del resto del equipo.

### 2. Habilitación del Acceso SSH por Contraseña
Dado que las imágenes cloud de Ubuntu deshabilitan por defecto el inicio de sesión SSH mediante contraseña, se ajustó el demonio del sistema para permitir el acceso remoto:
* Se desactivó la interceptación nativa de Tailscale SSH y se habilitó la autenticación por contraseña:
  ```bash
  sudo tailscale set --ssh=false
  echo "PasswordAuthentication yes" | sudo tee /etc/ssh/sshd_config.d/00-ssh.conf
  sudo systemctl restart ssh
  ```
* **Verificación de la regla:** Se comprobó que el parámetro se aplicó correctamente con la salida esperada (`passwordauthentication yes`):
  ```bash
  sudo sshd -T | grep passwordauthentication
  ```

### 3. Configuración del Servidor K3s para la IP de Tailscale (`tls-san`)
Para asegurar que la API de Kubernetes acepte peticiones cifradas a través de la red privada virtual, se añadió la IP de Tailscale como un nombre alternativo de sujeto (*TLS SAN*) en la configuración del servidor K3s del Nodo 5 y se reinició el servicio para aplicar los certificados:
```bash
echo 'tls-san: ["100.97.131.86"]' | sudo tee -a /etc/rancher/k3s/config.yaml
sudo systemctl restart k3s
```

### 4. Extracción y Descarga del Archivo `kubeconfig`
Para que los integrantes del grupo puedan gestionar el clúster directamente desde sus equipos locales (utilizando entornos como WSL o Linux), se copió y adaptó el archivo de configuración del clúster reemplazando la IP local `127.0.0.1` por la IP de Tailscale (`100.97.131.86`):
```bash
sudo sed 's/127.0.0.1/100.97.131.86/g' /etc/rancher/k3s/k3s.yaml > /home/ubuntu/k3s-cluster.yaml
```
* Desde el ordenador local del equipo, se descargó el archivo de configuración ubicado en el nodo máster mediante el protocolo `scp`:
  ```bash
  scp ubuntu@100.97.131.86:/home/ubuntu/k3s-cluster.yaml ./k3s-cluster.yaml
  ```

### 5. Validación Final del Acceso Remoto
Para comprobar que la conectividad y las credenciales del clúster operaban de manera idónea desde el exterior, se ejecutó la orden de comprobación de nodos utilizando el archivo de configuración descargado:

```text
mredo@VictusRedondo:/mnt/c/Users/mredo/Desktop$ kubectl --kubeconfig=k3s-cluster.yaml get nodes
NAME                 STATUS   ROLES           AGE    VERSION
tgcimsi26t06-nodo1   Ready    <none>          108m   v1.37.2+k3s1
tgcimsi26t06-nodo2   Ready    <none>          109m   v1.37.2+k3s1
tgcimsi26t06-nodo3   Ready    <none>          109m   v1.37.2+k3s1
tgcimsi26t06-nodo4   Ready    <none>          109m   v1.37.2+k3s1
tgcimsi26t06-nodo5   Ready    control-plane   115m   v1.37.2+k3s1
```

**Resultado obtenido:** Se confirmó con éxito que todos los nodos del clúster respondían de forma sincronizada y se encontraban en estado `Ready` (con el Nodo 5 actuando como `control-plane` y los Nodos 1 a 4 como agentes).
