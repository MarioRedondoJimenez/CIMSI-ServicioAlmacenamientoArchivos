#!/bin/bash

PRUEBA=$1
if [ -z "$PRUEBA" ]; then
  echo "Uso: ./experimento2.sh 300   (o el valor de tolerationSeconds que estes probando)"
  exit 1
fi

NODO=tgcimsi26t06-nodo3
IP=192.168.120.149

mkdir -p ~/pareja1/tests
cd ~/pareja1/tests

# 0. Poner el tolerationSeconds que toca en el despliegue
echo "Aplicando tolerationSeconds $PRUEBA al despliegue..."
kubectl patch deployment file-storage-api -n core -p '{"spec":{"template":{"spec":{"tolerations":[{"key":"node.kubernetes.io/not-ready","operator":"Exists","effect":"NoExecute","tolerationSeconds":'$PRUEBA'},{"key":"node.kubernetes.io/unreachable","operator":"Exists","effect":"NoExecute","tolerationSeconds":'$PRUEBA'}]}}}}'
kubectl rollout status deployment/file-storage-api -n core

# Comprobar que hay un pod de la API en el nodo que vamos a parar
for INTENTO in 1 2 3 4 5; do
  if kubectl get pods -n core -o wide --no-headers | grep file-storage-api | grep -q $NODO; then
    break
  fi
  echo "No hay pod de la API en $NODO, borro uno para recolocarlo"
  OTRO=$(kubectl get pods -n core --no-headers | grep file-storage-api | cut -d" " -f1 | head -1)
  kubectl delete pod $OTRO -n core
  kubectl rollout status deployment/file-storage-api -n core
done

POD_NODO=$(kubectl get pods -n core -o wide --no-headers | grep file-storage-api | grep $NODO | cut -d" " -f1)
if [ -z "$POD_NODO" ]; then
  echo "No he conseguido un pod de la API en $NODO. Cancelo."
  exit 1
fi
echo "Tolerancias del pod $POD_NODO:"
kubectl describe pod $POD_NODO -n core | grep -A2 Tolerations
echo ""

# Pods de la API que hay ahora
ANTES=$(kubectl get pods -n core --no-headers | grep file-storage-api | cut -d" " -f1)
echo "Pods de la API antes del fallo:"
echo "$ANTES"
echo ""

~/carga.sh > /dev/null &
sleep 1

EMPEZAR=$(date +%s)
echo "Empezamos en el instante: $EMPEZAR (prueba con tolerationSeconds $PRUEBA)"
sleep 10

# 1. Parar el agente del nodo
INICIO=$(date +%s%3N)
ssh ubuntu@$IP "sudo systemctl stop k3s-agent"
echo "Parado k3s-agent en $NODO"

# 2. Esperar a que el nodo pase a NotReady
while ! kubectl get node $NODO | grep -q NotReady; do
  sleep 1
done
NOTREADY=$(date +%s%3N)
echo "El nodo esta NotReady"

# 3. Esperar a que aparezca un pod nuevo de la API
NUEVO=""
while [ -z "$NUEVO" ]; do
  sleep 1
  NUEVO=$(kubectl get pods -n core --no-headers | grep file-storage-api | cut -d" " -f1 | grep -v -F "$ANTES")
done
CREADO=$(date +%s%3N)
echo "Pod nuevo creado: $NUEVO"

# 4. Esperar a que el pod nuevo este Ready
kubectl wait --for=condition=Ready pod/$NUEVO -n core --timeout=900s
READY=$(date +%s%3N)
echo "El pod nuevo esta Ready"

# 5. Recuperar el nodo
ssh ubuntu@$IP "sudo systemctl start k3s-agent"
kubectl wait --for=condition=Ready node/$NODO --timeout=300s
echo "Nodo recuperado"
sleep 10

touch parar
sleep 1

# Resultados
PERDIDAS=$(wc -l < fallos.log)
PRIMERO=$(head -1 fallos.log)
ULTIMO=$(tail -1 fallos.log)

if [ $PERDIDAS -gt 0 ]; then
  VENTANA=$((ULTIMO - PRIMERO))
else
  VENTANA=0
fi

echo "-----------------------------------------------------------------------------------------" >> resultados2.txt
echo "Resultados del test $EMPEZAR (tolerationSeconds $PRUEBA)" >> resultados2.txt
echo "hasta NotReady: $((NOTREADY - INICIO)) ms" >> resultados2.txt
echo "reubicacion (NotReady -> pod creado): $((CREADO - NOTREADY)) ms" >> resultados2.txt
echo "pod creado -> Ready: $((READY - CREADO)) ms" >> resultados2.txt
echo "total hasta Ready: $((READY - INICIO)) ms" >> resultados2.txt
echo "ventana caida: $VENTANA ms | perdidas: $PERDIDAS" >> resultados2.txt

cp carga.log carga2_$PRUEBA.log
kubectl get events -A --sort-by=.lastTimestamp > eventos_$PRUEBA.log

# 6. Dejar el despliegue como estaba (sin tolerancias propias)
kubectl patch deployment file-storage-api -n core -p '{"spec":{"template":{"spec":{"tolerations":null}}}}'
kubectl rollout status deployment/file-storage-api -n core

echo ""
cat resultados2.txt
echo "TEST FINALIZADO"