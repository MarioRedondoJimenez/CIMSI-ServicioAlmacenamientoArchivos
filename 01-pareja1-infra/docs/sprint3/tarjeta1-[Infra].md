# Tarjeta 1 [Infra] - Sprint 3

## 1. Diagnóstico inicial del disco de 40 GB y `/mnt/backups` en Nodo 5

Antes de aplicar la separación de volúmenes y la automatización con Ansible, se comprobó el montaje actual del disco de 40 GB y el estado del directorio `/mnt/backups` en el **Nodo 5** (`TGCIMSI26T06-nodo5`):

### 1.1. Espacio en disco local en `/mnt/data/prometheus`
Mostramos el espacio en disco local, ocupado y libre del sistema de archivos donde está montada la carpeta `/mnt/data/prometheus`:

```bash
df -h /mnt/data/prometheus
```

**Salida:**
```text
Filesystem      Size  Used Avail Use% Mounted on
/dev/sdb         40G  493M   37G   2% /mnt/data/prometheus
```

### 1.2. Contenido y enlaces simbólicos en `/mnt/backups`
Listamos todos los archivos y subdirectorios que hay dentro de `/mnt/backups` con su información detallada:

```bash
ls -la /mnt/backups
```

**Salida:**
```text
total 8
drwxr-xr-x 2 root root 4096 Dec  1 15:42 .
drwxr-xr-x 4 root root 4096 Dec  1 15:42 ..
lrwxrwxrwx 1 root root   34 Dec  1 15:42 minio -> /mnt/data/prometheus/backups/minio
lrwxrwxrwx 1 root root   34 Dec  1 15:42 mysql -> /mnt/data/prometheus/backups/mysql
```

---

## 2. Automatización de la reserva de espacio con Ansible (`backups-nodo5.yml`)

Para tener físicamente dividido el almacenamiento destinado a las copias de seguridad sin tener que desmontar el disco `/dev/sdb` ni interrumpir el servicio de Prometheus en ejecución, se modificó el playbook `backups-nodo5.yml` incorporando un volumen dedicado de **25 GiB** (`/mnt/data/prometheus/backups.img`).

### 2.1. Desglose de las modificaciones en el playbook

* **Definición de la imagen de disco (`backup_img`):** define la ruta del fichero de imagen de disco de 25 GiB:
  ```yaml
  backup_img: /mnt/data/prometheus/backups.img
  ```

* **Creación, formateo y montaje persistente:** creamos un fichero de imagen de 25 GiB (`/mnt/data/prometheus/backups.img`), lo formateamos en `ext4` de manera idempotente y lo montamos como dispositivo *loop* en `/mnt/data/prometheus/backups` dejándolo registrado en `/etc/fstab` (con dependencia de montaje sobre `/mnt/data/prometheus` para evitar fallos en los reinicios):
  ```yaml
  - name: Crear el archivo de 25 GiB para los backups
    community.general.filesize:
      path: "{{ backup_img }}"
      size: "{{ backup_quota_gib }}GiB"

  - name: Formatear el archivo como ext4
    community.general.filesystem:
      fstype: ext4
      dev: "{{ backup_img }}"

  - name: Montar el archivo en /mnt/data/prometheus/backups (queda en fstab)
    ansible.posix.mount:
      path: "{{ backup_base_dir }}"
      src: "{{ backup_img }}"
      fstype: ext4
      opts: loop,nofail,x-systemd.requires-mounts-for=/mnt/data/prometheus
      state: mounted
  ```

* **Definición del grupo de backups:** definimos el grupo de usuarios (`backups`, con identificador numérico fijo `3000`) que tendrá permiso para escribir en las carpetas de copias de seguridad del Nodo 5:
  ```yaml
  backup_group: backups
  backup_gid: 3000
  ```

* **Creación del grupo en el sistema:** creamos en el Nodo 5 el grupo del sistema `backups` con el identificador numérico fijo `3000`, garantizando que los directorios de copias de seguridad tengan siempre un propietario consistente al que asignar permisos de escritura sin recurrir a `root`:
  ```yaml
  - name: Crear el grupo de backups con GID fijo
    ansible.builtin.group:
      name: "{{ backup_group }}"
      gid: "{{ backup_gid }}"
  ```

* **Creación de directorios reales con herencia de grupo (`setgid`):** este bloque crea los subdirectorios reales de destino (`mysql` y `minio`) dentro de `/mnt/data/prometheus/backups` y les asigna el grupo `backups` junto con los permisos `2770`:
  ```yaml
  - name: Crear directorios reales en /mnt/data/prometheus/backups
    ansible.builtin.file:
      path: "{{ item.real_path }}"
      state: directory
      owner: root
      group: "{{ backup_group }}"
      mode: "2770"
    loop: "{{ backup_targets }}"
  ```

---

## 3. Verificación de montaje, permisos y persistencia tras reinicio

### 3.1. Registro persistente en `/etc/fstab`
Comprobamos que se ha registrado correctamente el montaje de `backups.img` mediante `cat /etc/fstab`:

```text
LABEL=cloudimg-rootfs   /               ext4    discard,commit=30,errors=remount-ro     0 1
LABEL=BOOT              /boot           ext4    defaults                                0 2
LABEL=UEFI              /boot/efi       vfat    umask=0077                              0 1

UUID=117d248a-66b4-4441-a978-0a47921d0f24 /mnt/data/prometheus ext4 defaults,nofail 0 2
/mnt/data/prometheus/backups.img /mnt/data/prometheus/backups ext4 loop,nofail,x-systemd.requires-mounts-for=/mnt/data/prometheus 0 0
```

### 3.2. Desmontaje y remontaje automático desde `/etc/fstab`
Desmontamos `/mnt/data/prometheus/backups` y lo volvemos a montar leyendo directamente `/etc/fstab` para comprobar que el sistema es capaz de levantar el volumen por sí solo a partir de la configuración persistente, verificando después con `findmnt` que el dispositivo `/dev/loop0` queda correctamente montado en formato `ext4`:

```bash
ubuntu@TGCIMSI26T06-nodo5:~/ansible$ sudo umount /mnt/data/prometheus/backups
ubuntu@TGCIMSI26T06-nodo5:~/ansible$ sudo mount -a
mount: (hint) your fstab has been modified, but systemd still uses
       the old version; use 'systemctl daemon-reload' to reload.
ubuntu@TGCIMSI26T06-nodo5:~/ansible$ findmnt /mnt/data/prometheus/backups
TARGET                       SOURCE     FSTYPE OPTIONS
/mnt/data/prometheus/backups /dev/loop0 ext4   rw,relatime
```

### 3.3. Comprobación de enlaces simbólicos, destino real y permisos
Se confirma que tanto los enlaces simbólicos de acceso como los directorios reales con sus nuevos permisos de grupo dentro de la imagen de 25 GiB se han configurado correctamente:

```bash
ubuntu@TGCIMSI26T06-nodo5:~/ansible$ ls -l /mnt/backups
total 0
lrwxrwxrwx 1 root root 34 Dec  1 15:42 minio -> /mnt/data/prometheus/backups/minio
lrwxrwxrwx 1 root root 34 Dec  1 15:42 mysql -> /mnt/data/prometheus/backups/mysql
ubuntu@TGCIMSI26T06-nodo5:~/ansible$ ls -ld /mnt/backups/mysql/ /mnt/backups/minio/
drwxrws--- 2 root backups 4096 Dec  7 09:39 /mnt/backups/minio/
drwxrws--- 2 root backups 4096 Dec  7 09:39 /mnt/backups/mysql/
```

### 3.4. Supervivencia tras reinicio (`sudo reboot`)
Tras reiniciar el Nodo 5 (`sudo reboot`), comprobamos que toda la configuración de almacenamiento sobrevive al arranque de forma automática:

```bash
ubuntu@TGCIMSI26T06-nodo5:~$ findmnt /mnt/data/prometheus
TARGET               SOURCE   FSTYPE OPTIONS
/mnt/data/prometheus /dev/sdb ext4   rw,relatime
ubuntu@TGCIMSI26T06-nodo5:~$ findmnt /mnt/data/prometheus/backups
TARGET                       SOURCE     FSTYPE OPTIONS
/mnt/data/prometheus/backups /dev/loop0 ext4   rw,relatime
ubuntu@TGCIMSI26T06-nodo5:~$ df -h /mnt/data/prometheus/backups
Filesystem      Size  Used Avail Use% Mounted on
/dev/loop0       25G   32K   24G   1% /mnt/data/prometheus/backups
ubuntu@TGCIMSI26T06-nodo5:~$ ls -l /mnt/backups
total 0
lrwxrwxrwx 1 root root 34 Dec  1 15:42 minio -> /mnt/data/prometheus/backups/minio
lrwxrwxrwx 1 root root 34 Dec  1 15:42 mysql -> /mnt/data/prometheus/backups/mysql
ubuntu@TGCIMSI26T06-nodo5:~/ansible$ ls -ld /mnt/backups/mysql/ /mnt/backups/minio/
drwxrws--- 2 root backups 4096 Dec  7 09:39 /mnt/backups/minio/
drwxrws--- 2 root backups 4096 Dec  7 09:39 /mnt/backups/mysql/
```

---

## 4. Criterio de Cierre

### 4.1. Verificación de idempotencia (`changed=0`, `failed=0`)
Ejecutamos por segunda vez el playbook `backups-nodo5.yml` y comprobamos que finaliza sin errores ni cambios adicionales:

```text
PLAY [Preparar directorios y enlaces simbolicos de backup en Nodo 5] ***********

TASK [Gathering Facts] *********************************************************
ok: [nodo5]

TASK [Asegurar que existe el directorio /mnt/backups] **************************
ok: [nodo5]

TASK [Crear el archivo de 25 GiB para los backups] *****************************
ok: [nodo5]

TASK [Formatear el archivo como ext4] ******************************************
ok: [nodo5]

TASK [Montar el archivo en /mnt/data/prometheus/backups (queda en fstab)] ******
ok: [nodo5]

TASK [Crear el grupo de backups con GID fijo] **********************************
ok: [nodo5]

TASK [Crear directorios reales en /mnt/data/prometheus/backups] ****************
ok: [nodo5] => (item={'name': 'mysql', 'real_path': '/mnt/data/prometheus/backups/mysql', 'link_path': '/mnt/backups/mysql'})
ok: [nodo5] => (item={'name': 'minio', 'real_path': '/mnt/data/prometheus/backups/minio', 'link_path': '/mnt/backups/minio'})

TASK [Crear enlaces simbolicos en /mnt/backups hacia /mnt/data/prometheus/backups] ***
ok: [nodo5] => (item={'name': 'mysql', 'real_path': '/mnt/data/prometheus/backups/mysql', 'link_path': '/mnt/backups/mysql'})
ok: [nodo5] => (item={'name': 'minio', 'real_path': '/mnt/data/prometheus/backups/minio', 'link_path': '/mnt/backups/minio'})

PLAY RECAP *********************************************************************
nodo5                      : ok=8    changed=0    unreachable=0    failed=0    skipped=0    rescued=0    ignored=0
```

### 4.2. Comprobación final de permisos y grupos
Comprobamos que los montajes están en el grupo indicado y con los permisos otorgados mediante los comandos `ls -l /mnt/backups` y `ls -ld /mnt/backups/mysql/ /mnt/backups/minio/`. Las salidas obtenidas son:

```text
total 0
lrwxrwxrwx 1 root root 34 Dec  1 15:42 minio -> /mnt/data/prometheus/backups/minio
lrwxrwxrwx 1 root root 34 Dec  1 15:42 mysql -> /mnt/data/prometheus/backups/mysql
```

```text
drwxrws--- 2 root backups 4096 Dec  7 09:39 /mnt/backups/minio/
drwxrws--- 2 root backups 4096 Dec  7 09:39 /mnt/backups/mysql/
```

---

## 5. Código completo del playbook (`backups-nodo5.yml`)

Este es el playbook `backups-nodo5.yml` con todas las modificaciones realizadas en esta tarjeta:

```yaml
---
- name: Preparar directorios y enlaces simbolicos de backup en Nodo 5
  hosts: obs
  become: true
  vars:
    backup_base_dir: /mnt/data/prometheus/backups
    backup_quota_gib: 25
    backup_img: /mnt/data/prometheus/backups.img
    backup_group: backups
    backup_gid: 3000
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

    - name: Crear el archivo de 25 GiB para los backups
      community.general.filesize:
        path: "{{ backup_img }}"
        size: "{{ backup_quota_gib }}GiB"

    - name: Formatear el archivo como ext4
      community.general.filesystem:
        fstype: ext4
        dev: "{{ backup_img }}"

    - name: Montar el archivo en /mnt/data/prometheus/backups (queda en fstab)
      ansible.posix.mount:
        path: "{{ backup_base_dir }}"
        src: "{{ backup_img }}"
        fstype: ext4
        opts: loop,nofail,x-systemd.requires-mounts-for=/mnt/data/prometheus
        state: mounted

    - name: Crear el grupo de backups con GID fijo
      ansible.builtin.group:
        name: "{{ backup_group }}"
        gid: "{{ backup_gid }}"

    - name: Crear directorios reales en /mnt/data/prometheus/backups
      ansible.builtin.file:
        path: "{{ item.real_path }}"
        state: directory
        owner: root
        group: "{{ backup_group }}"
        mode: "2770"
      loop: "{{ backup_targets }}"

    - name: Crear enlaces simbolicos en /mnt/backups hacia /mnt/data/prometheus/backups
      ansible.builtin.file:
        src: "{{ item.real_path }}"
        dest: "{{ item.link_path }}"
        state: link
        force: true
      loop: "{{ backup_targets }}"
```
