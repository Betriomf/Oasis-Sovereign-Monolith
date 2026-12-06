import hashlib
import json
import math
import random
import statistics
from pathlib import Path

def evaluate_schedule_discrepancy(alpha: float, n_shards: int = 32, n_tasks: int = 2048):
    # Asignación determinista por secuencia de Kronecker θ_k = (k * alpha) mod 1
    # Mide discrepancia máxima de carga (max_load - ideal_load) y varianza entre shards
    counts = [0] * n_shards
    max_prefix_imbalance = 0.0
    for k in range(1, n_tasks + 1):
        phase = (k * alpha) % 1.0
        shard = int(phase * n_shards) % n_shards
        counts[shard] += 1
        if k % n_shards == 0:
            ideal = k / n_shards
            imb = max(abs(c - ideal) for c in counts)
            if imb > max_prefix_imbalance:
                max_prefix_imbalance = imb

    ideal_final = n_tasks / n_shards
    max_overflow = max(counts) - ideal_final
    std_load = statistics.pstdev(counts)
    return {
        "alpha": round(alpha, 8),
        "max_prefix_imbalance": round(max_prefix_imbalance, 4),
        "final_max_overflow": round(max_overflow, 4),
        "final_std_load": round(std_load, 4),
    }

def main():
    phi_inv = (math.sqrt(5.0) - 1.0) / 2.0  # Fracción áurea conjugada (número más mal aproximable por racionales)
    sqrt2_frac = math.sqrt(2.0) - 1.0
    pi_frac = math.pi - 3.0

    res_phi = evaluate_schedule_discrepancy(phi_inv)
    res_sqrt2 = evaluate_schedule_discrepancy(sqrt2_frac)
    res_pi = evaluate_schedule_discrepancy(pi_frac)

    rng = random.Random(20261206)
    null_runs = [evaluate_schedule_discrepancy(rng.uniform(0.01, 0.99)) for _ in range(1000)]
    null_imb = [r["max_prefix_imbalance"] for r in null_runs]
    null_std = [r["final_std_load"] for r in null_runs]

    p_val_imb = sum(1 for x in null_imb if x <= res_phi["max_prefix_imbalance"]) / 1000.0
    p_val_std = sum(1 for x in null_std if x <= res_phi["final_std_load"]) / 1000.0

    # Criterio OVRP: phi debe superar al 99% de los 1.000 controles aleatorios (p < 0.01)
    # y mejorar tanto a pi como a sqrt(2) en desequilibrio máximo de prefijo.
    verified = bool(
        p_val_imb < 0.01
        and res_phi["max_prefix_imbalance"] < res_sqrt2["max_prefix_imbalance"]
        and res_phi["max_prefix_imbalance"] < res_pi["max_prefix_imbalance"]
    )

    report = {
        "protocol": "OVRP-Engineering-LowDiscrepancy-Scheduler-Audit",
        "n_shards": 32,
        "n_tasks": 2048,
        "candidate_golden_ratio": res_phi,
        "control_sqrt2": res_sqrt2,
        "control_pi": res_pi,
        "null_1000_mean_prefix_imbalance": round(statistics.mean(null_imb), 4),
        "null_1000_min_prefix_imbalance": round(min(null_imb), 4),
        "p_value_prefix_imbalance": round(p_val_imb, 4),
        "p_value_final_std": round(p_val_std, 4),
        "engineering_advantage_verified": verified,
    }

    Path("vault/scheduler_ovrp_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print("=== AUDITORÍA OVRP DE INGENIERÍA: SCHEDULING DE BAJA DISCREPANCIA (2048 TAREAS / 32 SHARDS) ===")
    print(f"• Candidato φ⁻¹ (Áureo) : desequilibrio máx = {res_phi['max_prefix_imbalance']:.2f} | std final = {res_phi['final_std_load']:.4f}")
    print(f"• Control √2 - 1        : desequilibrio máx = {res_sqrt2['max_prefix_imbalance']:.2f} | std final = {res_sqrt2['final_std_load']:.4f}")
    print(f"• Control π - 3         : desequilibrio máx = {res_pi['max_prefix_imbalance']:.2f} | std final = {res_pi['final_std_load']:.4f}")
    print(f"• 1.000 controles azar  : desequilibrio medio = {statistics.mean(null_imb):.2f} | mín = {min(null_imb):.2f} | p-valor = {p_val_imb:.4f}")
    print(f"• Veredicto OVRP Ing.   : {'✅ VENTAJA REAL VERIFICADA (p < 0.01 vs 1.000 controles)' if verified else '❌ NO SUPERA CONTROLES'}")

if __name__ == "__main__":
    main()
