# Tarjeta 3: Etiquetado de roles en k3s e inventario de Ansible

## 1. Etiquetacion de nodos

 Vamos a ir asignandoles a los nodos sus roles correspondientes. Los roles son los siguientes y tienen las siguientes asignaciones:

- `haproxy`: nodo (1,4)
- `app`: nodo (1,4)
- `db`: nodo (2,3)
- `storage`: nodo (1-4)
- `obs`: nodo 5

Los hemos asignados de la siguiente forma:

```bash
kubectl label node tgcimsi26t06-nodo1 tgcimsi26t06-nodo4 role.haproxy=true

kubectl label node tgcimsi26t06-nodo1 tgcimsi26t06-nodo2 tgcimsi26t06-nodo3 tgcimsi26t06-nodo4 role.storage=true

kubectl label node tgcimsi26t06-nodo2 tgcimsi26t06-nodo3 role.db=true

kubectl label node tgcimsi26t06-nodo1 tgcimsi26t06-nodo2 tgcimsi26t06-nodo3 tgcimsi26t06-nodo4 role.app=true

kubectl label node tgcimsi26t06-nodo5 role.obs=true
```

Aquí está la comprobación de que funciona mediante el comando `kubectl get nodes -L` :

```text
NAME                 STATUS   ROLES           AGE     VERSION        NODO   ROLE.HAPROXY   ROLE.STORAGE   ROLE.DB   ROLE.APP   ROLE.OBS
tgcimsi26t06-nodo1   Ready    <none>          3d19h   v1.37.2+k3s1   1      true           true                               true
tgcimsi26t06-nodo2   Ready    <none>          3d19h   v1.37.2+k3s1   2                     true           true      true
tgcimsi26t06-nodo3   Ready    <none>          3d19h   v1.37.2+k3s1   3                     true           true      true
tgcimsi26t06-nodo4   Ready    <none>          3d19h   v1.37.2+k3s1   4      true           true                               true
tgcimsi26t06-nodo5   Ready    control-plane   3d19h   v1.37.2+k3s1   5                                                       true
```

## 1. Creación de inventario Ansible

Instalamos ansible con el comando `sudo apt update -y && sudo apt install -y ansible`.

Ahora que ya tenemos ansible vamos a crear el directorio ansible con `mkdr -p ~/ansible` y vamos a crear el archivo `inventory.ini` mediante `nano ~/ansible/inventroy.ini`. Rellenamos el archivo con el siguiente contenido:

```ini
[all:vars]
ansible_user=ubuntu

[all]
nodo1 ansible_host=192.168.120.141
nodo2 ansible_host=192.168.120.145
nodo3 ansible_host=192.168.120.149
nodo4 ansible_host=192.168.120.153
nodo5 ansible_host=192.168.120.157 ansible_connection=local

[haproxy]
nodo1
nodo4

[storage]
nodo1
nodo2
nodo3
nodo4

[db]
nodo2
nodo3

[app]
nodo1
nodo2
nodo3
nodo4

[obs]
nodo5
```

## Tarea 3. Comprobacion con ansible.

Comprobamos la conectividad mediante `ansible all -i ~/ansible/inventory.ini -m ping`. El resultado obtenido fue este:

```text
nodo5 | SUCCESS => {
    "ansible_facts": {
        "discovered_interpreter_python": "/usr/bin/python3"
    },
    "changed": false,
    "ping": "pong"
}
nodo1 | SUCCESS => {
    "ansible_facts": {
        "discovered_interpreter_python": "/usr/bin/python3"
    },
    "changed": false,
    "ping": "pong"
}
nodo4 | SUCCESS => {
    "ansible_facts": {
        "discovered_interpreter_python": "/usr/bin/python3"
    },
    "changed": false,
    "ping": "pong"
}
nodo3 | SUCCESS => {
    "ansible_facts": {
        "discovered_interpreter_python": "/usr/bin/python3"
    },
    "changed": false,
    "ping": "pong"
}
nodo2 | SUCCESS => {
    "ansible_facts": {
        "discovered_interpreter_python": "/usr/bin/python3"
    },
    "changed": false,
    "ping": "pong"
}
```

Para quedarnos tranquilos hacemos también la comprobación de los montajes (realizados en la tarjeta 2) con ansible con `ansible all -i ~/ansible/inventory.ini -m shell -a "df -hT | grep /mnt/data"`. El resultado fue el siguiente:

```text
nodo5 | CHANGED | rc=0 >>
/dev/sdb       ext4    40G   24K   38G   1% /mnt/data/prometheus
nodo1 | CHANGED | rc=0 >>
/dev/sdb       ext4    20G   24K   19G   1% /mnt/data/minio
nodo4 | CHANGED | rc=0 >>
/dev/sdb       ext4    20G   24K   19G   1% /mnt/data/minio
nodo2 | CHANGED | rc=0 >>
/dev/sdb       ext4    20G   24K   19G   1% /mnt/data/minio
/dev/sdc       ext4    20G   24K   19G   1% /mnt/data/mysql
nodo3 | CHANGED | rc=0 >>
/dev/sdb       ext4    20G   24K   19G   1% /mnt/data/minio
/dev/sdc       ext4    20G   24K   19G   1% /mnt/data/mysql
```

## Tarea 4. Documentación

Para esta última tarea hemos creado un archivo llamado [documentación_nodos_namespaces_etiquetas_y_rutas.md](../../../docs/documentación_nodos_namespaces_etiquetas_y_rutas.md) en el que esta toda la información.
