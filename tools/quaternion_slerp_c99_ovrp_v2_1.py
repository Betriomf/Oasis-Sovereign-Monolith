import ctypes, hashlib, json, math, statistics, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from ovrp_v2_1_verdict_engine import (
    ENGINE_VERSION, build_environment_manifest, evaluate_experiment_v2_1,
    run_zero_regression_guard, verify_prereg_chronology,
)

BENCH_C = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <time.h>

typedef struct { double w, x, y, z; } oasis_quat_t;
extern oasis_quat_t oasis_quat_slerp(oasis_quat_t a, oasis_quat_t b, double t);

static inline double quat_len(oasis_quat_t q) {
    return sqrt(q.w*q.w + q.x*q.x + q.y*q.y + q.z*q.z);
}

int main(int argc, char **argv) {
    uint64_t seed = (argc > 1) ? strtoull(argv[1], NULL, 10) : 19001ULL;
    uint64_t n_ops = (argc > 2) ? strtoull(argv[2], NULL, 10) : 10000000ULL;

    oasis_quat_t q_idle  = {1.0, 0.0, 0.0, 0.0};
    oasis_quat_t q_burst = {0.5, 0.5, 0.5, 0.5};
    oasis_quat_t q_cur   = q_idle;

    double max_drift = 0.0;
    double max_jerk_slerp = 0.0;
    double max_jerk_step  = 0.0;
    oasis_quat_t prev_step = q_idle;

    struct timespec t0, t1;
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t0);

    uint64_t rng = seed * 6364136223846793005ULL + 1ULL;
    for (uint64_t i = 0; i < n_ops; i++) {
        rng = rng * 6364136223846793005ULL + 1442695040888963407ULL;
        int burst = ((rng >> 62) == 3ULL);
        oasis_quat_t target = burst ? q_burst : q_idle;
        oasis_quat_t next = oasis_quat_slerp(q_cur, target, 0.125);

        double dw = next.w - q_cur.w, dx = next.x - q_cur.x, dy = next.y - q_cur.y, dz = next.z - q_cur.z;
        double jerk_s = sqrt(dw*dw + dx*dx + dy*dy + dz*dz);
        if (jerk_s > max_jerk_slerp) max_jerk_slerp = jerk_s;

        double sw = target.w - prev_step.w, sx = target.x - prev_step.x, sy = target.y - prev_step.y, sz = target.z - prev_step.z;
        double jerk_st = sqrt(sw*sw + sx*sx + sy*sy + sz*sz);
        if (jerk_st > max_jerk_step) max_jerk_step = jerk_st;

        double norm2 = next.w*next.w + next.x*next.x + next.y*next.y + next.z*next.z;
        double drift = fabs(norm2 - 1.0);
        if (drift > max_drift) max_drift = drift;

        q_cur = next;
        prev_step = target;
    }

    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t1);
    double cpu_ns = (double)(t1.tv_sec - t0.tv_sec) * 1e9 + (double)(t1.tv_nsec - t0.tv_nsec);
    double ns_per_op = cpu_ns / (double)n_ops;
    double jerk_red_pct = 100.0 * (max_jerk_step - max_jerk_slerp) / max_jerk_step;
    printf("{\"ns_per_op\": %.4f, \"max_drift\": %.12f, \"jerk_reduction_pct\": %.4f, \"final_w\": %.6f}\n",
           ns_per_op, max_drift, jerk_red_pct, q_cur.w);
    return 0;
}
"""

def main():
    prereg_path = ROOT / "vault" / "preregistrations" / "PREREG_QUATERNION_SLERP_C99_OVRP_V2_1_2026_12_09.json"
    prereg_bytes = prereg_path.read_bytes()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()

    engine_path = ROOT / "tools" / "ovrp_v2_1_verdict_engine.py"
    engine_sha256 = hashlib.sha256(engine_path.read_bytes()).hexdigest()

    chrono = verify_prereg_chronology("vault/preregistrations/PREREG_QUATERNION_SLERP_C99_OVRP_V2_1_2026_12_09.json")
    regression = run_zero_regression_guard()

    pred = prereg["quantitative_prediction"]
    seeds = prereg["seeds"]
    n_ops = pred["decisions_per_seed"]

    with tempfile.TemporaryDirectory() as tmpd:
        c_file = Path(tmpd) / "bench_quat.c"
        bin_file = Path(tmpd) / "bench_quat"
        c_file.write_text(BENCH_C, encoding="utf-8")
        subprocess.run([
            "clang", "-std=c99", "-O3", str(c_file),
            str(ROOT / "core-engine" / "liboasis_quat.dylib"),
            "-Wl,-rpath," + str(ROOT / "core-engine"),
            "-lm", "-o", str(bin_file)
        ], check=True)

        ns_vals, drift_vals, jerk_vals, per_seed = [], [], [], []
        for s in seeds:
            res = subprocess.run([str(bin_file), str(s), str(n_ops)], capture_output=True, text=True, check=True)
            row = json.loads(res.stdout.strip())
            row["seed"] = s
            per_seed.append(row)
            ns_vals.append(row["ns_per_op"])
            drift_vals.append(row["max_drift"])
            jerk_vals.append(row["jerk_reduction_pct"])

    gate_ns = evaluate_experiment_v2_1(ns_vals, pred["max_ns_per_decision"], "less_than", True, chrono["chronological_ok"], pred["min_independent_seeds_N"])
    gate_drift = evaluate_experiment_v2_1(drift_vals, pred["max_norm_drift"], "less_than", True, chrono["chronological_ok"], pred["min_independent_seeds_N"])
    gate_jerk = evaluate_experiment_v2_1(jerk_vals, pred["min_jerk_reduction_vs_step_pct"], "greater_than", True, chrono["chronological_ok"], pred["min_independent_seeds_N"])

    rank = {"REFUTADO": 0, "NO CONCLUYENTE": 1, "CONFIRMADO": 2}
    inv = {0: "REFUTADO", 1: "NO CONCLUYENTE", 2: "CONFIRMADO"}
    overall = inv[min(rank[gate_ns["verdict"]], rank[gate_drift["verdict"]], rank[gate_jerk["verdict"]])]

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, seeds)
    Path("vault/quaternion_slerp_c99_env_manifest.json").write_text(json.dumps(env_manifest, indent=2) + "\n", encoding="utf-8")

    out = {
        "preregistration_id": prereg["preregistration_id"],
        "preregistration_sha256": prereg_sha256,
        "engine_version": ENGINE_VERSION,
        "engine_sha256": engine_sha256,
        "overall_verdict": overall,
        "chronology_audit": chrono,
        "regression_guard": regression,
        "gate_ns_per_decision": gate_ns,
        "gate_unit_norm_drift": gate_drift,
        "gate_jerk_reduction_pct": gate_jerk,
        "per_seed_measurements": per_seed,
    }
    Path("vault/quaternion_slerp_c99_ovrp_v2_1_verdict.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    print(f"VEREDICTO PRUEBA 18 (CUATERNIONES S^3 SLERP C99, OVRP v2.1): {overall}")
    print(f"Latencia CPU [min..max]: [{gate_ns.get('range_min', 'N/A')} .. {gate_ns.get('range_max', 'N/A')}] ns/op (umbral < 15.0) -> {gate_ns['verdict']}")
    print(f"Deriva norma |q|^2-1 [min..max]: [{gate_drift.get('range_min', 'N/A')} .. {gate_drift.get('range_max', 'N/A')}] (umbral < 1e-5) -> {gate_drift['verdict']}")
    print(f"Reduccion jerk vs step [min..max]: [{gate_jerk.get('range_min', 'N/A')}% .. {gate_jerk.get('range_max', 'N/A')}%] (umbral > 20.0%) -> {gate_jerk['verdict']}")

if __name__ == "__main__":
    main()
