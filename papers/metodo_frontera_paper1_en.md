# The Frontier Method: Evidence Ladders, Falsifiable Verdicts, and Regime-Transition Maps for Computational Claims

**Author:** Mariano Panzano Caballé (`Betriomf` / Oasis Sovereign Monolith)
**Date:** December 23, 2026
**Protocol:** OVRP v2 + Frontier Operator v1 (`scripts/frontier_operator.py`)
**Schema:** `vault/frontier/schema_v1.json`

## Abstract
Computational science typically publishes isolated positive points ("method $X$ works"). We propose the **Frontier Method** (*Método Frontera*), a publication contract that maps where a claim holds and where it fails: a pre-registered grid $G$, an explicit neighborhood rule $A$, a three-valued verdict per cell (`CONFIRMADO`, `REFUTADO`, `NO_CONCLUYENTE`, plus `EMPATE` under a pre-specified equivalence margin), and an auditable transition operator $F(G, A, v) = \{\{x, y\} \in A : \{v(x), v(y)\} = \{\text{C}, \text{R}\}\}$. Negative regions and unresolved pending zones are published as first-class results. We validate the contract retrospectively on three real artifacts—a two-cell slice of Paper 65 ($n_{\mathrm{col}}/S$ Fibonacci collision boundary), the exhaustive LMFDB BSD envelope audit (`10.5281/zenodo.25535013`), and the ECC parameter verification baseline (`10.5281/zenodo.25536124`)—and demonstrate automated detection of a seeded contract violation (`ci_low <= delta_min` under `CONFIRMADO`).

## 1. The Evidence Ladder
Every claim is annotated with its measured environment and degree of independence:
1. **Simulation (`1_sim`):** model-level assumptions and seeds.
2. **Local (`2_local`):** real code on a single machine (e.g., loopback or local UDP).
3. **Controlled LAN (`3_lan`):** two or more machines with documented topology.
4. **Open WAN (`4_wan`):** external routes under explicit measurement windows.
5. **Independent Replication (`independent_replication`):** separate dimension recording whether another team collected new data, pre-registered its own plan, and issued its own verdict.

A higher rung is never inherited from a lower one.

## 2. The Frontier Operator & Data Contract
Cells are stored in JSONL format (`vault/frontier/frontier_registry.jsonl`) conforming to `vault/frontier/schema_v1.json`. Both the measured effect $\Delta$ and the minimum useful threshold $\delta$ are **defined per study and pre-registered before execution**—for example, $\Delta$ represents the margin to the upper envelope $c_{\max}$ in BSD, the collision ratio $n_{\mathrm{col}}/S$ in Paper 65, or the P99 latency ratio in $\phi^{-1}$ scheduling studies. For a valid confidence interval $[L, U]$ (using simultaneous intervals such as Bonferroni $1 - \alpha/m$ when declaring joint coverage across $m$ confirmatory cells):
- `CONFIRMADO` requires $L > \delta$.
- `REFUTADO` requires $U \le \delta$.
- Otherwise the cell is `NO_CONCLUYENTE` (opening a pending zone rather than drawing a false edge).

The reference validator (`scripts/frontier_operator.py`, pure Python stdlib) enforces these invariants and extracts resolved transitions strictly along ordered swept axes:

    F(G, A, v) = { {x, y} in A : {v(x), v(y)} = {CONFIRMADO, REFUTADO} }

## 3. Retrospective Validation (3 Real Artifacts, 5 Cells)
Running `python3 scripts/frontier_operator.py` on `vault/frontier/frontier_registry.jsonl` (`SHA-256: 3e24e3ce977b932b...`) demonstrates both regime-transition detection and contract enforcement:
- **Foundational transition example (Paper 65 — Fibonacci collision map):** The current registry holds a **two-cell slice** (`S = 13` and `S = 14`) of the full sweep, while the dense curve (with Fibonacci values pinned at `1.0` and the discarded hypothesis `1/phi ≈ 0.6180` plotted for transparency) is referenced in the accompanying figure. Transition resolved along the swept axis at `S: 13 → 14` (`CONFIRMADO → REFUTADO`).
- **Exhaustive BSD census (`10.5281/zenodo.25535013`):** 3,064,705 curve rows spanning 2,164,260 distinct isogeny classes ($N < 500{,}000$), `0` violations of $r \le 0.4338 \ln N$ (`CONFIRMADO`). Version 2.0.1 publicly corrected the row-vs-class count while preserving v2.0.0 in the same DOI lineage.
- **ECC parameter baseline (`10.5281/zenodo.25536124`):** Included as a **categorical contract-demonstration pair** rather than a swept-parameter transition: `secp256k1` (`CONFIRMADO`) versus equation-computed `Test_Anomalous_F11` ($y^2 \equiv x^3 + x + 5 \pmod{11}$, `#E=11, t=1`, `REFUTADO`).
- **Seeded-error check:** `python3 scripts/frontier_operator.py --test-seeded-error` rejects `SEEDED_BAD_CELL` (`CONFIRMADO` with `ci_low = 0.89 <= delta_min = 0.99`).

## 4. Differentiation & Related Work
Factorial designs, Sobol sensitivity indices, and Morris screening operate *inside* the experiment; the Frontier Method contributes the **sealed publication contract and persistent regime-transition log**. It builds on Registered Reports (Nosek et al.) by extending pre-registration to structured multi-cell grids with explicit pending zones and cryptographic timestamping (OpenTimestamps `.ots`, noting that a timestamp proves byte existence before anchoring, not absence of prior data exploration). Any theoretical connection to the Panzano Attractor ($\kappa \approx 2.3097$) is explicitly marked as an untested mechanistic hypothesis.

## 5. Three-Paper Roadmap
1. **Paper 1 (This preprint):** Mathematical and methodological foundations of the Frontier Method and its JSONL/OVRP contract.
2. **Paper 2 (Application to $\phi^{-1}$):** Pre-registered confirmatory sweep separating simulation, local loopback/UDP, and controlled multi-machine runs.
3. **Paper 3 (Transfer):** Applying the same contract and `frontier-audit` PyPI package to a non-$\phi$ scheduler or algorithm (e.g., van der Corput vs. jitter).
