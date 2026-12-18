# Reglas OVRP v2.1 y Resultados Auditados (.ots en Bitcoin)
- **Ablación IRPF (20 facturas multi-línea, 10 bloques disjuntos, `oasis-crm:1.5b`):**
  - Zero-shot: `0/20` (0.0%)
  - 1-shot (texto completo): `17/20` (85.0%, 4388.5 ms)
  - Pre-parseo determinista + 1-shot: `20/20` (100.0%, 3470.5 ms) -> **`CONFIRMADO`** (`IC95 [0.009901, 0.009901]`).
  - Nota: `0.25` es el umbral (`threshold`), no la precisión.
- **Comparativa 6 modelos IRPF (pre-parseo + 1-shot):** `oasis-sovereign:1.5b` (20/20, 3505.0 ms), `aether:1.5b` (20/20, 3515.7 ms), `oasis-flash:0.5b` (20/20, 3601.4 ms), `oasis-crm:1.5b` (20/20, 3772.2 ms), `aether:fast` (19/20), `Qwen2.5-0.5B-Instruct-V-CORE-L1` (0/20).
- **Estrés OCR ruidoso con saneador regex:** `oasis-sovereign:1.5b` sube de 12/20 (60%) a 17/20 (85%); `oasis-flash:0.5b` sube de 11/20 (55%) a 18/20 (90%).
