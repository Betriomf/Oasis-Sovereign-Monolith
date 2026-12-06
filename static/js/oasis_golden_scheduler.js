/**
 * Oasis Golden-Ratio Low-Discrepancy Scheduler (Ruta B - Engineering Module)
 * Dual-Licensed: GNU AGPL-3.0 (code) / CC BY-SA 4.0 (docs). Commercial rights retained by Mariano Panzano Caballé.
 * Uso real en navegador: pacing determinista de reintentos HTTP/Fetch y reparto de colas sin estado compartido.
 */
(function (global) {
  "use strict";

  // Fracción áurea conjugada φ⁻¹ = (√5 - 1) / 2 en precisión IEEE-754
  const PHI_INV = 0.6180339887498948;

  class OasisGoldenScheduler {
    constructor(options = {}) {
      this.baseWindowMs = options.baseWindowMs || 120;
      this.maxWindowMs = options.maxWindowMs || 4000;
      this.nodeSeed = options.nodeSeed || (Date.now() & 0xffff);
      this.attemptCounter = 0;
    }

    /**
     * Calcula el retardo determinista O(1) para el intento k sin PRNG ni tablas.
     * Escala la ventana adaptativamente con el nivel de congestión observado.
     */
    nextDelayMs(attempt, congestionFactor = 1.0) {
      this.attemptCounter += 1;
      const k = (attempt || this.attemptCounter) + this.nodeSeed;
      const phase = (k * PHI_INV) % 1.0;
      const adaptiveWindow = Math.min(
        this.maxWindowMs,
        this.baseWindowMs * Math.max(1.0, congestionFactor) * Math.pow(1.6180339887, Math.min(attempt, 6))
      );
      return Number((phase * adaptiveWindow).toFixed(3));
    }

    /**
     * Wrapper real sobre fetch() con reintentos gobernados por secuencia áurea φ⁻¹.
     */
    async fetchWithGoldenBackoff(url, fetchOpts = {}, maxRetries = 3) {
      let lastErr = null;
      for (let attempt = 0; attempt <= maxRetries; attempt++) {
        try {
          const res = await fetch(url, fetchOpts);
          if (res.ok || (res.status < 500 && res.status !== 429)) {
            return res;
          }
          lastErr = new Error(`HTTP ${res.status}`);
        } catch (err) {
          lastErr = err;
        }
        if (attempt < maxRetries) {
          const waitMs = this.nextDelayMs(attempt + 1, 1.0 + attempt * 0.5);
          await new Promise((r) => setTimeout(r, waitMs));
        }
      }
      throw lastErr;
    }

    /**
     * Auto-diagnóstico rápido en el navegador (mide discrepancia y coste real en JS).
     */
    runBrowserDiagnostic(nSamples = 1024, nBuckets = 32) {
      const t0 = performance.now();
      const buckets = new Array(nBuckets).fill(0);
      for (let k = 1; k <= nSamples; k++) {
        const phase = (k * PHI_INV) % 1.0;
        const idx = Math.floor(phase * nBuckets) % nBuckets;
        buckets[idx]++;
      }
      const elapsedMs = performance.now() - t0;
      const ideal = nSamples / nBuckets;
      const maxImbalance = Math.max(...buckets.map((c) => Math.abs(c - ideal)));
      return {
        samples: nSamples,
        buckets: nBuckets,
        maxImbalance,
        jsCpuTotalMs: Number(elapsedMs.toFixed(4)),
        nsPerOp: Number(((elapsedMs * 1e6) / nSamples).toFixed(1)),
      };
    }
  }

  global.OasisGoldenScheduler = OasisGoldenScheduler;
})(window);

// Auto-diagnóstico rápido disponible en consola y terminal web via window.runOasisPhiBench()
window.runOasisPhiBench = function () {
  const sched = new window.OasisGoldenScheduler({ baseWindowMs: 120, maxWindowMs: 4000 });
  const diag = sched.runBrowserDiagnostic(2048, 32);
  console.table([diag]);
  return diag;
};

// Auto-diagnóstico rápido disponible en consola y terminal web via window.runOasisPhiBench()
window.runOasisPhiBench = function () {
  const sched = new window.OasisGoldenScheduler({ baseWindowMs: 120, maxWindowMs: 4000 });
  const diag = sched.runBrowserDiagnostic(2048, 32);
  console.table([diag]);
  return diag;
};
