// =====================================================================
// limpiar-usl.js — Borra los archivos de prueba del estudio USL
// (los que se llaman "usl-..."). Lo lanza usl.sh tras las escrituras.
// Uso manual (desde load-tests/):
//   k6 run -e BASE_URL=http://192.168.120.160 limpiar-usl.js
// =====================================================================

import http from 'k6/http';

const BASE_URL = __ENV.BASE_URL;
if (!BASE_URL) {
  throw new Error('Falta BASE_URL');
}

export const options = {
  scenarios: {
    limpiar: { executor: 'shared-iterations', vus: 1, iterations: 1, maxDuration: '30m' },
  },
};

export default function () {
  let total = 0;
  for (let vuelta = 0; vuelta < 1000; vuelta++) {
    // Pide hasta 500 archivos cuyo nombre contenga "usl-"
    const r = http.get(`${BASE_URL}/files?name=usl-&limit=500`);
    if (r.status !== 200) {
      console.error(`No se pudo listar los archivos (código ${r.status})`);
      break;
    }
    const items = r.json('items');
    if (!items || items.length === 0) {
      break; // ya no queda ninguno
    }
    // Los borra de 50 en 50 a la vez
    for (let i = 0; i < items.length; i += 50) {
      const lote = items.slice(i, i + 50).map((f) => ['DELETE', `${BASE_URL}/files/${f.id}`]);
      http.batch(lote);
    }
    total += items.length;
  }
  console.log(`Archivos de prueba borrados: ${total}`);
}