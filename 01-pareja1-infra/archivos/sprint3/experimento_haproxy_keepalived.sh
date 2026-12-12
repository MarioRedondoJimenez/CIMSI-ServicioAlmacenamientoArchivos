#!/bin/bash

./carga.sh &
sleep 1

EMPEZAR=$(date +%s)
echo "Empezamos en el instante: $EMPEZAR"
echo ""
sleep 10

INICIO=$(date +%s%3N)
ssh ubuntu@192.168.120.141 "sudo systemctl stop haproxy"
echo "Apagamos HAProxy en el nodo1"
echo ""
while ! ssh ubuntu@192.168.120.153 "ip -br a | grep 192.168.120.160" > /dev/null; do
        sleep 0.1
done
SALTO=$(date +%s%3N)
echo "El VIP ha llegado al nodo4"
echo "Esperamos 10 segundos"
echo ""
sleep 10


ssh ubuntu@192.168.120.141 "sudo systemctl start haproxy"
echo "Encendemos HAProxy en el nodo1"
while ! ssh ubuntu@192.168.120.141 "ip -br a | grep 192.168.120.160" > /dev/null; do
        sleep 0.1
done
echo "El VIP ha vuelto al nodo1"
echo "Esperamos 5 segundos"
echo ""
sleep 5

touch parar
sleep 1


PERDIDAS=$(wc -l < fallos.log)
PRIMERO=$(head -1 fallos.log)
ULTIMO=$(tail -1 fallos.log)

if [ $PERDIDAS -gt 0 ]; then
        VENTANA=$((ULTIMO - PRIMERO))
else
        VENTANA=0
fi

echo "-----------------------------------------------------------------------------------------" >> resultados.txt
echo "Resultados del test $EMPEZAR" >> resultados.txt
echo "conmutacion: $((SALTO - INICIO)) ms | ventana caida: $VENTANA ms | perdidas: $PERDIDAS" >> resultados.txt

echo "Almacenamos los resultados en resultados.txt"

ssh ubuntu@192.168.120.141 "sudo journalctl -u keepalived --since @$EMPEZAR --no-pager" > vrrp_nodo1_$EMPEZAR.log
ssh ubuntu@192.168.120.153 "sudo journalctl -u keepalived --since @$EMPEZAR --no-pager" > vrrp_nodo4_$EMPEZAR.log

echo "Creamos los archivos  vrrp_nodo1_$EMPEZAR.log y  vrrp_nodo4_$EMPEZAR.log"
echo ""
echo "TEST FINALIZADO"