# Tarjeta 2: Preparación y montaje persistente de discos

## Tarea 1. Comprobación previa de discos de cada nodo (evidenciado con `lsblk`)

- **Nodo 1:**

```text
NAME    MAJ:MIN RM  SIZE RO TYPE MOUNTPOINTS
sda       8:0    0   20G  0 disk
├─sda1    8:1    0   19G  0 part /
├─sda14   8:14   0    4M  0 part
├─sda15   8:15   0  106M  0 part /boot/efi
└─sda16 259:0    0  913M  0 part /boot
sdb       8:16   0   20G  0 disk
sr0      11:0    1    4M  1 rom
```

- **Nodo 2:**

```text
NAME    MAJ:MIN RM  SIZE RO TYPE MOUNTPOINTS
sda       8:0    0   20G  0 disk
├─sda1    8:1    0   19G  0 part /
├─sda14   8:14   0    4M  0 part
├─sda15   8:15   0  106M  0 part /boot/efi
└─sda16 259:0    0  913M  0 part /boot
sdb       8:16   0   20G  0 disk
sdc       8:32   0   20G  0 disk
sr0      11:0    1    4M  1 rom
```

- **Nodo 3:**

```text
NAME    MAJ:MIN RM  SIZE RO TYPE MOUNTPOINTS
sda       8:0    0   20G  0 disk
├─sda1    8:1    0   19G  0 part /
├─sda14   8:14   0    4M  0 part
├─sda15   8:15   0  106M  0 part /boot/efi
└─sda16 259:0    0  913M  0 part /boot
sdb       8:16   0   20G  0 disk
sdc       8:32   0   20G  0 disk
sr0      11:0    1    4M  1 rom
```

- **Nodo 4:**

```text
NAME    MAJ:MIN RM  SIZE RO TYPE MOUNTPOINTS
sda       8:0    0   20G  0 disk
├─sda1    8:1    0   19G  0 part /
├─sda14   8:14   0    4M  0 part
├─sda15   8:15   0  106M  0 part /boot/efi
└─sda16 259:0    0  913M  0 part /boot
sdb       8:16   0   20G  0 disk
sr0      11:0    1    4M  1 rom
```

- **Nodo 5:**

```text
NAME    MAJ:MIN RM  SIZE RO TYPE MOUNTPOINTS
sda       8:0    0   20G  0 disk
├─sda1    8:1    0   19G  0 part /var/lib/kubelet/pods/0a84e1ed-4198-4d05-b2f4-4ea1c9b7b624/volume-subpaths/sc-dashboard-provider/grafana/5
│                                /var/lib/kubelet/pods/0a84e1ed-4198-4d05-b2f4-4ea1c9b7b624/volume-subpaths/config/grafana/1
│                                /
├─sda14   8:14   0    4M  0 part
├─sda15   8:15   0  106M  0 part /boot/efi
└─sda16 259:0    0  913M  0 part /boot
sdb       8:16   0   40G  0 disk
sr0      11:0    1    4M  1 rom
```

---

## Tarea 2. Montaje y formateo en `ext4` del disco para MinIO

Este proceso lo vamos a realizar en los nodos 1, 2, 3 y 4. Primero vamos a iniciar sesión como superusuario (`root`) para poder crear las carpetas destino (ya que al trabajar sobre `/mnt` necesitamos permisos de administrador). El comando es `sudo su`.

Creamos sobre `/mnt` las carpetas `data/minio`. Lo vamos a hacer mediante el siguiente comando: `mkdir -p /mnt/data/minio`.

Ahora vamos a formatear en `ext4` el disco de 20G `sdb` (este se encuentra en `/dev/sdb`). Lo hacemos con el comando `mkfs.ext4 /dev/sdb`. Después de esto montamos este disco en la carpeta ya creada mediante el comando `mount /dev/sdb /mnt/data/minio`.

Después de eso copiamos el UUID del disco con `blkid /dev/sdb` y modificamos el archivo de montaje mediante `nano /etc/fstab`. Lo dejaremos en el caso del nodo 1 tal que así:

```text
LABEL=cloudimg-rootfs   /          ext4   discard,commit=30,errors=remount-ro   0 1
LABEL=BOOT              /boot      ext4   defaults                              0 2
LABEL=UEFI              /boot/efi  vfat   umask=0077                            0 1

UUID=933573ee-71fe-436e-b67a-8a4873e3a696 /mnt/data/minio ext4 defaults,nofail 0 2
```

Terminamos el montaje con `mount -a` y lo comprobamos con `df -h | grep /mnt/data/minio`. Esta es la salida obtenida en el nodo 1:

```text
/dev/sdb         20G   24K   19G   1% /mnt/data/minio
```

---

## Tarea 3. Montaje y formateo en `ext4` del disco para MySQL

Como ya estamos como `root` (en los nodos 2 y 3), lo que vamos a hacer es crear la carpeta para el montaje del disco para MySQL. La creamos con el comando `mkdir -p /mnt/data/mysql`.

Ahora vamos a formatear en `ext4` el disco `sdc` mediante el comando `mkfs.ext4 /dev/sdc` y lo montamos en la carpeta de antes con `mount /dev/sdc /mnt/data/mysql`.

Ahora vamos a obtener el UUID del disco con `blkid /dev/sdc` y modificamos el archivo `/etc/fstab` con `nano /etc/fstab`. Lo dejaremos en el nodo 2 tal que así:

```text
LABEL=cloudimg-rootfs   /          ext4   discard,commit=30,errors=remount-ro   0 1
LABEL=BOOT              /boot      ext4   defaults                              0 2
LABEL=UEFI              /boot/efi  vfat   umask=0077                            0 1

UUID=73d562d3-e77c-49fe-8e17-f39294d8f07b /mnt/data/minio ext4 defaults,nofail 0 2

UUID=b2a84433-343d-492a-943e-110dc5195a49 /mnt/data/mysql ext4 defaults,nofail 0 2
```

Terminamos el montaje con `mount -a` y lo comprobamos con `df -h | grep /mnt/data/mysql`. La salida fue la siguiente:

```text
/dev/sdc         20G   24K   19G   1% /mnt/data/mysql
```

---

## Tarea 4. Montaje y formateo en `ext4` del disco para Prometheus

Iniciamos sesión como `root` (en el nodo 5) con `sudo su` y creamos la carpeta donde montaremos el disco `/dev/sdb` con `mkdir -p /mnt/data/prometheus`.

Ahora formateamos el disco en `ext4` con `mkfs.ext4 /dev/sdb` y lo montamos en la carpeta anterior con `mount /dev/sdb /mnt/data/prometheus`.

Obtenemos el UUID del disco con `blkid /dev/sdb` y hacemos `nano /etc/fstab` dejando el archivo tal que así:

```text
LABEL=cloudimg-rootfs   /          ext4   discard,commit=30,errors=remount-ro   0 1
LABEL=BOOT              /boot      ext4   defaults                              0 2
LABEL=UEFI              /boot/efi  vfat   umask=0077                            0 1

UUID=117d248a-66b4-4441-a978-0a47921d0f24 /mnt/data/prometheus ext4 defaults,nofail 0 2
```

Terminamos el montaje con `mount -a` y esto es lo que se muestra por pantalla tras la comprobación con `df -h | grep /mnt/data/prometheus`:

```text
/dev/sdb         40G   24K   38G   1% /mnt/data/prometheus
```

---

## Tarea 5. Montaje Automático

En las tareas anteriores hemos modificado el archivo `/etc/fstab` de cada nodo para que al reiniciar los nodos el montaje siga de forma persistente, haciendo básicamente lo pedido en la tarea 5. Lo único que falta es comprobar que sigue funcionando el clúster.

Esto último lo comprobamos de la siguiente manera y con el siguiente resultado:

```text
ubuntu@TGCIMSI26T06-nodo5:~$ kubectl get nodes
NAME                 STATUS   ROLES           AGE   VERSION
tgcimsi26t06-nodo1   Ready    <none>          47h   v1.37.2+k3s1
tgcimsi26t06-nodo2   Ready    <none>          47h   v1.37.2+k3s1
tgcimsi26t06-nodo3   Ready    <none>          47h   v1.37.2+k3s1
tgcimsi26t06-nodo4   Ready    <none>          47h   v1.37.2+k3s1
tgcimsi26t06-nodo5   Ready    control-plane   47h   v1.37.2+k3s1
```
