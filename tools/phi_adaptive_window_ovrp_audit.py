import json
import math
import random
import statistics
import time
from pathlib import Path

PHI_INV = (math.sqrt(5.0) - 1.0) / 2.0

def fnv1a_32(text: str) -> int:
    h = 2166136261
    for b in text.encode("utf-8"):
        h ^= b
        h = (h * 16777619) & 0xFFFFFFFF
    return h

def van_der_corput(n: int, base: int = 2) -> float:
    vdc, denom = 0.0, 1.0
    while n > 0:
        denom *= base
        n, rem = divmod(n, base)
        vdc += rem / denom
    return vdc

def run_adaptive_scenario(policy: str, load_ratio: float, seed: int, capacity_per_ms: float = 12.0, base_horizon_ms: float = 100.0, loss_rate: float = 0.05):
    rng = random.Random(seed)
    n_nodes = int(capacity_per_ms * base_horizon_ms * load_ratio)
    # Ventana adaptativa proporcional a la carga estimada (evita esperar 100 ms cuando la carga es del 30%)
    adaptive_window_ms = max(10.0, (n_nodes / capacity_per_ms) * 1.05)
    n_slots = 400
    slot_counts = [0] * n_slots
    latencies = []
    timeouts = 0
    timeout_cap_ms = 250.0

    t0_cpu = time.perf_counter_ns()
    for k in range(1, n_nodes + 1):
        lost = rng.random() < loss_rate
        attempt = 2 if lost else 1

        if policy == "exp_backoff_jitter":
            cap = min(base_horizon_ms, 2.0 * (2 ** (attempt + (k % 5))))
            t_req = rng.uniform(0.0, cap) + (15.0 if lost else 0.0)
        elif policy == "van_der_corput":
            phase = van_der_corput(k + (10007 if lost else 0))
            t_req = adaptive_window_ms * phase
        elif policy == "phi_consec":
            phase = ((k + (10007 if lost else 0)) * PHI_INV) % 1.0
            tie_ns = (fnv1a_32(f"node-{k}") % 1000) * 1e-6
            t_req = adaptive_window_ms * phase + tie_ns
        elif policy == "phi_hash":
            h_idx = fnv1a_32(f"node-{k}-{attempt}")
            phase = (h_idx * PHI_INV) % 1.0
            t_req = adaptive_window_ms * phase
        else:
            raise ValueError(policy)

        slot = min(n_slots - 1, int(t_req))
        excess = max(0, slot_counts[slot] - int(capacity_per_ms) + 1)
        queue_delay = excess * 2.5
        slot_counts[slot] += 1
        total_lat = t_req + queue_delay
        if total_lat > timeout_cap_ms:
            timeouts += 1
            latencies.append(timeout_cap_ms)
        else:
            latencies.append(total_lat)
    cpu_ns_per_op = (time.perf_counter_ns() - t0_cpu) / max(1, n_nodes)

    lat_sorted = sorted(latencies)
    p99 = lat_sorted[int(0.99 * (n_nodes - 1))]
    fail_pct = 100.0 * timeouts / n_nodes
    return {"p99_ms": p99, "fail_pct": fail_pct, "cpu_ns_op": cpu_ns_per_op}

def main():
    policies = ["exp_backoff_jitter", "van_der_corput", "phi_consec", "phi_hash"]
    loads = [0.30, 0.50, 0.70, 0.90]
    n_trials = 50
    out = {}

    print("=== AUDITORÍA OVRP HONESTA: VENTANA ADAPTATIVA A LA CARGA (30%-90%) ===")
    for ld in loads:
        out[f"load_{int(ld*100)}pct"] = {}
        print(f"\n--- Carga {int(ld*100)}% (Pérdida = 5%, {n_trials} corridas) ---")
        for pol in policies:
            runs = [run_adaptive_scenario(pol, ld, seed=7000 + t) for t in range(n_trials)]
            p99_m = statistics.mean(r["p99_ms"] for r in runs)
            p99_sd = statistics.pstdev(r["p99_ms"] for r in runs)
            fail_m = statistics.mean(r["fail_pct"] for r in runs)
            cpu_m = statistics.mean(r["cpu_ns_op"] for r in runs)
            out[f"load_{int(ld*100)}pct"][pol] = {
                "p99_mean_ms": round(p99_m, 2),
                "p99_std_ms": round(p99_sd, 2),
                "fail_pct": round(fail_m, 2),
                "cpu_ns_per_op": round(cpu_m, 1),
            }
            print(f"  • {pol:20s}: P99 = {p99_m:6.2f} ± {p99_sd:5.2f} ms | fail = {fail_m:5.2f}% | CPU = {cpu_m:6.1f} ns/op")

    Path("vault/phi_adaptive_window_ovrp.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("\n✅ Auditoría adaptativa guardada en vault/phi_adaptive_window_ovrp.json (sin publicar ni duplicar DOIs).")

if __name__ == "__main__":
    main()
