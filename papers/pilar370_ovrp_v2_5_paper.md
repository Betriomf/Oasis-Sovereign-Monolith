# Separating Structural Grammar Constraints from Sampling Temperature in Sub-2B Local Language Models: A Pre-Registered, Bitcoin-Timestamped Ablation Study (OVRP v2.1)

**Author:** Mariano Panzano Caballé (Oasis Sovereign Node, Barcelona)  
**Date:** December 14, 2026  
**Code & Artifacts:** [GitHub: Betriomf/Oasis-Sovereign-Monolith](https://github.com/Betriomf/Oasis-Sovereign-Monolith)  
**Open-Source Tooling:** `ovrp-audit v0.2.1` & `oasis-golden-pace v0.1.1` (PyPI)  
**Zenodo Archives:** Base Study [`10.5281/zenodo.25070889`](https://doi.org/10.5281/zenodo.25070889) | Pilar 370 Supplement [`10.5281/zenodo.25185651`](https://doi.org/10.5281/zenodo.25185651)

---

## Abstract

Small Language Models (SLMs, $\le 1.5\text{B}$ parameters) deployed on consumer edge hardware (8 GB RAM) frequently fail when emitting structured JSON payloads due to conversational preambles or Markdown code-fence wrapping. Using the Open Verification Reproducibility Protocol (**OVRP v2.1**), we pre-registered, Bitcoin-timestamped via OpenTimestamps (`.ots`), and executed a complete $2 \times 2$ factorial ablation ($N = 120$ inference runs across 10 seeds) on `aether:1.5b` contrasting **JSON grammar enforcement** (`format="json"`) against **sub-stochastic sampling temperature** ($T = 0.236 \approx \varphi^{-3}$ vs. $T = 0.70$). Results show that grammar enforcement drives syntactic validity from $0\%$ to $100\%$ (`CONFIRMADO`, error ratio $0.009901$, 95% bootstrap CI $[0.009901, 0.009901]$), whereas temperature reduction alone without grammar constraints yields $0\%$ valid JSON (`REFUTADO`, CI $[1.0, 1.0]$). We further evaluate 6 local Ollama models on a 20-invoice Spanish fiscal extraction benchmark (`base_imponible`, `iva_eur`, `total_eur`) and integrate these findings into a local RAG proxy (`127.0.0.1:11435`) with deterministic regex guardrails (*Shannon-Guard*) and dual arithmetic/ground-truth verification.

---

## 1. Methodology & Cryptographic Falsifiability (OVRP v2.1)

To prevent post-hoc hypothesis adjustment, every experimental arm was governed by three strict invariants prior to execution:
1. **Immutable Pre-Registration:** Hypotheses, error thresholds ($< 0.50$), and minimum delivery gates ($\ge 95.0\%$) were committed to Git (`234e24a`, `3567b13`, `48c2e89`, `d2db343`) before running Ollama inference.
2. **Bitcoin Blockchain Anchoring:** Each pre-registration file was hashed and stamped via OpenTimestamps (`.ots`) across four calendar servers (`a.pool.opentimestamps.org`, `b.pool.opentimestamps.org`, `a.pool.eternitywall.com`, `ots.btc.catallaxy.com`).
3. **Automated Verdict Engine:** Outcomes were evaluated deterministically using `ovrp-audit v0.2.1` with 1,000-resample bootstrap $95\%$ confidence intervals.

---

## 2. Complete $2 \times 2$ Factorial Results on `aether:1.5b`

All trials queried `aether:1.5b` locally (`http://127.0.0.1:11434/api/generate`, `num_predict=40..45`) to emit a strict two-key JSON object (`{"pilar": 370, "estado": "OK"}`).

| Experimental Arm | Control ($T = 0.70$) | Treatment ($T = 0.236$) | Error Ratio | Bootstrap 95% CI | Delivery Gate | OVRP Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Combined (`format="json"` + $T=0.236$ vs. Free $T=0.70$)** | `30/30` invalid | `0/30` invalid | `0.009901` | `[0.009901, 0.009901]` | `100.0%` | **CONFIRMADO** |
| **Grammar Ablation (`format="json"` in both arms)** | `0/30` invalid | `0/30` invalid | `1.000000` | `[1.0, 1.0]` | `100.0%` | **REFUTADO** |
| **Free Output Ablation (no `format="json"` in either arm)** | `30/30` invalid | `30/30` invalid | `1.000000` | `[1.0, 1.0]` | `100.0%` | **REFUTADO** |

### Error Breakdown (Free Output Mode)
In both $T = 0.70$ and $T = 0.236$ without grammar constraints, $100\%$ of failures (`30/30` per arm) fell into `json_invalido` (wrapping valid keys inside Markdown fences), with `0` timeouts (`sin_respuesta`) and `0` semantic key-value mismatches (`json_valido_datos_incorrectos`).

---

## 3. Applied Benchmark: 6-Model Spanish Invoice Extraction (`FACTURAS_ES_6MODELS_OVRP_V2_1`)

Applying `format="json"` and $T = 0.236$, we evaluated 6 local models across 20 synthetic Spanish invoices (`FAC-2026-001` to `FAC-2026-020`) containing 21%, 10%, and 4% VAT rates, European comma decimals, and distractor reference numbers (`vault/facturas_es_20_detalle.json`).

| Rank | Local Model | Exact Invoices (3/3 fields) | Accuracy | Base Err | VAT Err | Total Err | Mean Latency |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | `oasis-crm:1.5b` | `20/20` | **100.0%** | 0 | 0 | 0 | 3525.9 ms |
| 2 | `aether:1.5b` | `19/20` | **95.0%** | 1 | 1 | 1 | 3341.1 ms |
| 3 | `oasis-sovereign:1.5b` | `19/20` | **95.0%** | 0 | 1 | 1 | 3703.2 ms |
| 4 | `aether:fast` | `17/20` | **85.0%** | 0 | 3 | 3 | 4241.1 ms |
| 5 | `oasis-flash:0.5b` | `16/20` | **80.0%** | 0 | 4 | 2 | 4444.0 ms |
| 6 | `Qwen2.5-0.5B-Instruct-V-CORE-L1` | `0/20` | **0.0%** | 20 | 10 | 20 | 2639.3 ms |

### Disjoint 10-Block Statistical Audit & Dual Verification Gate
When partitioning the 20 invoices into **10 disjoint blocks of 2 invoices** comparing `oasis-crm:1.5b` against `oasis-flash:0.5b`, the 4 errors of the `0.5B` baseline clustered inside 3 blocks while the remaining 7 blocks tied at `0` errors (`ratio = 1.0`). Consequently, `ovrp-audit` yields `REFUTADO` for uniform block-level error reduction below `0.50` (bootstrap 95% CI `[0.313726, 0.901961]`, delivery gate `100.0%`). In production UIs, extracted values are audited across two independent checks:
1. **Internal Consistency (`Cuadra`):** $|\text{Base} + \text{IVA} - \text{Total}| \le 0.01\text{ EUR}$.
2. **Source Fidelity (`Coincide con la factura`):** Exact match of all three extracted numbers against the source invoice values.

---


### Stress-Test Boundary: Multi-Line Invoices with Discounts & IRPF Withholding (`FACTURAS_ES_COMPLEJAS_IRPF_OVRP_V2_1`)
To establish the upper capacity boundary of sub-2B models in zero-shot mode, we pre-registered and executed a harder 20-invoice corpus combining two line items, percentage discounts, and IRPF withholding (`7%`/`15%`, `vault/facturas_complejas_irpf_detalle.json`). Both `oasis-crm:1.5b` and `oasis-flash:0.5b` scored **0/20** exact 4-field matches (`NO CONCLUYENTE`, error ratio `1.0`, 95% bootstrap CI `[1.0, 1.0]`), showing that intermediate line subtotals and subtractive IRPF withholdings exceed zero-shot `1.5B` attention routing without deterministic line-item pre-parsing or few-shot scaffolding.


#### Resolution via Deterministic Line Pre-Parsing + 1-Shot Scaffolding (`FACTURAS_ES_IRPF_FEWSHOT_PREPARSE_OVRP_V2_1`)
Re-evaluating the same 20 multi-line IRPF invoices across 10 disjoint blocks (`oasis-crm:1.5b`, `format="json"`, $T=0.236$, `num_thread=4`, `repeat_penalty=1.1`, `vault/facturas_irpf_ablation_detalle.json`):

| Extraction Strategy | Exact 4-Field Match | Fiscal Balance (`Base+VAT-IRPF=Total`) | Mean Latency |
| :--- | :---: | :---: | :---: |
| Zero-Shot (full multi-line text) | `0/20` (0.0%) | — | — |
| 1-Shot Prompting (full multi-line text) | `17/20` (85.0%) | `17/20` | `4388.5 ms` |
| **Deterministic Pre-Parse + 1-Shot** | **`20/20` (100.0%)** | **`20/20`** | **`3470.5 ms`** |

Under OVRP v2.1, combining deterministic pre-parsing with 1-shot prompting achieves **`CONFIRMADO`** across all 10 disjoint blocks (95% bootstrap CI `[0.009901, 0.009901]`).

## 4. Edge RAG Proxy & Deterministic Guardrails

To operationalize these findings across all local models on 8 GB hardware, we deployed a zero-dependency local HTTP proxy (`scripts/oasis_sovereign_proxy.py`, port `11435`):
1. **Shannon-Guard Pre-Filter:** Regex inspection blocks path traversal (`../`, `/etc/`, `.ssh`) and prompt-injection patterns in $< 0.05\text{ ms}$ with HTTP `403` before reaching the SLM, preventing synthetic credential hallucination.
2. **Lexical Knowledge Index (`vault/oasis_knowledge_index.json`):** Serves 434 verified experimental chunks and scraped GitHub documentation (~236 KB on disk) without vector-database RAM overhead.

---

## 5. Reproducibility & Citation

* **Zenodo Supplement (Pilar 370 & Ablations):** `https://doi.org/10.5281/zenodo.25185651`
* **Zenodo Master Record (OVRP v2.1 & Golden Pacing):** `https://doi.org/10.5281/zenodo.25070889`
* **PyPI Packages:** `pip install ovrp-audit==0.2.1 oasis-golden-pace==0.1.1`
