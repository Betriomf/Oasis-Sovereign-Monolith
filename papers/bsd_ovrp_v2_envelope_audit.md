# Falsification of a Linear Conductor–Rank Heuristic and Empirical Envelope Audit for Record Elliptic Curves under OVRP v2

**Author:** Mariano Panzano Caballé (`Betriomf` / Oasis Sovereign Monolith)  
**Date:** December 21, 2026  
**Protocol:** OVRP v2 (pre-registration: `vault/preregistrations/PREREG_BSD_OPENAI_OVRP_V2_2026_12_21.json` + OpenTimestamps `.ots`)

## Abstract
We apply the falsifiable Oasis Verifiable Research Protocol (OVRP v2) to an earlier heuristic linking the algebraic rank $r$ and conductor $N$ of rational elliptic curves $E/\mathbb{Q}$. We formally **accept the `REFUTADO` verdict** on the linear equality $r \approx 0.809 \log_{10}(N)$ (only **4/11** curves within $\pm 0.5$, diverging for both high-rank curves $r \ge 5$ and large-conductor control curves of rank $0$ and $1$). By contrast, the rescaled upper envelope $r \le c_{\max} \ln N$ with $c_{\max} = 2.3/(\ln 10)^2 \approx 0.434$ holds for **11/11** curves in this preliminary sample. Crucially, we restrict the claim strictly to **maximum observed rank per conductor size** (record curves) and show how the decreasing ratio $\kappa(N) = r / \ln N$ (from `0.352` at `5077.a1` down to `0.268` at $N=5{,}187{,}563{,}742$) motivates testing sub-linear Brumer-type scaling $\ln N / \ln \ln N$ against larger LMFDB samples segmented by Galois/group-theoretic families (torsion, CM, quadratic twists).

## 1. Boundary with Recent Literature (`arXiv:2612.02859v1`)
Recent work on Hasse principles for K3 and Kummer surfaces (`arXiv:2612.02859v1`, `survol15.tex`) builds on October 2026 proofs posted by OpenAI establishing BSD and finiteness of $\Sha(E/\mathbb{Q})$ for elliptic curves over $\mathbb{Q}$ with $p^\infty$-Selmer corank at most $1$. That regime covers $r \in \{0, 1\}$. Our empirical envelope audit examines **record curves of rank $r = 2 \dots 6$**, explicitly focusing on the frontier beyond corank $1$ without claiming any analytic proof of BSD or any link to $L'(1)/L(1)$.

## 2. OVRP v2 Audit Results (`vault/bsd_oasis_audit_verdict.json`)
- **Linear equality ($r \approx 0.809 \log_{10} N$, tol. $\pm 0.5$):** **`REFUTADO` (`4/11`)**
- **Empirical upper envelope ($r \le 0.434 \ln N$):** **`11/11`** (including large-conductor controls $N \in \{10^6, 10^9\}$ with $r \in \{0, 1\}$)


> **Methodological Note (In-Sample vs. Out-of-Sample):** The initial RMSE comparison between linear $\ln N$ and Brumer-type $\ln N / \ln \ln N$ scaling was performed *in-sample* on 6 record curves (`r = 1..6`). It serves only as an exploratory indicator; the decisive falsification test is the pre-registered *out-of-sample* audit against the LMFDB API (`scripts/fetch_lmfdb_bsd_audit.py`).


## 2b. Out-of-Sample LMFDB Stress-Test (`vault/lmfdb_curves.csv`, 800 curves)
- **Dataset SHA-256:** `9eb9303a69ce66667b3cd5b0b4c8e2e58ce2ba9f24df26750a0c997a271bcb10`
- **Envelope ($r \le 0.4338 \ln N$):** **`CONFIRMADO`** (violations: `0/800`)
- **Max $\kappa = r/\ln N$ by CM:** `{'non-CM': 0.3294, 'CM': 0.0868}`
- **Max $\kappa = r/\ln N$ by root number $w(E)$:** `{'1': 0.3294, '-1': 0.3218}`
- **Max $\kappa = r/\ln N$ by torsion (top):** `{'[]': 0.3294, '[2]': 0.286, '[3]': 0.2656, '[4]': 0.0869}`
- **Caveats & Coverage:** Curves represent one member per LMFDB isogeny class (`lmfdb_number=1`) excluding preliminary pilot conductors. LMFDB coverage is incomplete above published complete conductor bounds (all rank-4 rows lie above `500,000`). CM curves in this sample occur only in rank 0/1 controls, so no claims are made about CM behavior at higher ranks. Root numbers were pulled from `ec_localdata` and cross-checked against analytic rank parity.

## 3. Group-Theoretic & Galois Decomposition (Roadmap for LMFDB Scaling)
Rather than fitting a single global constant across heterogeneous curves, the next pre-registered LMFDB audit will stratify $\kappa(N) = r/\ln N$ by:
1. **Mordell–Weil torsion subgroup** $E(\mathbb{Q})_{\text{tors}}$ (15 finite groups by Mazur's theorem).
2. **Galois representation symmetry** $\rho_{E,p}: G_{\mathbb{Q}} \to \mathrm{GL}_2(\mathbb{F}_p)$ (CM curves with smaller Galois image vs. non-CM curves).
3. **Quadratic twists** $E^{(d)}$ (root number parity $w(E^{(d)}) \in \{+1, -1\}$).

## 4. Erratum & Separation of Concerns
The Oasis Framework does **not** prove BSD. This negative result in number theory (`REFUTADO` on the linear equality) is documented to preserve scientific integrity and remains strictly separated from the verified engineering core (`ovrp-audit`, `oasis-golden-pace`, and the fiscal OCR/IRPF suite).
