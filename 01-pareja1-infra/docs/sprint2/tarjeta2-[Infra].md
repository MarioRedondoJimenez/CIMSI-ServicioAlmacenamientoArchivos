# Tarjeta 2 Sprint 2

## 1. Arreglos de los playbooks creados en la tarjeta 1

Primero de todo, arreglamos la sangría YAML de los playbooks de haproxy y keepalived, enlazamos ambos con import_playbook para lanzarlos desde un único comando y corregimos las comprobaciones wait_for para que no dieran timeout: verificando el puerto 8404 en los balanceadores, el NodePort 30080 en todos los nodos trabajadores y el puerto 80 directamente sobre la VIP (192.168.120.160):

```yaml
---
- hosts: haproxy
  name: Despliegue HAProxy en Nodo 1 y Nodo 4
  become: true
  vars:
    haproxy_packages:
      - haproxy
    haproxy_config_src: ../files/haproxy.cfg
    haproxy_config_dest: /etc/haproxy/haproxy.cfg

  tasks:
    - name: Permitir enlazar la IP virtual aunque el nodo sea backup
      ansible.posix.sysctl:
        name: net.ipv4.ip_nonlocal_bind
        value: "1"
        state: present
        reload: true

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

    - name: Verificar puerto de estadisticas 8404 en cada balanceador
      ansible.builtin.wait_for:
        port: 8404
        host: "{{ ansible_host }}"
        timeout: 5

    - name: Verificar conectividad hacia el NodePort 30080 de los workers
      ansible.builtin.wait_for:
        port: 30080
        host: "{{ hostvars[item]['ansible_host'] }}"
        timeout: 5
      loop: "{{ groups['app'] }}"

  handlers:
    - name: restart haproxy service
      ansible.builtin.service:
        name: haproxy
        state: restarted
        enabled: true

- name: Desplegar Keepalived y VIP
  ansible.builtin.import_playbook: keepalived.yml
```

```yaml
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

    - name: Verificar puerto 80 activo en la VIP 192.168.120.160
      ansible.builtin.wait_for:
        port: 80
        host: 192.168.120.160
        timeout: 5
      run_once: true

  handlers:
    - name: restart keepalived service
      ansible.builtin.service:
        name: keepalived
        state: restarted
        enabled: true
```

## 2. Comunicación VRPP entre Nodo 1 y Nodo 4

El playbook keepalived.yml sigue estando mal, ya que debemos crear la comunicación VRPP entre el nodo 1 y el nodo 4 y que este último se de cuenta cuando el nodo 1 falle. Para esto debemos añadir esta regla justo antes de iniciar el servicio keepalived. Esta es la tarea:

```yaml
    - name: Permitir VRRP desde el otro balanceador
      ansible.builtin.iptables:
        chain: INPUT
        protocol: vrrp
        source: "{{ hostvars[item].ansible_host }}"
        jump: ACCEPT
        action: insert
      loop: "{{ groups['haproxy'] | difference([inventory_hostname]) }}"
```

## 3. Criterio de cierre

Para dar por hecha esta tarjeta debemos realizar los siguientes pasos:

- **Ejecución idempotente:** Lanzar `ansible-playbook -i inventory.ini playbooks/haproxy.yml` y comprobar que termina con `failed=0` (`changed=0` en la segunda ejecución).
- **Simulación de caída en Nodo 1:** Parar el servicio HAProxy en el Nodo 1 (`sudo systemctl stop haproxy`) y comprobar, tras unos 3 segundos aproximadamente, que la VIP ha pasado al Nodo 4 ejecutando en este último `ip -br a | grep 192.168.120.160`.
- **Recuperación del Nodo 1:** Volver a iniciar el servicio en el Nodo 1 (`sudo systemctl start haproxy`) y comprobar que la VIP regresa automáticamente a él.
