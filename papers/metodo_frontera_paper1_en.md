# The Frontier Method: Evidence Ladders, Falsifiable Verdicts, and Regime-Transition Maps for Computational Claims

**Author:** Mariano Panzano Caballé (`Betriomf` / Oasis Sovereign Monolith)
**Date:** December 23, 2026
**Protocol:** OVRP v2 + Frontier Operator v1.1 (`scripts/frontier_operator.py`, `op_sha: 17d3e0f9a2b0…`)
**Schema:** `vault/frontier/schema_v1.json` (Schema v1.1)

## Abstract
Computational science typically publishes isolated positive points ("method $X$ works"). We propose the **Frontier Method** (*Método Frontera*), a publication contract that maps where a claim holds and where it fails: a pre-registered grid $G$, an explicit adjacency rule $A$, a three-valued verdict per cell (`CONFIRMADO`, `REFUTADO`, `NO_CONCLUYENTE`, plus `EMPATE` under a pre-specified equivalence margin), and an auditable transition operator $F(G, A, v) = \{\{x, y\} \in A : \{v(x), v(y)\} = \{\text{C}, \text{R}\}\}$ restricted strictly to **ordered, strictly adjacent axes**. Negative regions and unresolved pending zones are published as first-class results. We validate the contract retrospectively on three real artifacts—a two-cell slice of Paper 65 ($n_{\mathrm{col}}/S$), the exhaustive LMFDB BSD envelope audit (`10.5281/zenodo.25535013`), and the ECC parameter verification baseline (`10.5281/zenodo.25536124`)—and verify four automated contract tests.

## 1. The Evidence Ladder
Every claim is annotated with its measured environment (`env_level`) and degree of independence (`independence`):
1. **Simulation (`1_sim`):** model-level assumptions and seeds.
2. **Local (`2_local`):** real code on a single machine (e.g., loopback or local UDP).
3. **Controlled LAN (`3_lan`):** two or more machines with documented topology.
4. **Open WAN (`4_wan`):** external routes under explicit measurement windows.
5. **Independent Replication (`independent_replication`):** separate attribute recording whether another team collected new data, pre-registered its own plan, and issued its own verdict.

A higher rung is never inherited from a lower one.

## 2. The Frontier Operator & Data Contract (Schema v1.1)
Cells are stored in JSONL format (`vault/frontier/frontier_registry.jsonl`) conforming to `vault/frontier/schema_v1.json` (`schema_version: "1.1"`). Both the measured effect $\Delta$ and the minimum useful threshold $\delta$ are **defined per study and pre-registered before execution**. Each cell explicitly distinguishes `interval_type` (`deterministic`, `ci_95`, or `bonferroni_simultaneous`) and `axis_type` (`ordered` or `categorical`):
- `CONFIRMADO` requires $L > \delta$.
- `REFUTADO` requires $U \le \delta$.
- Otherwise the cell is `NO_CONCLUYENTE` (opening a `ZONA_PENDIENTE` rather than drawing a false edge).

The reference validator (`scripts/frontier_operator.py`, pure Python stdlib) records the full 64-character `operator_sha256` in `transitions_log.jsonl` and enforces strict adjacency (`axis_order[b] - axis_order[a] == 1`) exclusively along `ordered` axes:

    F(G, A, v) = { {x, y} in A : axis_type = ordered, order_y - order_x = 1, {v(x), v(y)} = {CONFIRMADO, REFUTADO} }

## 3. Retrospective Validation (3 Real Artifacts, 5 Cells, 4/4 Contract Tests)
All three artifacts below are **retrospective** contract validations (`retrospective: true`), not independent confirmatory replications:
- **Foundational transition example (Paper 65 — Fibonacci collision map):** The registry holds a **two-cell slice** (`S = 13` and `S = 14`, `axis_type: ordered`, `interval_type: deterministic`) of the full sweep. Running `frontier_operator.py` emits exactly **1 resolved transition**: `S: 13 → 14` (`CONFIRMADO → REFUTADO`).
- **Exhaustive BSD census (`10.5281/zenodo.25535013`):** 3,064,705 curve rows spanning 2,164,260 distinct isogeny classes ($N < 500{,}000$), `0` violations of $r \le 0.4338 \ln N$ (`CONFIRMADO`). Here `estimate = 0.0822` is the **deterministic envelope margin** $c_{\max} - \kappa_{\max} = 0.4338 - 0.3516 = 0.0822$, not a probability or statistical confidence interval.
- **ECC parameter baseline (`10.5281/zenodo.25536124`):** Included as a **categorical contract-demonstration pair** (`axis_type: categorical`), explicitly **excluded from regime transitions** by the operator: `secp256k1` (`all_checks_pass = 1.0`, `CONFIRMADO`) versus equation-computed `Test_Anomalous_F11` ($y^2 \equiv x^3 + x + 5 \pmod{11}$, `#E=11=p`, `all_checks_pass = 0.0`, `REFUTADO`).
- **Automated self-tests (`--test-seeded-error`):** **4/4 passed** — (1) `C → R` transition detected on adjacent ordered axis, (2) categorical axis produces `0` transitions, (3) `C → NO_CONCLUYENTE` emits `ZONA_PENDIENTE`, and (4) seeded contract violation (`CONFIRMADO` with `ci_low = 0.89 <= delta_min = 0.99`) is rejected.

## 4. Differentiation & Related Work
| Approach | Primary Role | What Frontier Method Adds |
| :--- | :--- | :--- |
| Factorial / Sobol / Morris | In-experiment effect & sensitivity analysis | Sealed per-cell verdict contract & persistent regime-transition log |
| Change-point detection | Statistical breakpoint estimation | Pre-registered `delta_min`, explicit `NO_CONCLUYENTE` pending zones, and `operator_sha256` |
| Registered Reports (Nosek et al.) | Pre-registration & bias reduction | Structured multi-cell grid schema (`JSONL`) with cryptographic timestamping (`.ots`) |

An OpenTimestamps `.ots` receipt proves byte existence prior to anchoring, not absence of prior data exploration. Any theoretical connection to the Panzano Attractor ($\kappa \approx 2.3097$) is explicitly marked as an untested mechanistic hypothesis.

## 5. Three-Paper Roadmap
1. **Paper 1 (This preprint):** Mathematical and methodological foundations of the Frontier Method and its JSONL/OVRP v1.1 contract.
2. **Paper 2 (Application to $\phi^{-1}$):** Pre-registered confirmatory sweep separating simulation, local loopback/UDP, and controlled multi-machine runs.
3. **Paper 3 (Transfer):** Applying the same contract and the forthcoming `frontier-audit` PyPI package to a non-$\phi$ algorithm (e.g., van der Corput vs. jitter).
