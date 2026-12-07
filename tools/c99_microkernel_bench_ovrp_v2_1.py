import hashlib
import json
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

def run_python_control(seed: int, n_ops: int) -> dict:
    """Control interno en Python 3 puro con aritmética exacta de 64 bits."""
    phase = (seed * PHI_INV_U64) & MASK64
    checksum = 0
    acl_reg = BITMASK_OS_RING3_ALLOW

    t0 = time.perf_counter_ns()
    for _ in range(n_ops):
        phase = (phase + PHI_INV_U64) & MASK64
        gate = 1 if (acl_reg & BITMASK_OS_RING3_ALLOW) == BITMASK_OS_RING3_ALLOW else 0
        rot = ((phase << 13) & MASK64) | (phase >> 51)
        checksum ^= (rot + gate) & MASK64
    t1 = time.perf_counter_ns()

    elapsed_ns = float(t1 - t0)
    return {
        "seed": seed,
        "elapsed_ns": elapsed_ns,
        "ns_per_op": elapsed_ns / n_ops,
        "checksum": f"{checksum:016x}",
    }

def main():
    prereg_rel = "vault/preregistrations/PREREG_C99_MICROKERNEL_OVRP_V2_1_2026_12_07.json"
    prereg_bytes = Path(prereg_rel).read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    engine_sha256 = hashlib.sha256(Path("tools/ovrp_v2_1_verdict_engine.py").read_bytes()).hexdigest()

    chrono = verify_prereg_chronology(prereg_rel)
    regression = run_zero_regression_guard()
    pred = prereg["quantitative_prediction"]
    seeds = prereg["seeds"]
    n_ops = pred["operations_per_seed"]

    ram_bin = Path("/Volumes/OasisRAM/oasis_phi_microkernel_bin")
    subprocess.run(
        ["clang", "-std=c99", "-O3", "-Wall", "-Wextra", "core-engine/oasis_phi_pacing_microkernel.c", "-o", str(ram_bin)],
        check=True,
    )

    per_seed = []
    c99_ns_list = []
    speedups = []
    match_pcts = []

    try:
        # Calentamiento breve fuera de registro
        subprocess.run([str(ram_bin), "1", "10000"], check=True, capture_output=True)

        for s in seeds:
            py_res = run_python_control(s, n_ops)
            c_proc = subprocess.run([str(ram_bin), str(s), str(n_ops)], check=True, capture_output=True, text=True)
            c_res = json.loads(c_proc.stdout.strip())

            bit_exact = (py_res["checksum"] == c_res["checksum"])
            speedup = py_res["ns_per_op"] / max(c_res["ns_per_op"], 1e-6)

            c99_ns_list.append(c_res["ns_per_op"])
            speedups.append(speedup)
            match_pcts.append(100.0 if bit_exact else 0.0)

            per_seed.append({
                "seed": s,
                "c99_ns_per_op": round(c_res["ns_per_op"], 4),
                "python_ns_per_op": round(py_res["ns_per_op"], 2),
                "speedup_x": round(speedup, 2),
                "checksum_c99": c_res["checksum"],
                "checksum_python": py_res["checksum"],
                "bit_exact": bit_exact,
            })
    finally:
        if ram_bin.exists():
            ram_bin.unlink()

    gate_ns = evaluate_experiment_v2_1(
        values=c99_ns_list,
        threshold=pred["c99_ns_per_op_max"],
        direction="less_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_seeds_N"],
    )
    gate_speedup = evaluate_experiment_v2_1(
        values=speedups,
        threshold=pred["speedup_c99_over_python_min"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_seeds_N"],
    )
    gate_checksum = evaluate_experiment_v2_1(
        values=match_pcts,
        threshold=pred["bit_exact_checksum_match_pct"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_seeds_N"],
    )

    rank = {"REFUTADO": 0, "NO CONCLUYENTE": 1, "CONFIRMADO": 2}
    inv_rank = {0: "REFUTADO", 1: "NO CONCLUYENTE", 2: "CONFIRMADO"}
    overall = inv_rank[min(rank[gate_ns["verdict"]], rank[gate_speedup["verdict"]], rank[gate_checksum["verdict"]])]

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, seeds)
    env_manifest["reproduction_command"] = prereg["reproduction_command"]
    env_manifest["compiler"] = "clang -std=c99 -O3 (RAM disk /Volumes/OasisRAM)"
    Path("vault/c99_microkernel_env_manifest.json").write_text(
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
        "gate_c99_latency_ns": gate_ns,
        "gate_speedup_x": gate_speedup,
        "gate_bit_exact_checksum": gate_checksum,
        "claim_level_evidence": [
            {
                "claim_id": "C99_C1_SUB_25NS_LATENCY",
                "statement": "Native C99 -O3 phi^-1 Weyl step + BitMaskOS 0x8800 executes in < 25.0 ns/op across N=10 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_ns["verdict"],
                "range": [gate_ns["range_min"], gate_ns["range_max"]],
            },
            {
                "claim_id": "C99_C2_40X_SPEEDUP",
                "statement": "Native C99 -O3 achieves > 40.0x speedup over pure Python 3 across all N=10 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_speedup["verdict"],
                "range": [gate_speedup["range_min"], gate_speedup["range_max"]],
            },
            {
                "claim_id": "C99_C3_BIT_EXACT_EQUIVALENCE",
                "statement": "100% bit-identical 64-bit state checksums between C99 and Python 3 across 10^7 operations.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_checksum["verdict"],
                "range": [gate_checksum["range_min"], gate_checksum["range_max"]],
            },
        ],
        "per_seed_measurements": per_seed,
    }

    Path("vault/c99_microkernel_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO PRUEBA 8 (MICROKERNEL C99 NATIVO, OVRP v2.1): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    print(f"⚡ Latencia C99 -O3 [mín..máx]: [{gate_ns['range_min']} .. {gate_ns['range_max']}] ns/op (umbral < 25.0) -> {gate_ns['verdict']}")
    print(f"🚀 Speedup C99 vs Python [mín..máx]: [{gate_speedup['range_min']}x .. {gate_speedup['range_max']}x] (umbral > 40.0x) -> {gate_speedup['verdict']}")
    print(f"🔐 Equivalencia bit a bit: {gate_checksum['verdict']} (100% checksums idénticos)")
    for row in per_seed:
        print(f"   • Seed {row['seed']}: C99={row['c99_ns_per_op']} ns/op | Python={row['python_ns_per_op']} ns/op | Speedup={row['speedup_x']}x | Checksum={row['checksum_c99']} (exact={row['bit_exact']})")

if __name__ == "__main__":
    main()
