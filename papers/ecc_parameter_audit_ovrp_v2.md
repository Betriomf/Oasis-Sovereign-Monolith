# Reproducible Baseline for Elliptic Curve Parameter Verification under OVRP v2

**Author:** Mariano Panzano Caballé (`Betriomf` / Oasis Sovereign Monolith)  
**Date:** December 22, 2026  
**Protocol:** OVRP v2 (Pre-registration: `vault/preregistrations/PREREG_ECC_PARAMETER_AUDIT_OVRP_V2_2026_12_22.json` + OpenTimestamps `.ots`)

## Abstract
We present a reproducible verification baseline for elliptic curve domain parameters under the Oasis Verifiable Research Protocol (OVRP v2). Standard production curves (`secp256k1` from SEC 2 v2.0, `NIST P-256` from FIPS 186-4, and `Curve25519` from RFC 7748) are checked using their published official parameters against three SafeCurves-aligned criteria: non-supersingularity ($t \not\equiv 0 \pmod p$), non-anomalous order ($\#E(\mathbb{F}_p) \neq p$), and bounded cofactor with large subgroup ($h \le 8, n \ge 2^{220}$). To ensure the verifier detects failures directly from algebraic definitions rather than hardcoded flags, two synthetic control curves over $\mathbb{F}_{11}$ are evaluated by counting $\#E(\mathbb{F}_p)$ via brute force from their Weierstrass equations: the anomalous curve $y^2 \equiv x^3 + x + 5 \pmod{11}$ ($\#E = 11, t = 1$) and the supersingular curve $y^2 \equiv x^3 + 1 \pmod{11}$ ($\#E = 12, t = 0$).

## 1. Sources & Audit Design
- **Standard Curves (Official Constants):** `secp256k1` (SEC 2 v2.0), `NIST P-256` (FIPS 186-4), and `Curve25519` (RFC 7748). Point counting over 256-bit fields is not re-executed here; the script verifies the official published $(p, n, h)$ constants.
- **Synthetic Controls (Computed from Equation):** Over $\mathbb{F}_{11}$, the script computes $\#E(\mathbb{F}_p)$ by evaluating $y^2 = x^3 + ax + b \pmod{11}$ for all $x \in \mathbb{F}_{11}$ using the Legendre symbol, deriving the Frobenius trace $t = p + 1 - \#E(\mathbb{F}_p)$ dynamically:
  - `Test_Anomalous_F11`: $y^2 \equiv x^3 + x + 5 \pmod{11} \implies \#E = 11, t = 1$ (flagged as anomalous: `#E == p`).
  - `Test_Supersingular_F11`: $y^2 \equiv x^3 + 1 \pmod{11} \implies \#E = 12, t = 0$ (flagged as supersingular: `t % p == 0`).

## 2. Scope & Limitations
This baseline verifies **domain parameters only** and serves as an extensible template for auditing custom curves. Real-world cryptographic security additionally requires constant-time scalar multiplication, proper point validation, safe nonce generation, and resistance to side-channel and fault attacks.

## 3. Reproducibility Package
The Zenodo bundle contains `papers/ecc_parameter_audit_ovrp_v2.md`, `scripts/audit_ecc_params_ovrp.py`, `vault/ecc_audit_verdict.json`, the `.ots`-stamped pre-registration JSON, and `SHA256SUMS.txt`.
