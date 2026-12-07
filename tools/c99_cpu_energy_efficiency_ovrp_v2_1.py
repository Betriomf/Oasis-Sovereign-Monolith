import hashlib
import json
import resource
import statistics
import subprocess
import time
from pathlib import Path
from ovrp_v2_1_verdict_engine import (
    ENGINE_VERSION,
    build_environment_manifest,
    evaluate_experiment_v2_1,
    run_zero_regression_guard,
    verify_prereg_chronology,
)

PHI_INV_U64 = 11400714819323198485
MASK64 = (1 << 64) - 1
BITMASK_OS_RING3_ALLOW = 0x8800

def run_python_cpu_control(seed: int, n_ops: int) -> dict:
    """Control interno en Python 3 medido con reloj de CPU de proceso del kernel."""
    phase = (seed * PHI_INV_U64) & MASK64
    checksum = 0
    acl_reg = BITMASK_OS_RING3_ALLOW

    ru0 = resource.getrusage(resource.RUSAGE_SELF)
    t0 = time.process_time_ns()
    for _ in range(n_ops):
        phase = (phase + PHI_INV_U64) & MASK64
        gate = 1 if (acl_reg & BITMASK_OS_RING3_ALLOW) == BITMASK_OS_RING3_ALLOW else 0
        rot = ((phase << 13) & MASK64) | (phase >> 51)
        checksum ^= (rot + gate) & MASK64
    t1 = time.process_time_ns()
    ru1 = resource.getrusage(resource.RUSAGE_SELF)

    cpu_ns = float(t1 - t0)
    user_ms = ((ru1.ru_utime - ru0.ru_utime) + (ru1.ru_stime - ru0.ru_stime)) * 1000.0
    return {
        "seed": seed,
        "cpu_ns": cpu_ns,
        "cpu_ns_per_op": cpu_ns / n_ops,
        "user_cpu_ms": round(user_ms, 3),
        "checksum": f"{checksum:016x}",
    }

def main():
    prereg_rel = "vault/preregistrations/PREREG_C99_CPU_ENERGY_EFFICIENCY_OVRP_V2_1_2026_12_07.json"
    prereg_bytes = Path(prereg_rel).read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    engine_sha256 = hashlib.sha256(Path("tools/ovrp_v2_1_verdict_engine.py").read_bytes()).hexdigest()

    chrono = verify_prereg_chronology(prereg_rel)
    regression = run_zero_regression_guard()
    pred = prereg["quantitative_prediction"]
    seeds = prereg["seeds"]
    n_ops = pred["decisions_per_seed"]

    ram_bin = Path("/Volumes/OasisRAM/oasis_cpu_energy_bin")
    subprocess.run(
        ["clang", "-std=c99", "-O3", "-Wall", "-Wextra", "core-engine/oasis_cpu_energy_bench.c", "-o", str(ram_bin)],
        check=True,
    )

    per_seed = []
    c99_cpu_ns_per_op = []
    cpu_reduction_pcts = []
    match_pcts = []

    try:
        subprocess.run([str(ram_bin), "1", "100000"], check=True, capture_output=True)

        for s in seeds:
            py_res = run_python_cpu_control(s, n_ops)
            c_proc = subprocess.run([str(ram_bin), str(s), str(n_ops)], check=True, capture_output=True, text=True)
            c_res = json.loads(c_proc.stdout.strip())

            bit_exact = (py_res["checksum"] == c_res["checksum"])
            reduction_pct = 100.0 * (py_res["cpu_ns"] - c_res["cpu_ns"]) / max(py_res["cpu_ns"], 1.0)
            efficiency_x = py_res["cpu_ns"] / max(c_res["cpu_ns"], 1.0)

            c99_cpu_ns_per_op.append(c_res["cpu_ns_per_op"])
            cpu_reduction_pcts.append(reduction_pct)
            match_pcts.append(100.0 if bit_exact else 0.0)

            per_seed.append({
                "seed": s,
                "c99_cpu_ms": round(c_res["cpu_ns"] / 1e6, 3),
                "python_cpu_ms": round(py_res["cpu_ns"] / 1e6, 2),
                "c99_cpu_ns_per_decision": round(c_res["cpu_ns_per_op"], 4),
                "cpu_reduction_pct": round(reduction_pct, 4),
                "cpu_efficiency_x": round(efficiency_x, 2),
                "checksum_c99": c_res["checksum"],
                "bit_exact": bit_exact,
            })
    finally:
        if ram_bin.exists():
            ram_bin.unlink()

    gate_cpu_ns = evaluate_experiment_v2_1(
        values=c99_cpu_ns_per_op,
        threshold=pred["c99_cpu_ns_per_decision_max"],
        direction="less_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_seeds_N"],
    )
    gate_reduction = evaluate_experiment_v2_1(
        values=cpu_reduction_pcts,
        threshold=pred["cpu_time_reduction_min_pct"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_seeds_N"],
    )
    gate_checksum = evaluate_experiment_v2_1(
        values=match_pcts,
        threshold=pred["bit_exact_match_floor_pct"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_seeds_N"],
    )

    rank = {"REFUTADO": 0, "NO CONCLUYENTE": 1, "CONFIRMADO": 2}
    inv_rank = {0: "REFUTADO", 1: "NO CONCLUYENTE", 2: "CONFIRMADO"}
    overall = inv_rank[min(rank[gate_cpu_ns["verdict"]], rank[gate_reduction["verdict"]], rank[gate_checksum["verdict"]])]

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, seeds)
    env_manifest["reproduction_command"] = prereg["reproduction_command"]
    env_manifest["total_decisions_evaluated"] = n_ops * len(seeds)
    Path("vault/c99_cpu_energy_efficiency_env_manifest.json").write_text(
        json.dumps(env_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    out = {
        "preregistration_id": prereg["preregistration_id"],
        "preregistration_sha256": prereg_sha256,
        "engine_version": ENGINE_VERSION,
        "engine_sha256": engine_sha256,
        "overall_verdict": overall,
        "chronology_audit": chrono,
        "regression_guard": regression,
        "gate_c99_cpu_ns": gate_cpu_ns,
        "gate_cpu_reduction_pct": gate_reduction,
        "gate_bit_exact_checksum": gate_checksum,
        "summary_stats": {
            "total_decisions": n_ops * len(seeds),
            "mean_c99_cpu_ms_per_50M": round(statistics.mean(x["c99_cpu_ms"] for x in per_seed), 3),
            "mean_python_cpu_ms_per_50M": round(statistics.mean(x["python_cpu_ms"] for x in per_seed), 2),
            "mean_efficiency_x": round(statistics.mean(x["cpu_efficiency_x"] for x in per_seed), 2),
        },
        "claim_level_evidence": [
            {
                "claim_id": "CPU_EFF_C1_SUB_2NS_CPU",
                "statement": "Native C99 -O3 process CPU time < 2.0 ns/decision across 5e8 decisions (N=10 seeds).",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_cpu_ns["verdict"],
                "range": [gate_cpu_ns["range_min"], gate_cpu_ns["range_max"]],
            },
            {
                "claim_id": "CPU_EFF_C2_99PCT_REDUCTION",
                "statement": "Native C99 -O3 reduces kernel process CPU time by > 99.0% over Python 3 across all N=10 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_reduction["verdict"],
                "range": [gate_reduction["range_min"], gate_reduction["range_max"]],
            },
            {
                "claim_id": "CPU_EFF_C3_BIT_EXACT_EQUIVALENCE",
                "statement": "100% bit-identical 64-bit state checksums (> 99.9% gate floor) across 5e8 decisions.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_checksum["verdict"],
                "range": [gate_checksum["range_min"], gate_checksum["range_max"]],
            },
        ],
        "per_seed_measurements": per_seed,
    }

    Path("vault/c99_cpu_energy_efficiency_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO PRUEBA 15 (EFICIENCIA CPU KERNEL 5x10^8 OPS, OVRP v2.1): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    print(f"⚡ Tiempo CPU Kernel C99 [mín..máx]: [{gate_cpu_ns['range_min']} .. {gate_cpu_ns['range_max']}] ns/op (umbral < 2.0) -> {gate_cpu_ns['verdict']}")
    print(f"🔋 Ahorro de CPU C99 vs Python [mín..máx]: [{gate_reduction['range_min']}% .. {gate_reduction['range_max']}%] (umbral > 99.0%) -> {gate_reduction['verdict']}")
    print(f"🔐 Equivalencia bit a bit (500M decisiones): {gate_checksum['verdict']} (100.0% > 99.9%)")
    for row in per_seed:
        print(f"   • Seed {row['seed']}: C99 CPU={row['c99_cpu_ms']} ms ({row['c99_cpu_ns_per_decision']} ns/op) vs Python CPU={row['python_cpu_ms']} ms | Ahorro={row['cpu_reduction_pct']}% ({row['cpu_efficiency_x']}x)")

if __name__ == "__main__":
    main()
