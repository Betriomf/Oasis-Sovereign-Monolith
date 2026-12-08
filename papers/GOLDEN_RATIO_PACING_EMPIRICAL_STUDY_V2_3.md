# Empirical Phase Boundaries and Native C99 Execution of Golden-Ratio ($\varphi^{-1}$) Low-Discrepancy Dispatch Pacing Under OVRP v2.1

**Author:** Mariano Panzano Caballé — Oasis Sovereign Research, Barcelona, Spain  
**Zenodo Archival Record (v2.3.0):** `10.5281/zenodo.24974430` (`https://zenodo.org/record/24974430`)  
**Repository & Cryptographic Audit Trail:** `https://github.com/Betriomf/Oasis-Sovereign-Monolith`  
**Evaluation Engine:** Oasis Verifiable Research Protocol (`OVRP v2.1.0`, DOI `10.5281/zenodo.24948470`)

---

## Abstract

We report the complete 16-experiment empirical boundary characterization of deterministic low-discrepancy dispatch pacing driven by the golden-ratio conjugate $\varphi^{-1} = (\sqrt{5}-1)/2 \approx 0.6180339887$ (64-bit integer Weyl recurrence $x_{n+1} = (x_n + \lfloor 2^{64}\varphi^{-1}\rfloor) \bmod 2^{64}$) combined with a constant-time capability check (`BitMaskOS 0x8800`). All 16 experiments were cryptographically pre-registered via Git commits and Bitcoin OpenTimestamps prior to execution and evaluated strictly by the immutable **OVRP v2.1** verdict engine (`10.5281/zenodo.24948470`). Two regimes achieve full `CONFIRMADO` status across all pre-registered worst-case `[min, max]` seed bounds: (i) finite-queue multi-agent HTTP contention (Experiment 4, reducing $P_{99}$ tail latency by **30.9%–66.4%** across 10/10 seeds), and (ii) native C99 (`-O3`) process CPU efficiency across $5 \times 10^8$ decisions (Experiment 15, executing in **0.3618–0.684 ns/decision** with **99.89%–99.94%** kernel CPU time reduction and **100%** bit-exact state equivalence). The remaining 14 pre-registered experiments—explicitly reported as `NO CONCLUYENTE` or `REFUTADO`—delineate exact physical operating boundaries and generate testable working hypotheses for future kernel-space and multi-node deployments.

---

## 1. Methodological Governance and Prior DOIs

This work extends the Oasis Verifiable Research Pipeline (`OVRP v2.0`, DOI `10.5281/zenodo.24934234`; Master Compendium, DOI `10.5281/zenodo.24936323`; `OVRP v2.1`, DOI `10.5281/zenodo.24948470`; 5-Regime Phase Map, DOI `10.5281/zenodo.24950196`; 8-Experiment Study, DOI `10.5281/zenodo.24951632`; and Edition `v2.3.0`, DOI `10.5281/zenodo.24974430`). Under OVRP v2.1, any experiment whose worst-case `[min, max]` seed range straddles its pre-registered threshold is classified as `NO CONCLUYENTE` or `REFUTADO` without post-hoc adjustment.

---

## 2. Complete Registry of All 16 Pre-Registered Experiments

| # | Experiment & Domain | Measured Outcome | OVRP v2.1 |
| :- | :--- | :--- | :---: |
| **1** | Loopback UDP Burst (120 pkts) | $P_{99}$ ratio `[1.31..2.57]` (uncontended link) | `REFUTADO` |
| **2** | WAN HTTPS Edge (Cloudflare, $N=10$) | $P_{99}$ ratio `[0.77..1.11]` (ISP jitter) | `NO CONCLUYENTE` |
| **3** | WAN UDP DNS (`1.1.1.1:53`, $N=10$) | $P_{99}$ ratio `[0.69..1.07]` | `NO CONCLUYENTE` |
| **4** | **Contended Multi-Agent Gateway (36 agents)** | **$P_{99}$ ratio `[0.3357..0.6906]` (`-30.9%` to `-66.4%`)** | **`CONFIRMADO`** |
| **5** | Extreme Chaos Overload (72 agents, $>2\times$ cap) | 805 HTTP 429 retries; ratio `[0.60..1.96]` | `NO CONCLUYENTE` |
| **6** | Uncalibrated Token Bucket (571 vs 210 req/s) | `+30%` HTTP 429 increase | `REFUTADO` |
| **7** | WAN Interleaved A/B DNS ($N=20$, 640 pkts) | $P_{99}$ ratio `[0.72..1.43]` | `NO CONCLUYENTE` |
| **8** | Native C99 Microkernel (`-O3`, $10^7$ ops) | **0.357–0.701 ns/op** (`1014×–1806×`) | `REFUTADO*` |
| **9** | Calibrated Admission + $\varphi^{-1}$ (181.8 req/s) | 0 HTTP 429 observed; $P_{99}$ ratio `[0.59..1.81]` | `NO CONCLUYENTE` |
| **10** | Native C99 POSIX UDP Kernel (16 KB buffer) | 64.9% vs 26.12% packet delivery (`<98%` gate) | `REFUTADO` |
| **11** | Local Ollama LLM Inference (12 agents) | 180 ms window vs 42,000 ms serial inference | `NO CONCLUYENTE` |
| **12** | Compiled Go `k6` Scale Curve (4..2000 VUs) | 100 VUs mean `0.5625`; 500+ VUs local CPU saturation | `REFUTADO` |
| **13** | Distributed `k6 Cloud` vs Remote VM | Pre-registered (`013caed`), awaiting cloud VM | *Pending* |
| **14** | Proportional 9:1 Scaling (18..72 VUs, $N=8$) | Mean ratios `0.6074..0.7023`; range straddles `0.80` | `NO CONCLUYENTE` |
| **15** | **Kernel CPU Efficiency ($5\times 10^8$ decisions)** | **0.3618–0.684 ns/op, 99.89–99.94% CPU saved** | **`CONFIRMADO`** |
| **16** | Live Public HTTPS Reverse Tunnel (500 VUs) | 0.0% HTTP 200 OK (public proxy TLS rate-limit) | `REFUTADO` |

---

## 3. Confirmed Findings vs. Working Hypotheses for Future Work

* **Confirmed Finding 1 (Contended Queueing Regime, Exp. 4):** Within bounded multi-worker gateways under active contention, $\varphi^{-1}$ pacing cuts worst-case $P_{99}$ tail latency by 30.9%–66.4% across all 10 seeds (`CONFIRMADO`). In uncontended links (Exp. 1), spacing adds pure wait overhead.
* **Confirmed Finding 2 (Sub-Nanosecond C99 CPU Realization, Exp. 15):** In user-space native C99 (`clang -O3`), 64-bit Weyl phase progression plus `BitMaskOS 0x8800` checking consumes 0.3618–0.684 ns of process CPU time per decision (99.89%–99.94% reduction vs. Python across $5\times 10^8$ decisions, `CONFIRMADO`). Porting this user-space shared library (`core-engine/liboasis_kernel.dylib`) to Linux `eBPF/XDP` or SmartNIC data planes remains a target for subsequent experimental validation.
* **Working Hypothesis A (Scale-Invariant 9:1 Density, Exp. 14):** Across 18–72 VUs at constant 9:1 client-to-worker density, mean $P_{99}$ ratios remained between 0.6074 and 0.7023, though single-seed outliers (`0.8502`) yielded `NO CONCLUYENTE` under the strict `<0.80` range gate.
* **Working Hypothesis B (Calibrated Ingress Admission, Exp. 9):** Calibrating a token bucket strictly below service capacity (`181.8 req/s < 210 req/s`) eliminated `HTTP 429` rejections (`520 -> 0`) with 100% completion, trading drops for bounded frontier queueing (`NO CONCLUYENTE` on $P_{99}$).
* **Working Hypothesis C (Temporal Coupling $W \sim N \cdot \tau_{\text{service}}$, Exp. 11):** Dispersion windows orders of magnitude shorter than downstream serial inference (`180 ms` vs. `42,000 ms`) are absorbed by FIFO queueing; coupling $W$ dynamically to service duration requires dedicated testing.

---

## 4. Open-Core Dual Licensing & Intellectual Property

Conceived, implemented, and verified by **Mariano Panzano Caballé** (sole copyright holder). Scientific text licensed under **CC BY-SA 4.0**; C99 kernel bridge (`core-engine/oasis_kernel_bridge.c`), Python telemetry tools (`tools/oasis_web_kernel_telemetry.py`), and Lean 4 proofs licensed under **GNU AGPL-3.0** with exclusive commercial enterprise licensing rights reserved to the author.
