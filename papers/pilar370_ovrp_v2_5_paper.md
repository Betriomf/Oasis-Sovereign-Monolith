# Separating Structural Grammar Constraints from Sampling Temperature in Sub-2B Local Language Models: A Pre-Registered, Bitcoin-Timestamped Ablation Study (OVRP v2.1)

**Author:** Mariano Panzano Caballé (Oasis Sovereign Node, Barcelona)  
**Date:** December 14, 2026  
**Code & Artifacts:** [GitHub: Betriomf/Oasis-Sovereign-Monolith](https://github.com/Betriomf/Oasis-Sovereign-Monolith)  
**Open-Source Tooling:** `ovrp-audit v0.2.1` & `oasis-golden-pace v0.1.1` (PyPI)  
**Zenodo Archives:** Base Study [`10.5281/zenodo.25070889`](https://doi.org/10.5281/zenodo.25070889) | Pilar 370 Supplement [`10.5281/zenodo.25185651`](https://doi.org/10.5281/zenodo.25185651)

---

## Abstract

Small Language Models (SLMs, $\le 1.5\text{B}$ parameters) deployed on consumer edge hardware (8 GB RAM) frequently fail when emitting structured JSON payloads due to conversational preambles or Markdown code-fence wrapping. Using the Open Verification Reproducibility Protocol (**OVRP v2.1**), we pre-registered, Bitcoin-timestamped via OpenTimestamps (`.ots`), and executed a complete $2 \times 2$ factorial ablation ($N = 120$ inference runs across 10 seeds) on `aether:1.5b` contrasting **JSON grammar enforcement** (`format="json"`) against **sub-stochastic sampling temperature** ($T = 0.236 \approx \varphi^{-3}$ vs. $T = 0.70$). Results show that grammar enforcement drives syntactic validity from $0\%$ to $100\%$ (`CONFIRMADO`, error ratio $0.009901$, 95% bootstrap CI $[0.009901, 0.009901]$), whereas temperature reduction alone without grammar constraints yields $0\%$ valid JSON (`REFUTADO`, CI $[1.0, 1.0]$). We integrate these findings into a lightweight local proxy (`127.0.0.1:11435`) combining deterministic regex defense (*Shannon-Guard*), 432-chunk local RAG retrieval, and post-generation schema verification.

---

## 1. Methodology & Cryptographic Falsifiability (OVRP v2.1)

To prevent post-hoc hypothesis adjustment, every experimental arm was governed by three strict invariants prior to execution:
1. **Immutable Pre-Registration:** Hypotheses, error thresholds ($< 0.50$), and minimum delivery gates ($\ge 95.0\%$) were committed to Git (`234e24a`, `3567b13`, `48c2e89`) before running Ollama inference.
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

## 3. Applied Edge Architecture: Multi-Model RAG Proxy & Deterministic Guardrails

Building on the empirical separation between syntax enforcement and semantic grounding, we deployed a zero-dependency local HTTP proxy (`scripts/oasis_sovereign_proxy.py`, port `11435`) serving all local Ollama models (`aether:1.5b`, `oasis-sovereign:1.5b`, `aether:fast`, `Qwen2.5-0.5B`, `oasis-crm:1.5b`, `oasis-flash:0.5b`):

1. **Pre-Inference Deterministic Guard (*Shannon-Guard*):** Regex inspection blocks path traversal (`../`, `/etc/`, `.ssh`) and prompt-injection patterns in $< 0.05\text{ ms}$ with HTTP `403` before reaching the SLM, eliminating synthetic credential hallucination observed during red-team probes.
2. **Low-RAM Lexical Index (`vault/oasis_knowledge_index.json`):** Indexes 432 verified experimental chunks and repository READMEs (234 KB on disk), injecting top-3 citations into the context window with zero vector-database RAM overhead.
3. **Post-Inference Numeric Verification (`scripts/nota_a_ficha.py`):** Cross-checks extracted JSON fields against regex-parsed numbers from raw field notes before appending rows to CSV, rejecting incomplete extractions (`None`) deterministically.

---

## 4. Reproducibility & Citation

* **Zenodo Supplement (Pilar 370 & Ablations):** `https://doi.org/10.5281/zenodo.25185651`
* **Zenodo Master Record (OVRP v2.1 & Golden Pacing):** `https://doi.org/10.5281/zenodo.25070889`
* **PyPI Packages:** `pip install ovrp-audit==0.2.1 oasis-golden-pace==0.1.1`
