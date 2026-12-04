// carga.js — Prueba de carga del servicio de almacenamiento de archivos (tarjeta #35)
//
// Uso (desde 04-pareja4-observability/load-tests/, después de ejecutar generar-archivos.sh):
//   k6 run -e BASE_URL=http://<ip-nodo>:30080 -e ESCENARIO=smoke -e DESTINO=nodeport carga.js
// Escenarios: smoke | rampa | estres | resiliencia

import http from 'k6/http';
import { check, sleep } from 'k6';
import { textSummary } from 'https://jslib.k6.io/k6-summary/0.1.0/index.js';

const BASE_URL = __ENV.BASE_URL;
const ESCENARIO = __ENV.ESCENARIO || 'smoke';
// Destino de la prueba (nodeport, haproxy...): solo se usa en el nombre del JSON de resultados.
const DESTINO = __ENV.DESTINO || 'sin-destino';

if (!BASE_URL) {
  throw new Error('Falta la URL de la API: usa -e BASE_URL=http://<ip>:<puerto>');
}

const ESCENARIOS = {
  smoke: { executor: 'constant-vus', vus: 1, duration: '30s' },
  rampa: {
    executor: 'ramping-vus',
    startVUs: 0,
    stages: [
      { duration: '1m', target: 10 },
      { duration: '2m', target: 30 },
      { duration: '2m', target: 50 },
      { duration: '1m', target: 0 },
    ],
  },
  estres: {
    executor: 'ramping-vus',
    startVUs: 0,
    stages: [
      { duration: '1m', target: 50 },
      { duration: '2m', target: 100 },
      { duration: '2m', target: 150 },
      { duration: '1m', target: 0 },
    ],
  },
  resiliencia: { executor: 'constant-vus', vus: 20, duration: '5m' },
};

if (!ESCENARIOS[ESCENARIO]) {
  throw new Error(`Escenario desconocido "${ESCENARIO}". Usa: ${Object.keys(ESCENARIOS).join(', ')}`);
}

export const options = {
  scenarios: { [ESCENARIO]: ESCENARIOS[ESCENARIO] },
  thresholds: {
    http_req_failed: ['rate<0.01'],                          // errores < 1 %
    checks: ['rate>0.99'],                                   // checks > 99 %
    'http_req_duration{endpoint:consulta}': ['p(95)<500'],   // GET /files/{id}
    'http_req_duration{endpoint:listado}': ['p(95)<800'],    // GET /files?limit=10
    'http_req_duration{endpoint:subida}': ['p(95)<3000'],    // POST /files
  },
};

// Archivos de prueba: se leen al arrancar. 'b' = modo binario.
//
// k6 carga estos archivos en la memoria de CADA usuario virtual (VU). Con el de 10 MB serían
// unos 11 MB por VU: en "estres" (150 VUs) eso son ~1,7 GB de RAM solo en archivos, demasiado
// para el portátil de 8 GB que lanza las pruebas. Por eso en "estres" no se abre 10mb.bin
// y su 5 % pasa al archivo de 1 MB (queda 70 % de 1 KB y 30 % de 1 MB).
const SIN_10MB = ESCENARIO === 'estres';

const ARCHIVOS = {
  '1kb': open('./data/1kb.bin', 'b'),
  '1mb': open('./data/1mb.bin', 'b'),
};
if (!SIN_10MB) {
  ARCHIVOS['10mb'] = open('./data/10mb.bin', 'b');
}

// Normal: 70 % de 1 KB, 25 % de 1 MB y 5 % de 10 MB.
// Estrés: 70 % de 1 KB y 30 % de 1 MB.
function elegirArchivo() {
  const r = Math.random();
  if (r < 0.70) return '1kb';
  if (SIN_10MB || r < 0.95) return '1mb';
  return '10mb';
}

export default function () {
  const tamano = elegirArchivo();
  const nombre = `k6-${ESCENARIO}-vu${__VU}-it${__ITER}-${tamano}.bin`;

  // 1. Subida
  const subida = http.post(
    `${BASE_URL}/files`,
    { file: http.file(ARCHIVOS[tamano], nombre, 'application/octet-stream') },
    { tags: { endpoint: 'subida', name: 'POST /files', tamano: tamano } },
  );
  const subidaOk = check(subida, { 'POST /files -> 201': (r) => r.status === 201 });
  if (!subidaOk) {
    sleep(1);
    return; // sin id no se pueden hacer los demás pasos
  }
  const id = subida.json('id');

  // 2. Consulta de metadatos
  const consulta = http.get(`${BASE_URL}/files/${id}`, {
    tags: { endpoint: 'consulta', name: 'GET /files/{id}' },
  });
  check(consulta, { 'GET /files/{id} -> 200': (r) => r.status === 200 });

  // 3. Listado
  const listado = http.get(`${BASE_URL}/files?limit=10`, {
    tags: { endpoint: 'listado', name: 'GET /files?limit=10' },
  });
  check(listado, { 'GET /files?limit=10 -> 200': (r) => r.status === 200 });

  // 4. Descarga, solo el 25 % de las veces
  if (Math.random() < 0.25) {
    const descarga = http.get(`${BASE_URL}/files/${id}/download`, {
      tags: { endpoint: 'descarga', name: 'GET /files/{id}/download' },
      responseType: 'none', // no guarda el contenido en memoria
    });
    check(descarga, { 'GET /files/{id}/download -> 200': (r) => r.status === 200 });
  }

  // 5. Borrado (así la prueba no llena el almacenamiento)
  const borrado = http.del(`${BASE_URL}/files/${id}`, null, {
    tags: { endpoint: 'borrado', name: 'DELETE /files/{id}' },
  });
  check(borrado, { 'DELETE /files/{id} -> 204': (r) => r.status === 204 });

  sleep(1);
}

// Al terminar: resumen en pantalla + JSON en results/<escenario>-<destino>-<fecha>.json
export function handleSummary(data) {
  const fecha = new Date().toISOString().replace(/[:.]/g, '-');
  return {
    stdout: textSummary(data, { indent: ' ', enableColors: true }),
    [`results/${ESCENARIO}-${DESTINO}-${fecha}.json`]: JSON.stringify(data, null, 2),
  };
}
