# Tarjeta 3 Sprint 2

## 1. Creación  de directorios para backups mediante ansible

Debido a que solo tenemos un disco en el Nodo 5, montaremos los directorios backups en el montaje del único disco que es el montaje de prometheus ( /mnt/data/prometheus).

Para que quede más limpio crearemos enlaces simbólicos para que al acceder o buscar el directorio o el contenido /mnt/backups/* nos lleve a /mnt/data/prometheus/backups. 

Para todo esto crearemos un playbook de ansible llamado backups-nodo5.yml que se creará en la ruta ansible/playbooks del Nodo 5. El contenido de este es el siguiente:

```yaml
---
- name: Preparar directorios y enlaces simbolicos de backup en Nodo 5
  hosts: obs
  become: true
  vars:
    backup_base_dir: /mnt/data/prometheus/backups
    backup_quota_gib: 25
    backup_targets:
      - name: mysql
        real_path: /mnt/data/prometheus/backups/mysql
        link_path: /mnt/backups/mysql
      - name: minio
        real_path: /mnt/data/prometheus/backups/minio
        link_path: /mnt/backups/minio

  tasks:
    - name: Asegurar que existe el directorio /mnt/backups
      ansible.builtin.file:
        path: /mnt/backups
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Crear directorios reales en /mnt/data/prometheus/backups
      ansible.builtin.file:
        path: "{{ item.real_path }}"
        state: directory
        owner: root
        group: root
        mode: "0750"
      loop: "{{ backup_targets }}"

    - name: Crear enlaces simbolicos en /mnt/backups hacia /mnt/data/prometheus/backups
      ansible.builtin.file:
        src: "{{ item.real_path }}"
        dest: "{{ item.link_path }}"
        state: link
        force: true
      loop: "{{ backup_targets }}"
```

Ahora comprobamos que funciona correctamente mediante ansible-playbook -i inventory.ini playbooks/backups-nodo5.yml. 

Este es el resultado esperado tras ejecutarlo por segunda vez:

```text
PLAY [Preparar directorios y enlaces simbolicos de backup en Nodo 5] ***********

TASK [Gathering Facts] *********************************************************
ok: [nodo5]

TASK [Asegurar que existe el directorio /mnt/backups] **************************
ok: [nodo5]

TASK [Crear directorios reales en /mnt/data/prometheus/backups] ****************
ok: [nodo5] => (item={'name': 'mysql', 'real_path': '/mnt/data/prometheus/backups/mysql', 'link_path': '/mnt/backups/mysql'})
ok: [nodo5] => (item={'name': 'minio', 'real_path': '/mnt/data/prometheus/backups/minio', 'link_path': '/mnt/backups/minio'})

TASK [Crear enlaces simbolicos en /mnt/backups hacia /mnt/data/prometheus/backups] ***
ok: [nodo5] => (item={'name': 'mysql', 'real_path': '/mnt/data/prometheus/backups/mysql', 'link_path': '/mnt/backups/mysql'})
ok: [nodo5] => (item={'name': 'minio', 'real_path': '/mnt/data/prometheus/backups/minio', 'link_path': '/mnt/backups/minio'})

PLAY RECAP *********************************************************************
nodo5                      : ok=4    changed=0    unreachable=0    failed=0    skipped=0    rescued=0    ignored=0
```

## 2. Verificación de espacio libre y conectividad interna de cluster hacia Nodo 5

Como último paso nos queda comprobar el espacio libre en el Nodo 5 y comprobar la conectividad interna entre el Nodo 5 y los nodos del cluster.

- Comprobación de espacio libre del 
Nodo 5 mediante comando df -h:

```text
Filesystem      Size  Used Avail Use% Mounted on
tmpfs           795M  2.7M  792M   1% /run
/dev/sda1        19G  7.2G   12G  40% /
tmpfs           3.9G     0  3.9G   0% /dev/shm
tmpfs           5.0M     0  5.0M   0% /run/lock
/dev/sdb         40G   36K   38G   1% /mnt/data/prometheus
/dev/sda16      881M  117M  702M  15% /boot
/dev/sda15      105M  6.2M   99M   6% /boot/efi
tmpfs           795M   12K  795M   1% /run/user/1000
```

- Comprobación conectividad interna entre Nodo 5 y nodos del cluster mediant el comando ssh:
Debes poder conectarte a todos los nodos mediante ssh desde el Nodo 5

## 3. Criterio de cierre

Para verificar y cerrar la tarjeta debemos comprobar que ambos directorios existen con los permisos correctos y espacio disponible verificado.

- Aquí está la comprobación ejecutada para comprobar la existencia de la ruta:

```text
ubuntu@TGCIMSI26T06-nodo5:~$ ls -ld /mnt/backups/mysql /mnt/backups/minio
lrwxrwxrwx 1 root root 34 Dec  1 15:42 /mnt/backups/minio -> /mnt/data/prometheus/backups/minio
lrwxrwxrwx 1 root root 34 Dec  1 15:42 /mnt/backups/mysql -> /mnt/data/prometheus/backups/mysql
```

- Aquí está la comprobación ejecutada para comprobar los permisos:

```text
ubuntu@TGCIMSI26T06-nodo5:~$ sudo ls -ld /mnt/data/prometheus/backups /mnt/data/prometheus/backups/mysql /mnt/data/prometheus/backups/minio
drwxr-x--- 4 root root 4096 Dec  1 15:42 /mnt/data/prometheus/backups
drwxr-x--- 2 root root 4096 Dec  1 15:42 /mnt/data/prometheus/backups/minio
drwxr-x--- 2 root root 4096 Dec  1 15:42 /mnt/data/prometheus/backups/mysql
```
