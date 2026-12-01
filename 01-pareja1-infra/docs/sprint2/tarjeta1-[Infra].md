# Sprint 2 - Tarjeta 1: HAProxy y Keepalived en los Nodos 1 y 4

## Objetivo

En este paso queremos dejar montado el punto de entrada externo al clúster para que no dependa de una única máquina. Para ello, vamos a configurar **HAProxy** junto con **Keepalived** en los **Nodos 1 y 4** (`edge`), compartiendo la IP Virtual **`192.168.120.160`**. De este modo, todo el tráfico que entre por esa VIP se repartirá hacia la API FastAPI (`NodePort 30080`) de los nodos trabajadores, comprobando en todo momento qué nodos están sanos y conmutando automáticamente al Nodo 4 si el Nodo 1 llega a caerse.

## 1. Primera configuración y pruebas de HAProxy

### 1.1. Instalación y copia de seguridad

Antes de tocar nada en la configuración, actualizamos los repositorios e instalamos `haproxy` en los Nodos 1 y 4:

```
sudo apt update && sudo apt install -y haproxy


```

Nada más instalarlo, entramos en `/etc/haproxy/` y hacemos una copia de seguridad del fichero original por si necesitamos volver atrás en algún momento:

```
cd /etc/haproxy/
sudo cp haproxy.cfg haproxy.cfg.bak


```

### 1.2. Limpieza de opciones SSL/TLS que no vamos a usar

Como en esta capa perimetral vamos a trabajar únicamente en **HTTP plano**, hemos quitado del bloque `global` las líneas que vienen por defecto para certificados y cifrado SSL/TLS, dejando el archivo más limpio y fácil de leer:

```
# Directivas eliminadas de /etc/haproxy/haproxy.cfg:
# ca-base /etc/ssl/certs
# crt-base /etc/ssl/private
# ssl-default-bind-ciphers ...
# ssl-default-bind-ciphersuites ...
# ssl-default-bind-options ssl-min-ver TLSv1.2 no-tls-tickets


```

### 1.3. Panel web de estadísticas (`stats`)

Para poder ver de un vistazo qué nodos están respondiendo y cómo se reparte el tráfico, hemos activado el panel propio de HAProxy en el puerto `8404`. Así podemos abrirlo desde el navegador en `http://192.168.120.141:8404/stats` (o en la IP del Nodo 4) con refresco automático cada 10 segundos:

```
listen stats
    bind *:8404
    stats enable
    stats uri /stats
    stats refresh 10s


```

### 1.4. Enrutamiento hacia k3s y comprobación de salud (`k3s_fastapi_backend`)

Aquí es donde ocurre la magia del balanceo. Configuramos el `frontend` para que escuche peticiones en el puerto `80` y las pase al grupo `k3s_fastapi_backend`. Dentro de ese backend repartimos las peticiones por turnos (`roundrobin`) entre los cuatro nodos trabajadores (`nodo1` a `nodo4`) apuntando al `NodePort 30080`.

Además, en lugar de mirar solo si el puerto está abierto, le pedimos a HAProxy que haga un `GET /health` cada 3 segundos y compruebe que responde `200 OK`. Si un nodo falla 3 veces seguidas, HAProxy deja de enviarle tráfico hasta que vuelva a responder bien 2 veces seguidas. En `defaults` mantenemos también las páginas de error HTTP estándar (`/etc/haproxy/errors/*.http`) y los tiempos de espera (`5000` ms de conexión y `50000` ms para cliente/servidor).

Así queda el archivo completo `haproxy.cfg` antes de levantarlo:

```
global
        log /dev/log    local0
        log /dev/log    local1 notice
        chroot /var/lib/haproxy
        stats socket /run/haproxy/admin.sock mode 660 level admin
        stats timeout 30s
        user haproxy
        group haproxy
        daemon

defaults
        log     global
        mode    http
        option  httplog
        option  dontlognull
        timeout connect 5000
        timeout client  50000
        timeout server  50000
        errorfile 400 /etc/haproxy/errors/400.http
        errorfile 403 /etc/haproxy/errors/403.http
        errorfile 408 /etc/haproxy/errors/408.http
        errorfile 500 /etc/haproxy/errors/500.http
        errorfile 502 /etc/haproxy/errors/502.http
        errorfile 503 /etc/haproxy/errors/503.http
        errorfile 504 /etc/haproxy/errors/504.http

listen stats
    bind *:8404
    stats enable
    stats uri /stats
    stats refresh 10s

frontend http_front
    bind *:80
    default_backend k3s_fastapi_backend


backend k3s_fastapi_backend
    balance roundrobin
    option httpchk GET /health
    http-check expect status 200
    server nodo1 192.168.120.141:30080 check inter 3000 rise 2 fall 3
    server nodo2 192.168.120.145:30080 check inter 3000 rise 2 fall 3
    server nodo3 192.168.120.149:30080 check inter 3000 rise 2 fall 3
    server nodo4 192.168.120.153:30080 check inter 3000 rise 2 fall 3


```

### 1.5. Arrancar el servicio y dejarlo activo al inicio

Una vez guardados los cambios en `/etc/haproxy/haproxy.cfg`, habilitamos el servicio para que arranque solo si se reinicia la máquina y lo reiniciamos en el momento para aplicar la configuración:

```
sudo systemctl enable haproxy && sudo systemctl restart haproxy


```

## 2. Automatización de HAProxy con Ansible (`haproxy.yml`)

Para no depender de cambios manuales nodo por nodo y asegurarnos de que el Nodo 1 y el Nodo 4 tengan exactamente la misma configuración, hemos pasado todo el proceso de HAProxy a un playbook de Ansible (`haproxy.yml`) dentro de nuestro repositorio.

Este playbook se lanza sobre el grupo `haproxy` del inventario y se encarga de:

1. **Instalar HAProxy:** Actualiza la caché de `apt` e instala el paquete si no estaba ya presente.

2. **Copiar y validar la configuración:** Lleva nuestro `haproxy.cfg` a `/etc/haproxy/haproxy.cfg`, guarda una copia de seguridad automática (`backup: true`) y pasa `haproxy -c -f %s` antes de aplicarlo. Si detecta cambios en el archivo, lanza el *handler* para reiniciar el servicio.

3. **Asegurar el servicio:** Comprueba que `haproxy` esté arrancado y habilitado en el arranque del sistema.

4. **Comprobar los puertos:** Verifica con `wait_for` que tanto el puerto `80` como el `8404` estén abiertos y escuchando en ambos nodos.

```
---
- hosts: haproxy
  name: Despligue HAProxy en Nodo 1 y Nodo 4
  become: true
  vars:
    haproxy_packages:
      - haproxy
    haproxy_config_src: ../files/haproxy.cfg
    haproxy_config_dest: /etc/haproxy/haproxy.cfg
    haproxy_ports:
      - 80
      - 8404

  tasks:
    - name: Permitir enlazar la IP virtual aunque el nodo sea backup
      sysctl:
        name: net.ipv4.ip_nonlocal_bind
        value: '1'
        state: present
        reload: yes

    - name: Instalar paquetes de HAProxy
      ansible.builtin.apt:
        name: "{{ haproxy_packages }}"
        state: present
        update_cache: true

    - name: Copiar configuracion de HAProxy validando sintaxis
      ansible.builtin.copy:
        src: "{{ haproxy_config_src }}"
        dest: "{{ haproxy_config_dest }}"
        owner: root
        group: root
        mode: "0644"
        validate: "haproxy -c -f %s"
      notify: restart haproxy service

    - name: Iniciar y habilitar servicio HAProxy
      ansible.builtin.service:
        name: haproxy
        state: started
        enabled: true

    - name: Verificar puertos activos en balanceadores
      ansible.builtin.wait_for:
        port: "{{ item }}"
        host: "{{ ansible_host }}"
        timeout: 5
      loop: "{{ haproxy_ports }}"

  handlers:
    - name: restart haproxy service
      ansible.builtin.service:
        name: haproxy
        state: restarted
        enabled: true



```

## 3. Alta disponibilidad con Keepalived y la IP Virtual (VIP)

Con HAProxy funcionando en ambos nodos, el siguiente paso es montar **Keepalived** para gestionar la **IP Virtual (`192.168.120.160`)** mediante el protocolo VRRP y evitar que un fallo en el Nodo 1 deje fuera de servicio la entrada al clúster.

### 3.1. Archivos de configuración (`keepalived_master.conf` y `keepalived_backup.conf`)

Hemos preparado dos ficheros de configuración muy parecidos, uno para cada nodo, que comparten estos elementos clave:

* **Vigilancia del proceso (`vrrp_script chk_haproxy`):** Cada `2` segundos ejecuta `/usr/bin/killall -0 haproxy` para comprobar si HAProxy sigue vivo. Mientras funcione, suma `weight 2` a la prioridad del nodo; si HAProxy cae en el Nodo 1, pierde ese peso y el Nodo 4 toma el relevo de inmediato.

* **Instancia VRRP (`VI_1`):** Ambos nodos hablan por la interfaz `eth0` usando el mismo identificador (`virtual_router_id 51`) y la misma contraseña (`auth_pass haproxy_vip_pass`), compartiendo la IP Virtual `192.168.120.160/24`.

* **Roles y prioridades:** El **Nodo 1** actúa como `MASTER` con `priority 101` (por lo que en condiciones normales tiene la VIP asignada) y el **Nodo 4** queda en espera como `BACKUP` con `priority 100`.

**Configuración del Nodo 1 (`keepalived_master.conf`):**

```
vrrp_script chk_haproxy {
    script "/usr/bin/killall -0 haproxy"
    interval 2
    weight 2
}

vrrp_instance VI_1 {
    state MASTER
    interface eth0
    virtual_router_id 51
    priority 101
    advert_int 1

    authentication {
        auth_type PASS
        auth_pass haproxy_vip_pass
    }

    virtual_ipaddress {
        192.168.120.160/24
    }

    track_script {
        chk_haproxy
    }
}


```

**Configuración del Nodo 4 (`keepalived_backup.conf`):**

```
vrrp_script chk_haproxy {
    script "/usr/bin/killall -0 haproxy"
    interval 2
    weight 2
}

vrrp_instance VI_1 {
    state BACKUP
    interface eth0
    virtual_router_id 51
    priority 100
    advert_int 1

    authentication {
        auth_type PASS
        auth_pass haproxy_vip_pass
    }

    virtual_ipaddress {
        192.168.120.160/24
    }

    track_script {
        chk_haproxy
    }
}


```

### 3.2. Playbook de Keepalived (`keepalived.yml`)

Por último, automatizamos el despliegue con `keepalived.yml`. Este playbook instala `keepalived` junto con `psmisc` (necesario para disponer del comando `killall`), copia `keepalived_master.conf` en `nodo1` y `keepalived_backup.conf` en `nodo4` dentro de `/etc/keepalived/keepalived.conf`, reinicia el servicio si detecta cambios y lo deja habilitado en `systemd`:

```
---
- hosts: haproxy
  name: Despliegue Keepalived y VIP en Nodo 1 y Nodo 4
  become: true
  vars:
    keepalived_packages:
      - keepalived
      - psmisc
    keepalived_config_dest: /etc/keepalived/keepalived.conf

  tasks:
    - name: Instalar paquetes de Keepalived
      ansible.builtin.apt:
        name: "{{ keepalived_packages }}"
        state: present
        update_cache: true

    - name: Copiar configuracion de Keepalived MASTER en Nodo 1
      ansible.builtin.copy:
        src: ../files/keepalived_master.conf
        dest: "{{ keepalived_config_dest }}"
        owner: root
        group: root
        mode: "0644"
      when: inventory_hostname == 'nodo1'
      notify: restart keepalived service

    - name: Copiar configuracion de Keepalived BACKUP en Nodo 4
      ansible.builtin.copy:
        src: ../files/keepalived_backup.conf
        dest: "{{ keepalived_config_dest }}"
        owner: root
        group: root
        mode: "0644"
      when: inventory_hostname == 'nodo4'
      notify: restart keepalived service

    - name: Iniciar y habilitar servicio Keepalived
      ansible.builtin.service:
        name: keepalived
        state: started
        enabled: true

  handlers:
    - name: restart keepalived service
      ansible.builtin.service:
        name: keepalived
        state: restarted
        enabled: true
	



```
