# ovrp-audit — Falsifiable Benchmark & Experiment Auditor (OVRP v2.1)

Evaluates per-seed benchmark measurements against pre-registered thresholds and minimum delivery gates (`> 95%`), producing a three-state verdict (`CONFIRMADO`, `REFUTADO`, or `NO CONCLUYENTE`) with zero external runtime dependencies.

* **Zenodo Study (v2.4.0):** [https://doi.org/10.5281/zenodo.25070889](https://doi.org/10.5281/zenodo.25070889)
* **Usage:** `pip install ovrp-audit` then `ovrp-audit verify results.json`
* **License:** `AGPL-3.0-only` (Author: Mariano Panzano Caballé)
