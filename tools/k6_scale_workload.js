import http from 'k6/http';
import { sleep } from 'k6';

const PHI_INV = (Math.sqrt(5) - 1) / 2;
const MODE = __ENV.MODE || 'phi_inv';
const SEED = parseInt(__ENV.SEED || '13001', 10);
const VUS = parseInt(__ENV.VUS || '12', 10);
const WINDOW_S = parseFloat(__ENV.WINDOW_S || '0.090');
const TARGET_URL = __ENV.TARGET_URL || 'http://127.0.0.1:8080/work';

export const options = {
  scenarios: {
    burst: {
      executor: 'per-vu-iterations',
      vus: VUS,
      iterations: 1,
      maxDuration: '30s',
    },
  },
  thresholds: {},
};

function pseudoRand(s) {
  let x = (s ^ 0x9e3779b9) >>> 0;
  x ^= x << 13;
  x ^= x >>> 17;
  x ^= x << 5;
  return (x >>> 0) / 4294967296.0;
}

export default function () {
  const vuId = __VU;
  const r0 = pseudoRand(SEED * 1009 + vuId);

  // 1. Despacho inicial por cliente (phi^-1 Weyl vs AWS Decorrelated Jitter)
  let initialDelay = 0.0;
  if (MODE === 'phi_inv') {
    const phase = ((vuId * PHI_INV) + (r0 * 0.01)) % 1.0;
    initialDelay = phase * WINDOW_S;
  } else {
    initialDelay = r0 * WINDOW_S;
  }
  sleep(initialDelay);

  // 2. Bucle de petición + backoff real en cada cliente ante HTTP 429
  let backoff = 0.006;
  for (let attempt = 0; attempt < 5; attempt++) {
    const res = http.get(TARGET_URL, { timeout: '5s' });
    if (res.status === 200) {
      return;
    }
    if (res.status === 429) {
      const rTry = pseudoRand(SEED * 7919 + vuId * 31 + attempt);
      if (MODE === 'phi_inv') {
        const phiStep = (((vuId + attempt + 1) * PHI_INV) % 1.0);
        sleep(0.004 + phiStep * (0.016 * (attempt + 1)));
      } else {
        backoff = Math.min(0.120, 0.004 + rTry * (backoff * 3.0));
        sleep(backoff);
      }
    } else {
      break;
    }
  }
}
