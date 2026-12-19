# CHANGELOG — Oasis Sovereign Monolith (Diciembre 2026)

Consolidación de los hitos verificados entre el 1 y el 18 de diciembre de 2026 (rama `main`).

## Segunda quincena (14–18 de diciembre de 2026)

- **Ablación IRPF `20/20 CONFIRMADO` (`e3039e7`):** En `oasis-crm:1.5b` (10 bloques disjuntos, `format="json"`, $T=0.236$, `num_thread=4`, `repeat_penalty=1.1`), el paso de *zero-shot* (`0/20`) a *1-shot* (`17/20`, 4388.5 ms) y **pre-parseo determinista + 1-shot (`20/20`, 3470.5 ms)** obtuvo veredicto OVRP v2.1 **`CONFIRMADO`** (`IC 95 % [0.009901, 0.009901]`).
- **Comparativa de 6 modelos locales en IRPF (`cb2c2fa`):** Con pre-parseo determinista + 1-shot, `oasis-sovereign:1.5b` (3505.0 ms), `aether:1.5b` (3515.7 ms), **`oasis-flash:0.5b` (3601.4 ms)** y `oasis-crm:1.5b` (3772.2 ms) lograron `20/20`; `aether:fast` `19/20`; `Qwen2.5-0.5B-Instruct-V-CORE-L1` `0/20`.
- **Estrés OCR ruidoso (`1b74088`):** El saneador regex `clean_ocr_text()` (erratas `O`/`0`, `l`/`1`, saltos partidos) subió a `oasis-sovereign:1.5b` de `12/20` (60 %) a `17/20` (85 %) y a `oasis-flash:0.5b` de `11/20` (55 %) a `18/20` (90 %).
- **Zenodo v2.5.0 (`10.5281/zenodo.25257186`):** Paquete reproducible `oasis_pilar370_ovrp_v2_5_zenodo.zip` (46 KB, 42 archivos con `SHA256SUMS.txt`), sincronizado en `README.md`, `.tex`, `.md` y Hugging Face Space (`Betriomf/oasis-sovereign-terminal`).
- **26 recibos OpenTimestamps anclados en Bitcoin (`4af42d3`, `9e2a516`):** Ejecución de `ots upgrade` (`Success! Timestamp complete`) e informe en `vault/ots_audit_report.md`.
- **PyPI `ovrp-audit` v0.2.1 y GitHub Actions (`7d91bf4`, `49895a4`):** Intervalos *bootstrap* al 95 %, informes en Markdown y auditoría automática de la ablación IRPF en `.github/workflows/ovrp-audit.yml`.
- **Memoria RAG Nivel 0 y atajo determinista (`f8d4dd4`, `9e2a516`, `43faf68`, `bde338f`):** Indexación prioritaria (`+10`) de `vault/viking_seed/*.md` (`navier_stokes_proof.md`, `oasis_resumen.md`, `ovrp_reglas_y_resultados.md`, 454 fragmentos) y atajo regex `extract_metadata_literal()` en `scripts/oasis_sovereign_proxy.py` para devolver DOI y SHA-256 literales.
- **Modelfiles y manuscrito LaTeX (`e3039e7`, `49895a4`, `b8d2953`):** Reparación de `FROM` en `Modelfile_Aether` (`FROM oasis-sovereign:1.5b`) y actualización de `papers/pilar370_ovrp_v2_5_paper.tex` + `papers/arxiv_pilar370_v2_5.tar.gz`.

## Primera quincena (1–13 de diciembre de 2026 — 112 commits)

1. **Motor de verificación OVRP v2 → v2.5 (`b603ef7`, `d67dc97`):** Endurecimiento de 6 puntos, prueba formal en Lean 4 (`OVRP_Gate_Soundness.lean`) y publicación en PyPI (`ovrp-audit v0.1.0`, AGPL-3.0-only).
2. **Mapa empírico de 18 regímenes en Zenodo v2.4.0 (`241015f`, `aeb942d`, `17e5025`):** Estudio consolidado en `10.5281/zenodo.25070889` y compendium de 31 DOIs (`29aab15`).
3. **Microkernel C99 sub-nanosegundo (`5868e43`, `59cceb3`, `cac4dc6`):** `0.357–0.701 ns/op` (`~1806x` vs Python), puente `liboasis_kernel.dylib` y Zenodo v2.3.0 (`10.5281/zenodo.24974430`).
4. **Paquete `oasis-golden-pace` en PyPI con OIDC (`2009d6c`, `e99c768`, `160dd07`):** Verificador SHA-256, ABI y despliegue automático por Trusted Publishing (v0.1.1).
5. **Batería de estrés en red real, UDP y k6 (`1ef8250`, `220a201`, `7c7826c`, `d1b2590`):** Tormentas UDP macOS, DNS Anycast intercalado, k6 hasta 2.000 VUs y túnel HTTPS inverso (500 VUs).
6. **Trilogía Fisher-Rao y rutas A/B/C (`673ea96`, `4b3f0ba`, `aac2bd9`):** Pruebas en Lean 4, auditorías Pantheon+SH0ES y DOIs `24907380`, `24907381`, `24907997`.
7. **Suavizador cuaterniónico SLERP en $S^3$ (`430d82f`, `eb09bbf`, `3283355`):** `liboasis_quat.dylib` (`12.24 µs/llamada`, `~0.11 %` CPU) y navegador VFS (`2a4840a`).
8. **Papers 55–65 (`1d96bb5` → `f6447dc` + `paper65`):** Publicados en Zenodo y sellados en Bitcoin.
9. **Agente Hermes y Terminal Web v22.6 → v23.0 (`17da9d2`, `0cdaa67`, `b76c267`):** HUD limpio, descubrimiento local en Ollama, manifiesto Mailflare y Pilar 370 ($T=0.236$).
10. **Higiene de seguridad (`bc27404`, `67cc4d3`):** Retirada de datos sensibles fuera del repo público y redacción de IBAN antes de Zenodo v2.3.0.
