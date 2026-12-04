# Informe de pruebas de carga y resiliencia — Sprint 2

**Pareja 4 — Observabilidad y pruebas** · Tarjetas #36, #37, #38 y #39

---

## 1. Objetivo

Medir el rendimiento y la estabilidad del servicio de almacenamiento de archivos bajo carga
concurrente, tanto accediendo directamente a la API (NodePort) como a través del punto de
entrada externo (HAProxy), y comprobar cómo se comporta el servicio cuando cae una réplica
de la API en plena carga.

## 2. Entorno

| Elemento | Valor |
| :--- | :--- |
| Clúster | k3s, 5 nodos (nodo 5: control-plane y monitorización) |
| API | FastAPI, 3 réplicas en los nodos 2, 3 y 4 (namespace `core`), NodePort `30080` |
| Base de datos | MySQL (`mysql-svc.core.svc.cluster.local:3306`) |
| Almacenamiento | MinIO (namespace `storage`) |
| Punto de entrada | HAProxy, IP virtual `192.168.120.160`, puerto 80 |
| Monitorización | Prometheus + Grafana (dashboard «CIMSI — Servicio de almacenamiento») |
| Herramienta de carga | k6 |
| Script | `04-pareja4-observability/load-tests/carga.js` |
| Resultados | `04-pareja4-observability/load-tests/results/*.json` |

Las pruebas se lanzaron desde **dos orígenes distintos**:

| Origen | Pruebas | Motivo |
| :--- | :--- | :--- |
| Portátil del equipo, por Tailscale (8 GB de RAM, conexión doméstica) | Smoke, rampa y estrés contra NodePort | Primera ejecución sin depender de HAProxy |
| Nodo 5, dentro de la red interna | Smoke y rampa contra HAProxy; resiliencia | La IP virtual de HAProxy solo es accesible desde la red interna |

## 3. Metodología

### 3.1. Qué hace cada usuario virtual

Cada usuario virtual (VU) repite este ciclo:

1. Sube un archivo — `POST /files` (espera `201`)
2. Consulta sus metadatos — `GET /files/{id}` (espera `200`)
3. Lista archivos — `GET /files?limit=10` (espera `200`)
4. Descarga el archivo en el 25 % de las vueltas — `GET /files/{id}/download` (espera `200`)
5. Lo borra — `DELETE /files/{id}` (espera `204`), para no llenar MinIO
6. Espera 1 segundo

Tamaño de los archivos subidos: 70 % de 1 KB, 25 % de 1 MB y 5 % de 10 MB. En el escenario
de estrés se excluye el archivo de 10 MB (70 % de 1 KB y 30 % de 1 MB): k6 carga los archivos
en la memoria de cada VU y, con 150 VUs, el de 10 MB habría ocupado ~1,7 GB de RAM en el equipo
generador de carga.

### 3.2. Escenarios

| Escenario | Usuarios | Duración |
| :--- | :--- | :--- |
| Smoke | 1 | 30 s |
| Rampa | 0 → 10 → 30 → 50 → 0 | ~7,5 min |
| Estrés | 0 → 50 → 100 → 150 → 0 | ~6,5 min |
| Resiliencia | 20 constantes | 5 min |

### 3.3. Umbrales de éxito

| Métrica | Umbral |
| :--- | :--- |
| Peticiones fallidas (`http_req_failed`) | < 1 % |
| Comprobaciones correctas (`checks`) | > 99 % |
| p95 de consulta | < 500 ms |
| p95 de listado | < 800 ms |
| p95 de subida | < 3000 ms |

> **p95** = el 95 % de las peticiones tardan menos que ese valor. Se usa en lugar de la media
> porque la media esconde los casos lentos.

## 4. Resultados

### 4.1. API por NodePort, desde el portátil por Tailscale (tarjeta #36)

| Prueba | VUs | Peticiones | Checks | Errores | p95 consulta | p95 listado | p95 subida |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Smoke | 1 | 91 | 100 % | 0 % | ✅ 46 ms | ✅ 49 ms | ✅ 448 ms |
| Rampa | hasta 50 | 13 655 | 100 % | 0 % | ✅ 335 ms | ✅ 337 ms | ❌ 3,98 s |
| Estrés | hasta 150 | 32 200 | 99,99 % | 0,006 % | ❌ 994 ms | ❌ 921 ms | ❌ 4,94 s |

### 4.2. HAProxy, desde el nodo 5 (tarjeta #37)

| Prueba | VUs | Peticiones | Checks | Errores | p95 consulta | p95 listado | p95 subida |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Smoke | 1 | 112 | 100 % | 0 % | ✅ 18 ms | ✅ 20 ms | ✅ 93 ms |
| Rampa | hasta 50 | 23 702 | 100 % | 0 % | ✅ 32 ms | ✅ 37 ms | ✅ 1,46 s |

No se lanzó el escenario de estrés desde el nodo 5 para no saturar el nodo de control y
monitorización (unos 3 GB de RAM compartidos con k3s, Prometheus y Grafana).

### 4.3. Resiliencia: caída de una réplica de la API (tarjeta #38)

Prueba de 5 minutos con 20 VUs contra HAProxy, lanzada desde el nodo 5. Se ejecutó dos veces:
una sin fallos, como referencia, y otra borrando un pod de la API a los 2 minutos con
`kubectl delete pod`.

**Cronología del fallo** (horas UTC, tomadas con `kubectl get pods -w`):

| Hora | Evento |
| :--- | :--- |
| 16:33:29 | Se borra el pod `file-storage-api-6cd889b969-7njzp` (nodo 2). Pasa a `Terminating` |
| 16:33:29 | Kubernetes crea en el mismo segundo el sustituto `file-storage-api-6cd889b969-74zp5` (`Pending` → `ContainerCreating`) |
| 16:33:33 | El pod antiguo termina de apagarse (`Completed`) |
| 16:33:34 | El pod nuevo arranca (`Running`, `0/1`: aún no acepta tráfico) |
| 16:33:41 | El pod nuevo está listo (`1/1 Running`) |

**Tiempo de recuperación: 12 s** desde el borrado hasta volver a tener 3 réplicas listas.

**Comparación entre las dos ejecuciones:**

| Métrica | Sin fallo (referencia) | Con un pod borrado |
| :--- | ---: | ---: |
| Peticiones | 20 477 (68,0/s) | 19 539 (64,8/s) |
| Peticiones fallidas | 0 (0,00 %) | **0 (0,00 %)** |
| Checks correctos | 100 % (20 477 ✓, 0 ✗) | **100 %** (19 539 ✓, 0 ✗) |
| p95 respuesta del servidor (`http_req_waiting`) | 204 ms | 243 ms |
| p95 consulta | — | 28 ms |
| p95 listado | — | 34 ms |
| p95 subida | — | 765 ms |
| Iteraciones interrumpidas | 0 | 0 |

Todos los umbrales se cumplieron en la ejecución con fallo.

## 5. Análisis

### 5.1. ¿La lentitud es de la red o del servidor?

k6 separa el tiempo de cada petición en el **envío** de los datos (`http_req_sending`, depende
de la red del cliente) y la **espera de la respuesta** (`http_req_waiting`, depende del servidor).

- **Rampa desde el portátil (50 VUs):** el servidor respondía rápido (p95 de espera de 441 ms),
  pero el envío de los archivos llegó a tardar hasta 24,75 s. El umbral de subida no se cumple
  por la **conexión doméstica de subida** del equipo generador, no por la API.
- **Desde el nodo 5 (red interna):** la subida tiene un p95 de 765 ms en la prueba de
  resiliencia, muy por debajo de los 3,98 s medidos desde casa. Aunque la carga no es idéntica
  (20 frente a 50 VUs), refuerza la conclusión anterior.
- **Estrés (150 VUs):** aquí el propio servidor se ralentiza (p95 de espera de 1,21 s, con un
  máximo de 30 s). Las consultas y los listados, que apenas envían datos, superan también sus
  umbrales. **Este es el límite del servicio** con la configuración actual.

### 5.2. Estabilidad

Incluso con 150 usuarios concurrentes, solo fallaron **2 de 32 200 peticiones** (un `POST` y un
`DELETE` cortados con `EOF`). El servicio **se vuelve lento, pero no se cae**.

### 5.3. Tolerancia a fallos

Al borrar una de las 3 réplicas de la API en plena carga:

- Kubernetes creó el sustituto **en el mismo segundo** y lo tuvo listo en **12 s**.
- **Ninguna petición falló.** Kubernetes deja de enviar tráfico al pod que se apaga y le da
  unos segundos para terminar las peticiones en curso (apagado ordenado), mientras las otras
  2 réplicas atienden la carga.
- El único efecto fue un ligero aumento de la latencia (p95 de espera de 204 → 243 ms) y un
  ~5 % menos de peticiones por segundo mientras había solo 2 réplicas.
- En Grafana el panel de réplicas se mantuvo en 3: la sustitución fue más rápida que el
  intervalo de recogida de métricas de Prometheus (15–30 s).

## 6. Cuellos de botella detectados

1. **Red del equipo generador de carga.** Desde una conexión doméstica, la subida de archivos
   grandes satura el enlace antes que el servidor.
2. **Capacidad del servidor por encima de ~100–150 usuarios concurrentes.** Los tiempos de
   respuesta del servidor superan los umbrales.
3. **Memoria del equipo generador.** k6 duplica los archivos de prueba en cada VU, lo que
   obligó a excluir el archivo de 10 MB del escenario de estrés.

## 7. Limitaciones

- Las pruebas por NodePort y por HAProxy se lanzaron desde orígenes distintos, por lo que sus
  tiempos **no son directamente comparables**.
- No se ejecutó el estrés contra HAProxy para no saturar el nodo 5.
- Las horas de la prueba de resiliencia están en UTC (reloj del nodo 5).

## 8. Conclusiones

- El servicio funciona de extremo a extremo: subida, consulta, listado, descarga y borrado
  responden correctamente a través de HAProxy y del NodePort.
- Con carga normal (hasta 50 usuarios) cumple los umbrales; la única excepción, la subida
  desde fuera, se debe a la red del cliente.
- Con 150 usuarios el servidor alcanza su límite de latencia, pero mantiene una tasa de error
  prácticamente nula.
- La arquitectura con 3 réplicas es **tolerante a la caída de una réplica**: recuperación en
  12 s y **0 peticiones fallidas**.

## 9. Capturas

<!-- Guardar las capturas en 04-pareja4-observability/docs/capturas/ y enlazarlas así: -->

- Grafana antes de las pruebas: `![Grafana antes](capturas/grafana-antes.png)`
- Grafana durante la rampa: `![Grafana rampa](capturas/grafana-rampa-pico.png)`
- Grafana durante el estrés: `![Grafana estrés](capturas/grafana-estres-pico.png)`
- Prometheus, Target health: `![Targets](capturas/prometheus-targets.png)`
- Resiliencia, terminal de vigilancia: `![Vigilancia](capturas/resiliencia-pods.png)`
- Resiliencia, resumen de k6: `![k6 resiliencia](capturas/resiliencia-k6.png)`
