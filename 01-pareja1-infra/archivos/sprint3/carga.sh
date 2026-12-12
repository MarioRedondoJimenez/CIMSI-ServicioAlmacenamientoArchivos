#!/bin/bash

rm -f carga.log fallos.log parar
touch fallos.log

echo "Empezamos a enviar peticiones y recibir los código de estado"
while [ ! -f parar ]; do
        HORA=$(date +%s%3N)
        CODIGO=$(curl -s -o /dev/null -m 1 -w "%{http_code}" http://192.168.120.160/health)
        echo "$HORA $CODIGO" >> carga.log
        if [ "$CODIGO" != "200" ]; then
                echo "$HORA" >> fallos.log
        fi
        sleep 0.1
done

echo "Terminamos la carga de peticiones a los balanceadores"