# Exhaustive Out-of-Sample Audit of the Conductor–Rank Envelope $r \le 0.4338 \ln N$ on 3,064,705 Rational Elliptic Curves ($N < 500{,}000$) under OVRP v2

**Author:** Mariano Panzano Caballé (`Betriomf` / Oasis Sovereign Monolith)  
**Date:** December 22, 2026  
**Protocol:** OVRP v2 (Pre-registration: `vault/preregistrations/PREREG_BSD_LMFDB_EXHAUSTIVE_N_LT_500K_OVRP_V2_2026_12_22.json` + OpenTimestamps `.ots`)  
**Previous Deposit:** `10.5281/zenodo.25505717` (800-curve preliminary audit, reported separately)  
**Data Attribution:** LMFDB Collaboration and John Cremona (`CC BY-SA`)

## Abstract
We execute a pre-registered, exhaustive audit of the empirical upper envelope $r \le c_{\max} \ln N$ ($c_{\max} = 0.4338069031$) across the complete LMFDB census of rational elliptic curve curves with conductor $N < 500{,}000$ ($3{,}064{,}705$ curve rows spanning $2{,}164{,}260$ distinct isogeny classes; compressed archive SHA-256: `66d1ad2be952367c93ceffa1cba86842dd5a0712298be065c6f37891c23c84a5`). The pre-registration `.ots` timestamp (`11:07:18`) precedes the audit execution (`11:08:07`). The envelope holds with **0 violations out of 3,064,705 curve rows spanning 2,164,260 distinct isogeny classes (`CONFIRMADO`)**. We present this strictly as an exhaustive empirical observation for $N < 500{,}000$—not as a proof of BSD or a universal asymptotic theorem—and document the exact stratification of $\kappa_{\max} = \max(r/\ln N)$ by complex multiplication (CM), root number $w(E)$, and Mordell–Weil torsion subgroup.

## 1. Census Composition & Rank Distribution ($N < 500{,}000$)
- **Total curve rows:** `3,064,705` spanning `2,164,260` distinct isogeny classes (complete LMFDB census)
- **Rank 0:** `1,170,876`
- **Rank 1:** `1,535,669`
- **Rank 2:** `348,672`
- **Rank 3:** `9,487`
- **Rank 4:** `1` (the sole rank-4 class in the complete $N < 500{,}000$ region)

## 2. Official OVRP v2 Audit Results (`vault/lmfdb_bsd_audit_verdict.json`)
- **Pre-registered constant:** $c_{\max} = 0.4338069031$
- **Uncompressed CSV SHA-256 (prefix):** `a78a2c99c9f55f66...`
- **Verdict:** **`CONFIRMADO`** (**`0 / 3,064,705` violations**)
- **Max $\kappa = r/\ln N$ by CM:** `non-CM: 0.3516` | `CM: 0.2373`
- **Max $\kappa = r/\ln N$ by root number $w(E)$:** `+1: 0.3354` | `-1: 0.3516`
- **Max $\kappa = r/\ln N$ by torsion subgroup (top 10):**
  `[]`: `0.3516`, `[2]`: `0.286`, `[3]`: `0.2656`, `[2,2]`: `0.2603`, `[4]`: `0.2603`, `[5]`: `0.2332`, `[6]`: `0.2085`, `[2,4]`: `0.2083`, `[8]`: `0.1607`, `[7]`: `0.1574`

## 3. Overlap Policy & Caveats
The earlier 800-curve deposit (`10.5281/zenodo.25505717`) is kept separate from this exhaustive census analysis. Because LMFDB completeness holds strictly for $N < 500{,}000$, no claim is made regarding the asymptotic behavior for $N \to \infty$, where sub-linear upper bounds of Brumer type ($\ln N / \ln \ln N$) remain the theoretical benchmark.

## 4. Attribution & License
Data derived from the **L-functions and Modular Forms Database (LMFDB)** and the tables of **John Cremona**, shared under **CC BY-SA**.
