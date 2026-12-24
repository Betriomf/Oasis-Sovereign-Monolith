# Empirical Degeneracy and Lexical Diversity Audit of Local qwen2.5:0.5b Inference Across Temperature and Context Length

**Author:** Mariano Panzano Caballé (Oasis Sovereign Node)
**Date:** December 2026
**License:** CC-BY-4.0
**Related Work:** Paper 5 (DOI: 10.5281/zenodo.25605095, Cross-OS Reproducibility Audit)
**Preregistration (v2):** PREREG_LLM_DEGENERACY_OLLAMA_V2_120GEN_2026_12_24.json
**prereg_sha256 (v2):** 67d98c8695c8f9ba27c445881166e1fcd0ac07408cc6369ad00446bc03132387
**Validator Package:** frontier-audit v0.3.0 (claim_direction: "bound_holds")

---

## Abstract

We conducted a two-phase empirical audit of repetition degeneracy and lexical diversity in a compact local language model (qwen2.5:0.5b, Q4_K_M quantization via Ollama llama-server on Darwin_x86_64, Intel Core i5-8210Y CPU). In Phase 1 (v2 temperature sweep), we executed a preregistered grid of 120 generations (3 prompts x 10 seeds x 4 temperatures {0.0, 0.2, 0.5, 0.8}, num_predict=160) against a preregistered 4-gram repetition bound (repetition_rate_4gram <= 0.15). All four temperature cells returned CONFIRMADO (0.0028 to 0.0181, mean type-token ratio ttr between 0.6608 and 0.6927), while the forced-loop negative control returned REFUTADO (0.9481). In Phase 2 (v4 long-context stress test), we evaluated 40 generations (4 repeated-context lengths from ~117 to ~1,629 input words x 10 seeds, temp=0.2, num_ctx=4096). Across all tested context lengths, 4-gram repetition remained 0.0000 (CI95 = [0.0000, 0.0000]), while lexical diversity (ttr) remained high (0.8838 to 0.9380), showing only a modest drop at the longest context. These findings establish a healthy operational baseline for short-to-medium local agent/NPC inference with qwen2.5:0.5b, while noting that non-monotonic temperature variation between 0.2, 0.5, and 0.8 falls within overlapping 95% confidence intervals and would require a larger paired contrast to separate signal from sampling noise.

---

## 1. Phase 1: Preregistered Temperature Sweep (v2, 120 Generations)

- **Model & runtime:** qwen2.5:0.5b (Q4_K_M, ~373.71 MiB), Ollama HTTP API (/api/generate), num_predict=160, n_ctx=4096.
- **Design:** 3 distinct analytical prompts x 10 independent seeds (1..10) x 4 temperatures (0.0, 0.2, 0.5, 0.8) = 120 experimental generations + 1 synthetic negative control.
- **Metrics:** Primary: repetition_rate_4gram = 1 - (unique_4grams / total_4grams). Secondary: ttr_lexical_diversity = unique_words / total_words.
- **Validator output:** OK: 5 valid cells | 0 transitions/pending zones

| Cell ID | Temp | n | Mean rep_4gram | 95% CI (rep_4gram) | Mean ttr | Verdict (<= 0.15) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| llm_v2_temp_0p0 | 0.0 | 30 | 0.002783 | [0.000000, 0.005867] | 0.6927 | CONFIRMADO |
| llm_v2_temp_0p2 | 0.2 | 30 | 0.017286 | [0.003134, 0.031438] | 0.6661 | CONFIRMADO |
| llm_v2_temp_0p5 | 0.5 | 30 | 0.018079 | [0.004150, 0.032009] | 0.6608 | CONFIRMADO |
| llm_v2_temp_0p8 | 0.8 | 30 | 0.007578 | [0.000189, 0.014967] | 0.6897 | CONFIRMADO |
| llm_v2_negative_control_loop | 0.0 | 1 | 0.948052 | [0.948052, 0.948052] | N/A | REFUTADO |

**Statistical note:** Although mean repetition rises at temp=0.2 (1.73%) and temp=0.5 (1.81%) before falling at temp=0.8 (0.76%), the 95% confidence intervals overlap substantially ([0.31%, 3.14%], [0.42%, 3.20%], and [0.02%, 1.50%]). This dataset does not establish a statistically significant non-monotonic peak at medium temperature; a dedicated paired contrast (temp=0.5 vs temp=0.8) is reserved for follow-up (run_llm_degeneracy_v3_bump_check.py).

---

## 2. Phase 2: Long-Context Stress Test (v4, 40 Generations)

- **Design:** Repeated structured-state context block (ctx_repeats in {4, 12, 28, 60}, ~117 to ~1,629 words) followed by a concise summarization instruction, evaluated across 10 seeds (1..10) at temp=0.2, num_predict=160, num_ctx=4096.

| ctx_repeats | Approx. Words | n | Mean rep_4gram | 95% CI (rep_4gram) | Mean ttr |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 4 | 117 | 10 | 0.0000 | [0.0000, 0.0000] | 0.9267 |
| 12 | 333 | 10 | 0.0000 | [0.0000, 0.0000] | 0.9198 |
| 28 | 765 | 10 | 0.0000 | [0.0000, 0.0000] | 0.9380 |
| 60 | 1629 | 10 | 0.0000 | [0.0000, 0.0000] | 0.8838 |

**Interpretation:** Under this summarization task and up to ~1,629 input words (~2,020 prompt tokens), qwen2.5:0.5b exhibited zero measured 4-gram repetition loops across all 40 generations. The slight decrease in ttr at ctx_rep=60 (0.8838 vs 0.9198-0.9380 at shorter contexts) suggests a mild narrowing of vocabulary under longer repetitive input, without crossing into degenerative looping.

---

## 3. Limitations

1. **Single model and quantization:** Results apply to qwen2.5:0.5b (Q4_K_M) on CPU (Darwin_x86_64). Larger models, other quantizations, or GPU backends may behave differently.
2. **Task structure:** Phase 2 used a synthetic repeated-state block and a summarization prompt. Open-ended multi-turn dialogue or creative continuation tasks may trigger repetition at lower context lengths.
3. **Output length:** Generations were capped at num_predict=160 tokens; longer completions can exhibit higher late-sequence repetition.

---

## 4. Reproducible Artifacts & SHA-256 Checksums

- vault/preregistrations/PREREG_LLM_DEGENERACY_OLLAMA_V2_120GEN_2026_12_24.json
  SHA-256: 67d98c8695c8f9ba27c445881166e1fcd0ac07408cc6369ad00446bc03132387
- scripts/run_llm_degeneracy_v2_120gen.py
  SHA-256: a569091302fa5fffcabfe94986318256d0d78b7fb684ab0ef3f42f1d0fc67be1
- vault/frontier/llm_degeneracy_v2_120gen_raw.json
  SHA-256: dd8041ff8713e29be88159a67b127cd5717cd3fae96b2cc7739292b076d832e8
- vault/frontier/llm_degeneracy_v2_120gen_registry.jsonl
  SHA-256: a1edc84a880ce8e0585e41473ddbbc31a559e39d99547e087b5610c66f5102a4
- scripts/run_llm_degeneracy_v4_longctx.py
- vault/frontier/llm_degeneracy_v4_longctx_summary.json

**Declaration of AI assistance:** drafted and executed with AI assistance (Gemini); all metrics and validator checks are deterministic and independently reproducible from the archived JSON/JSONL artifacts.
