import http from 'k6/http';
import { check } from 'k6';
import { Counter, Trend } from 'k6/metrics';

const BASE_URL = __ENV.BASE_URL;
const MODO = __ENV.MODO || 'lectura';
const N = parseInt(__ENV.N || '1', 10);
const DURACION_S = parseInt(__ENV.DURACION || '60', 10);
const REPLICAS = __ENV.REPLICAS || 'x'; 

if (!BASE_URL) {
  throw new Error('Falta BASE_URL. Ejemplo: -e BASE_URL=http://192.168.120.160');
}
if (MODO !== 'lectura' && MODO !== 'escritura') {
  throw new Error('MODO debe ser "lectura" o "escritura"');
}

const CONTENIDO = 'x'.repeat(1024);
const NUM_ARCHIVOS_LECTURA = 20;

const ops = new Counter('ops');
const errores = new Counter('errores');
const latencia = new Trend('latencia_op', true);

export const options = {
  scenarios: {
    usl: {
      executor: 'constant-vus',
      vus: N,
      duration: `${DURACION_S}s`,
      gracefulStop: '5s',
    },
  },
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)'],
  setupTimeout: '60s',
  teardownTimeout: '60s',
};

export function setup() {
  const salud = http.get(`${BASE_URL}/health`);
  if (salud.status !== 200) {
    throw new Error(`La API no responde en ${BASE_URL}/health (código ${salud.status})`);
  }
  const ids = [];
  if (MODO === 'lectura') {
    for (let i = 0; i < NUM_ARCHIVOS_LECTURA; i++) {
      const r = http.post(`${BASE_URL}/files`, {
        file: http.file(CONTENIDO, `usl-lectura-${i}.bin`, 'application/octet-stream'),
      });
      if (r.status !== 201) {
        throw new Error(`No se pudo preparar un archivo de lectura (código ${r.status})`);
      }
      ids.push(r.json('id'));
    }
  }
  return { ids };
}

export default function (datos) {
  let res;
  let ok;
  if (MODO === 'lectura') {
    const id = datos.ids[Math.floor(Math.random() * datos.ids.length)];
    res = http.get(`${BASE_URL}/files/${id}/download`, {
      tags: { name: 'GET /files/{id}/download' },
    });
    ok = check(res, { 'lectura devuelve 200': (r) => r.status === 200 });
  } else {
    res = http.post(
      `${BASE_URL}/files`,
      { file: http.file(CONTENIDO, `usl-escritura-${__VU}-${__ITER}.bin`, 'application/octet-stream') },
      { tags: { name: 'POST /files' } },
    );
    ok = check(res, { 'escritura devuelve 201': (r) => r.status === 201 });
  }
  if (ok) {
    ops.add(1);
    latencia.add(res.timings.duration);
  } else {
    errores.add(1);
  }
}

export function teardown(datos) {
  for (const id of datos.ids) {
    http.del(`${BASE_URL}/files/${id}`);
  }
}

function valor(obj, clave) {
  return obj && obj[clave] !== undefined ? obj[clave] : null;
}

export function handleSummary(data) {
  const m = data.metrics;
  const nOps = m.ops ? m.ops.values.count : 0;
  const nErr = m.errores ? m.errores.values.count : 0;
  const lat = m.latencia_op ? m.latencia_op.values : null;
  const resultado = {
    modo: MODO,
    replicas: REPLICAS,
    n: N,
    duracion_s: DURACION_S,
    ops: nOps,
    errores: nErr,
    x: nOps / DURACION_S,
    lat_p50_ms: valor(lat, 'med'),
    lat_p95_ms: valor(lat, 'p(95)'),
    lat_p99_ms: valor(lat, 'p(99)'),
    fecha: new Date().toISOString(),
  };
  const p95 = resultado.lat_p95_ms === null ? '-' : resultado.lat_p95_ms.toFixed(1);
  const linea = `${MODO} | réplicas=${REPLICAS} | N=${N} | X=${resultado.x.toFixed(1)} ops/s | errores=${nErr} | p95=${p95} ms\n`;
  const nombre = `results/usl/${MODO}-r${REPLICAS}-n${String(N).padStart(3, '0')}.json`;
  return {
    stdout: linea,
    [nombre]: JSON.stringify(resultado, null, 2),
  };
}
