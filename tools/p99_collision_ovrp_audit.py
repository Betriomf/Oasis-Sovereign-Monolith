import hashlib
import json
import math
import random
import statistics
from pathlib import Path

def simulate_reconnection_storm(mode: str, param: float = 0.0, seed: int = 0, n_nodes: int = 2048, window_ms: float = 100.0, n_slots: int = 64):
    """
    Simula una tormenta de reconexión simultánea de n_nodes tras partición de red.
    - 'kronecker': t_k = window_ms * ((k * param) mod 1)
    - 'exp_backoff_jitter': backoff exponencial truncado con Full Jitter (AWS standard)
    Mide colisiones en la misma ranura temporal (slot = window_ms / n_slots) y latencia de cola P99.
    """
    rng = random.Random(seed)
    slot_width = window_ms / n_slots
    slot_counts = [0] * n_slots
    latencies = []

    for k in range(1, n_nodes + 1):
        if mode == "kronecker":
            t_req = window_ms * ((k * param) % 1.0)
        elif mode == "exp_backoff_jitter":
            # Backoff base 1.5 ms con cap en window_ms y Full Jitter uniforme [0, cap]
            cap = min(window_ms, 1.5 * (2 ** (k % 7)))
            t_req = rng.uniform(0.0, cap)
        else:
            raise ValueError(mode)

        slot = min(n_slots - 1, int(t_req / slot_width))
        # Penalización de cola por contención dentro de la misma ranura (1.2 ms por colisión acumulada)
        queue_delay = slot_counts[slot] * 1.2
        slot_counts[slot] += 1
        latencies.append(t_req + queue_delay)

    collisions = sum(max(0, c - 1) for c in slot_counts)
    collision_rate = collisions / n_nodes
    lat_sorted = sorted(latencies)
    p99_ms = lat_sorted[int(0.99 * (n_nodes - 1))]
    mean_ms = statistics.mean(latencies)
    return {
        "collisions": collisions,
        "collision_rate": round(collision_rate, 6),
        "p99_latency_ms": round(p99_ms, 4),
        "mean_latency_ms": round(mean_ms, 4),
    }

def main():
    phi_inv = (math.sqrt(5.0) - 1.0) / 2.0
    sqrt2_frac = math.sqrt(2.0) - 1.0
    pi_frac = math.pi - 3.0

    res_phi = simulate_reconnection_storm("kronecker", param=phi_inv)
    res_sqrt2 = simulate_reconnection_storm("kronecker", param=sqrt2_frac)
    res_pi = simulate_reconnection_storm("kronecker", param=pi_frac)

    # 1.000 controles de Exponential Backoff con Full Jitter (estándar industrial)
    eb_runs = [simulate_reconnection_storm("exp_backoff_jitter", seed=10000 + s) for s in range(1000)]
    eb_p99s = [r["p99_latency_ms"] for r in eb_runs]
    eb_cols = [r["collisions"] for r in eb_runs]

    # 1.000 controles de fases Kronecker aleatorias uniformes en (0.01, 0.99)
    rng = random.Random(20261206)
    rand_phase_runs = [simulate_reconnection_storm("kronecker", param=rng.uniform(0.01, 0.99)) for _ in range(1000)]
    rp_p99s = [r["p99_latency_ms"] for r in rand_phase_runs]

    p_val_vs_eb = sum(1 for x in eb_p99s if x <= res_phi["p99_latency_ms"]) / 1000.0
    p_val_vs_rand_phase = sum(1 for x in rp_p99s if x <= res_phi["p99_latency_ms"]) / 1000.0
    p99_reduction_pct = 100.0 * (statistics.mean(eb_p99s) - res_phi["p99_latency_ms"]) / statistics.mean(eb_p99s)

    verified = bool(
        p_val_vs_eb < 0.01
        and p_val_vs_rand_phase < 0.01
        and res_phi["p99_latency_ms"] < res_pi["p99_latency_ms"]
    )

    report = {
        "protocol": "OVRP-Engineering-P99-Collision-Reconnection-Storm",
        "n_nodes": 2048,
        "n_slots": 64,
        "window_ms": 100.0,
        "candidate_phi_inv": res_phi,
        "control_sqrt2": res_sqrt2,
        "control_pi": res_pi,
        "control_exp_backoff_1000_mean_p99_ms": round(statistics.mean(eb_p99s), 4),
        "control_exp_backoff_1000_mean_collisions": round(statistics.mean(eb_cols), 2),
        "control_random_phase_1000_mean_p99_ms": round(statistics.mean(rp_p99s), 4),
        "p99_reduction_vs_exp_backoff_pct": round(p99_reduction_pct, 2),
        "p_value_vs_exp_backoff": round(p_val_vs_eb, 4),
        "p_value_vs_random_phases": round(p_val_vs_rand_phase, 4),
        "verified": verified,
    }

    Path("vault/p99_collision_ovrp_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print("=== AUDITORÍA OVRP RUTA A: TORMENTA DE RECONEXIÓN (P99 & COLISIONES) ===")
    print(f"• Candidato φ⁻¹ (Áureo)     : P99 = {res_phi['p99_latency_ms']:.2f} ms | Colisiones = {res_phi['collisions']} ({res_phi['collision_rate']*100:.2f}%)")
    print(f"• Control √2 - 1            : P99 = {res_sqrt2['p99_latency_ms']:.2f} ms | Colisiones = {res_sqrt2['collisions']} ({res_sqrt2['collision_rate']*100:.2f}%)")
    print(f"• Control π - 3             : P99 = {res_pi['p99_latency_ms']:.2f} ms | Colisiones = {res_pi['collisions']} ({res_pi['collision_rate']*100:.2f}%)")
    print(f"• Exp. Backoff + Jitter (1k): P99 medio = {statistics.mean(eb_p99s):.2f} ms | Colisiones medias = {statistics.mean(eb_cols):.1f}")
    print(f"• Fases aleatorias (1k)     : P99 medio = {statistics.mean(rp_p99s):.2f} ms")
    print(f"• Reducción P99 vs Backoff  : -{p99_reduction_pct:.2f}% | p-valor vs Backoff = {p_val_vs_eb:.4f} | p-valor vs fases = {p_val_vs_rand_phase:.4f}")
    print(f"• Veredicto OVRP            : {'✅ HITO VERIFICADO (p < 0.01 frente a Exp. Backoff y 1.000 fases aleatorias)' if verified else '❌ NO SUPERA CONTROLES'}")

if __name__ == "__main__":
    main()
