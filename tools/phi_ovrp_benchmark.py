import hashlib
import json
import math
import random
import statistics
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

def ks_two_sample(sample1, sample2) -> float:
    s1 = sorted(sample1)
    s2 = sorted(sample2)
    n1, n2 = len(s1), len(s2)
    i = j = 0
    d_max = 0.0
    while i < n1 and j < n2:
        if s1[i] <= s2[j]:
            i += 1
        else:
            j += 1
        d = abs(i / n1 - j / n2)
        if d > d_max:
            d_max = d
    return d_max

def run_scenario(policy: str, load_ratio: float, seed: int, capacity_per_ms: float = 12.0, window_ms: float = 100.0, loss_rate: float = 0.05):
    rng = random.Random(seed)
    n_nodes = int(capacity_per_ms * window_ms * load_ratio)
    n_slots = 100  # ranuras de 1 ms
    slot_counts = [0] * n_slots
    latencies = []
    timeouts = 0
    timeout_cap_ms = 250.0

    for k in range(1, n_nodes + 1):
        # Pérdida de paquete inicial (5%) fuerza un segundo ciclo de backoff
        lost = rng.random() < loss_rate
        attempt = 2 if lost else 1

        if policy == "exp_backoff_jitter":
            cap = min(window_ms, 2.0 * (2 ** (attempt + (k % 5))))
            t_req = rng.uniform(0.0, cap) + (15.0 if lost else 0.0)
        elif policy == "van_der_corput":
            phase = van_der_corput(k + (10007 if lost else 0))
            t_req = window_ms * phase
        elif policy == "phi_consec":
            phase = ((k + (10007 if lost else 0)) * PHI_INV) % 1.0
            tie_ns = (fnv1a_32(f"node-{k}") % 1000) * 1e-6
            t_req = window_ms * phase + tie_ns
        elif policy == "phi_hash":
            h_idx = fnv1a_32(f"node-{k}-{attempt}")
            phase = (h_idx * PHI_INV) % 1.0
            t_req = window_ms * phase
        else:
            raise ValueError(policy)

        slot = min(n_slots - 1, int(t_req))
        # Capacidad de procesamiento por ranura de 1 ms: max 12 peticiones sin cola
        excess = max(0, slot_counts[slot] - int(capacity_per_ms) + 1)
        queue_delay = excess * 2.5
        slot_counts[slot] += 1
        total_lat = t_req + queue_delay
        if total_lat > timeout_cap_ms:
            timeouts += 1
            latencies.append(timeout_cap_ms)
        else:
            latencies.append(total_lat)

    lat_sorted = sorted(latencies)
    p99 = lat_sorted[int(0.99 * (n_nodes - 1))]
    mean_lat = statistics.mean(latencies)
    fail_pct = 100.0 * timeouts / n_nodes
    return {"p99_ms": p99, "mean_ms": mean_lat, "fail_pct": fail_pct, "latencies": latencies}

def main():
    policies = ["exp_backoff_jitter", "van_der_corput", "phi_consec", "phi_hash"]
    loads = [0.30, 0.50, 0.70, 0.90]
    n_trials = 50
    summary = {}

    print("=== BENCHMARK OVRP RUTA B: BARRIDO DE CARGA (30%-90%) + ABLACIÓN + TEST KS ===")
    for ld in loads:
        summary[f"load_{int(ld*100)}pct"] = {}
        eb_all_lat = []
        phi_all_lat = []
        print(f"\n--- Carga {int(ld*100)}% (Pérdida de red = 5%, {n_trials} corridas Monte Carlo) ---")
        for pol in policies:
            runs = [run_scenario(pol, ld, seed=5000 + t) for t in range(n_trials)]
            p99_m = statistics.mean(r["p99_ms"] for r in runs)
            p99_sd = statistics.pstdev(r["p99_ms"] for r in runs)
            fail_m = statistics.mean(r["fail_pct"] for r in runs)
            if pol == "exp_backoff_jitter":
                for r in runs[:5]:
                    eb_all_lat.extend(r["latencies"])
            if pol == "phi_consec":
                for r in runs[:5]:
                    phi_all_lat.extend(r["latencies"])
            summary[f"load_{int(ld*100)}pct"][pol] = {
                "p99_mean_ms": round(p99_m, 2),
                "p99_std_ms": round(p99_sd, 2),
                "fail_pct": round(fail_m, 2),
            }
            print(f"  • {pol:20s}: P99 = {p99_m:6.2f} ± {p99_sd:5.2f} ms | fail_pct = {fail_m:5.2f}%")

        ks_d = ks_two_sample(phi_all_lat, eb_all_lat)
        n_eff = len(phi_all_lat)
        # Aproximación asintótica p-valor KS dos muestras
        en = math.sqrt((n_eff * n_eff) / (2.0 * n_eff))
        p_ks = min(1.0, 2.0 * math.exp(-2.0 * ((ks_d * en) ** 2)))
        summary[f"load_{int(ld*100)}pct"]["ks_stat_phi_vs_eb"] = round(ks_d, 4)
        summary[f"load_{int(ld*100)}pct"]["ks_p_value"] = round(p_ks, 6)
        print(f"  -> Test KS (phi_consec vs exp_backoff): D = {ks_d:.4f}, p-valor = {p_ks:.2e}")

    Path("vault/phi_ruta_b_benchmark.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("\n✅ Resultados sellados en vault/phi_ruta_b_benchmark.json")

if __name__ == "__main__":
    main()
