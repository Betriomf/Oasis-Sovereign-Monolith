# Oasis Sovereign Monolith (`OVRP v2.1` & Local Edge AI Stack)

[![PyPI ovrp-audit](https://img.shields.io/pypi/v/ovrp-audit?label=ovrp-audit)](https://pypi.org/project/ovrp-audit/) [![PyPI oasis-golden-pace](https://img.shields.io/pypi/v/oasis-golden-pace?label=oasis-golden-pace)](https://pypi.org/project/oasis-golden-pace/) [![Zenodo Master DOI](https://img.shields.io/badge/Zenodo-10.5281%2Fzenodo.25070889-blue)](https://doi.org/10.5281/zenodo.25070889) [![Zenodo Pilar 370 DOI](https://img.shields.io/badge/Zenodo-10.5281%2Fzenodo.25185651-blue)](https://doi.org/10.5281/zenodo.25185651)

Sovereign, local-first AI runtime, cryptographic audit framework (**OVRP v2.1**), and low-RAM retrieval proxy designed for consumer edge hardware (8 GB RAM).

## Key Publications & Reproducible Archives
* **Manuscript (Markdown):** [`papers/pilar370_ovrp_v2_5_paper.md`](papers/pilar370_ovrp_v2_5_paper.md) | **LaTeX / arXiv:** [`papers/pilar370_ovrp_v2_5_paper.tex`](papers/pilar370_ovrp_v2_5_paper.tex) | **Bundle:** [`papers/arxiv_pilar370_v2_5.tar.gz`](papers/arxiv_pilar370_v2_5.tar.gz)
* **Zenodo Pilar 370 Supplement:** [`10.5281/zenodo.25185651`](https://doi.org/10.5281/zenodo.25185651)
* **Zenodo Master Record:** [`10.5281/zenodo.25070889`](https://doi.org/10.5281/zenodo.25070889)
* **Hugging Face Space:** [oasis-sovereign-terminal](https://huggingface.co/spaces/Betriomf/oasis-sovereign-terminal)

## Core Empirical Findings (OVRP v2.1)
1. **Pilar 370 (`aether:1.5b`, N=120):** `format="json"` + `T=0.236` vs. free `T=0.70` -> **CONFIRMADO** (`0.009901`, CI95 `[0.009901, 0.009901]`). Pure temperature ablations with identical grammar modes -> **REFUTADO** (`[1.0, 1.0]`).
2. **Spanish Invoice Extraction (`FACTURAS_ES_6MODELS_OVRP_V2_1`, N=20):** `oasis-crm:1.5b` achieved `20/20` (100.0%, ~3525.9 ms), `aether:1.5b` `19/20` (95.0%), `oasis-sovereign:1.5b` `19/20` (95.0%), `aether:fast` `17/20` (85.0%), `oasis-flash:0.5b` `16/20` (80.0%), `Qwen2.5-0.5B` `0/20` (0.0%). Detail in [`vault/facturas_es_20_detalle.json`](vault/facturas_es_20_detalle.json).

3. **Multi-Line + IRPF Stress-Test Boundary (`FACTURAS_ES_COMPLEJAS_IRPF_OVRP_V2_1`, N=20):** Both `oasis-crm:1.5b` and `oasis-flash:0.5b` scored `0/20` in zero-shot 4-field extraction (`NO CONCLUYENTE`, CI95 `[1.0, 1.0]`), empirically bounding sub-2B zero-shot capacity to single-block 3-field invoices unless paired with deterministic pre-parsing. Detail in [`vault/facturas_complejas_irpf_detalle.json`](vault/facturas_complejas_irpf_detalle.json).

4. **IRPF Deterministic Pre-Parse + 1-Shot Ablation (`FACTURAS_ES_IRPF_FEWSHOT_PREPARSE_OVRP_V2_1`, 10 blocks):** Upgraded `oasis-crm:1.5b` on complex multi-line IRPF invoices from `0/20` (zero-shot) to `17/20` (1-shot, 4388.5 ms) and **`20/20` (pre-parse + 1-shot, 3470.5 ms)** -> **CONFIRMADO** (`[0.009901, 0.009901]`). Detail in [`vault/facturas_irpf_ablation_detalle.json`](vault/facturas_irpf_ablation_detalle.json).

## Quick Start
```zsh
pip install ovrp-audit==0.2.1 oasis-golden-pace==0.1.1
python3 scripts/oasis_sync_all.py
/usr/local/bin/ask "¿Qué modelo ganó el benchmark de facturas en español?"
```
