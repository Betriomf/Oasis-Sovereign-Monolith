# Bit-Exact Cross-OS Reproducibility Audit on x86_64: `Darwin_x86_64` vs. `Linux_x86_64` Using `frontier-audit` v0.3.0

**Author:** Mariano Panzano Caballé (Oasis Sovereign Node)  
**Date:** December 2026  
**License:** CC-BY-4.0  
**Preregistration:** `PREREG_CROSSPLATFORM_REPRO_V2_2026_12_24.json`  
**`prereg_sha256`:** `25a139109cf17566973317a10c2acf703357e52469f694910d32dcf49793af0c`  
**Validator Package:** `frontier-audit` v0.3.0 (`https://pypi.org/project/frontier-audit/0.3.0/`)  
**CI Verification:** GitHub Actions (`Cross-Platform Reproducibility Probe`, Run #1, commit `1745a22`)

---

## Abstract

We executed a preregistered, prospective (`retrospective: false`) cross-OS reproducibility audit comparing a local Intel macOS host (`Darwin_x86_64`) against a neutral GitHub Actions Ubuntu runner (`Linux_x86_64`). Three deterministic IEEE-754 `float64` probes—`harmonic_sum_stdlib`, `libm_transcendental_chain`, and `ill_conditioned_cancellation`—were serialized using exact hexadecimal IEEE-754 representation (`float.hex()`) and hashed canonically (`canonical_sha256_hex`). All three probes produced non-trivial, bit-exact identical outputs (`diff = 0.000e+00`, `bit_exact = True`) across macOS `libm` and Linux glibc on `x86_64`. Using `frontier-audit` v0.3.0 with `claim_direction: "bound_holds"` and `interval_type: "deterministic"`, all 12 experimental cells (`atol` in `{1e-6, 1e-9, 1e-12, 1e-15}`) returned **`CONFIRMADO`**, while the synthetic negative control (`delta = 1e-4` vs `atol = 1e-9`) returned **`REFUTADO`**, yielding **`OK: 13 valid cells | 0 transitions/pending zones`**.

---

## 1. Results (`Darwin_x86_64` vs. `Linux_x86_64`)

| Probe | IEEE-754 `float.hex()` (both hosts) | `abs_diff` | `bit_exact` | Verdict (`atol` `1e-6` to `1e-15`) |
| :--- | :---: | :---: | :---: | :---: |
| `harmonic_sum_stdlib` | `0x1.9910b7e3c1b59p+3` | `0.000e+00` | `True` | `CONFIRMADO` |
| `ill_conditioned_cancellation` | `0x1.3dfd000000000p+3` | `0.000e+00` | `True` | `CONFIRMADO` |
| `libm_transcendental_chain` | `0x1.22cbab9463280p+16` | `0.000e+00` | `True` | `CONFIRMADO` |
| `negative_control_delta_1e-4` | synthetic perturbation | `1.000e-04` | `N/A` | `REFUTADO` |

- **`canonical_sha256_hex` (`Darwin_x86_64` & `Linux_x86_64`):** `223b5f73be0ef4cb54178a88fe414e556ffbe9baca540582caa3b14d49abb6df`
- **Scope limitation:** Both environments are `x86_64`. Cross-architecture verification (`Darwin_x86_64` vs. `Darwin_arm64`) is deferred to a follow-up snapshot using the same preregistered probe (`crossplatform_probe.py`).
- **Validator output:** `OK: 13 valid cells | 0 transitions/pending zones`

---

## 2. Reproducible Artifacts

- `reproducibility/preregistrations/PREREG_CROSSPLATFORM_REPRO_V2_2026_12_24.json`
- `reproducibility/probes/crossplatform_probe.py`
- `reproducibility/probes/compare_probes.py`
- `reproducibility/results/macos.json`
- `reproducibility/results/ci_ubuntu-latest.json`
- `reproducibility/results/darwin_vs_ubuntu.jsonl`
- `reproducibility/results/darwin_vs_ubuntu_audit.txt`

**Declaration of AI assistance:** drafted and executed with AI assistance (Gemini, ChatGPT, and Instinct); all calculations are deterministic and independently reproducible via `frontier-audit` v0.3.0.
