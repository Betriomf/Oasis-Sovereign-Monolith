import hashlib
import json
import statistics
import subprocess
from pathlib import Path
from ovrp_v2_1_verdict_engine import (
    ENGINE_VERSION,
    build_environment_manifest,
    evaluate_experiment_v2_1,
    run_zero_regression_guard,
    verify_prereg_chronology,
)

def main():
    prereg_rel = "vault/preregistrations/PREREG_C99_NATIVE_UDP_KERNEL_OVRP_V2_1_2026_12_07.json"
    prereg_bytes = Path(prereg_rel).read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    engine_sha256 = hashlib.sha256(Path("tools/ovrp_v2_1_verdict_engine.py").read_bytes()).hexdigest()

    chrono = verify_prereg_chronology(prereg_rel)
    regression = run_zero_regression_guard()
    pred = prereg["quantitative_prediction"]
    seeds = prereg["seeds"]

    ram_bin = Path("/Volumes/OasisRAM/oasis_native_udp_kernel_bin")
    subprocess.run(
        [
            "clang",
            "-std=c99",
            "-O3",
            "-pthread",
            "-Wall",
            "-Wextra",
            "core-engine/oasis_native_udp_kernel_bench.c",
            "-o",
            str(ram_bin),
        ],
        check=True,
    )

    per_seed = []
    ratios = []
    deliveries_phi = []

    try:
        for s in seeds:
            proc = subprocess.run(
                [
                    str(ram_bin),
                    str(s),
                    str(pred["burst_datagrams_per_seed"]),
                    str(pred["socket_rcvbuf_bytes"]),
                    str(pred["dispatch_window_ms"]),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            row = json.loads(proc.stdout.strip())
            ratio = row["phi_p99_ms"] / max(row["aws_p99_ms"], 1e-6)
            ratios.append(ratio)
            deliveries_phi.append(row["phi_delivery_pct"])
            per_seed.append({
                "seed": s,
                "c99_phi_p99_ms": row["phi_p99_ms"],
                "c99_aws_p99_ms": row["aws_p99_ms"],
                "p99_ratio_c99_phi_over_aws": round(ratio, 4),
                "c99_phi_delivery_pct": row["phi_delivery_pct"],
                "c99_aws_delivery_pct": row["aws_delivery_pct"],
            })
    finally:
        if ram_bin.exists():
            ram_bin.unlink()

    gate_ratio = evaluate_experiment_v2_1(
        values=ratios,
        threshold=pred["p99_latency_ratio_c99_phi_over_aws_max"],
        direction="less_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_seeds_N"],
    )
    gate_deliv = evaluate_experiment_v2_1(
        values=deliveries_phi,
        threshold=pred["min_c99_phi_delivery_pct"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_seeds_N"],
    )

    rank = {"REFUTADO": 0, "NO CONCLUYENTE": 1, "CONFIRMADO": 2}
    inv_rank = {0: "REFUTADO", 1: "NO CONCLUYENTE", 2: "CONFIRMADO"}
    overall = inv_rank[min(rank[gate_ratio["verdict"]], rank[gate_deliv["verdict"]])]

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, seeds)
    env_manifest["reproduction_command"] = prereg["reproduction_command"]
    env_manifest["socket_params"] = {
        "rcvbuf_bytes": pred["socket_rcvbuf_bytes"],
        "burst_pkts": pred["burst_datagrams_per_seed"],
        "window_ms": pred["dispatch_window_ms"],
    }
    Path("vault/c99_native_udp_kernel_env_manifest.json").write_text(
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
        "gate_p99_ratio": gate_ratio,
        "gate_udp_delivery": gate_deliv,
        "summary_stats": {
            "mean_ratio": round(statistics.mean(ratios), 4),
            "min_ratio": round(min(ratios), 4),
            "max_ratio": round(max(ratios), 4),
            "mean_c99_phi_delivery_pct": round(statistics.mean(deliveries_phi), 2),
            "mean_c99_aws_delivery_pct": round(statistics.mean(x["c99_aws_delivery_pct"] for x in per_seed), 2),
        },
        "claim_level_evidence": [
            {
                "claim_id": "C99_UDP_C1_P99_RATIO",
                "statement": "Native C99 POSIX UDP P99 RTT ratio (c99_phi / c99_aws) with 16KB SO_RCVBUF across N=10 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_ratio["verdict"],
                "range": [gate_ratio["range_min"], gate_ratio["range_max"]],
            },
            {
                "claim_id": "C99_UDP_C2_DELIVERY_FLOOR",
                "statement": "Native C99 phi^-1 UDP packet delivery >= 98.0% across all N=10 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_deliv["verdict"],
                "range": [gate_deliv["range_min"], gate_deliv["range_max"]],
            },
        ],
        "per_seed_measurements": per_seed,
    }

    Path("vault/c99_native_udp_kernel_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO PRUEBA 10 (SOCKETS UDP POSIX EN C99 NATIVO, OVRP v2.1): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    print(f"📊 Ratio P99 C99 Nativo (φ⁻¹ / AWS Jitter) [mín..máx]: [{gate_ratio['range_min']} .. {gate_ratio['range_max']}] (umbral < 0.90) -> {gate_ratio['verdict']}")
    print(f"📦 Entrega Socket 16KB: C99 φ⁻¹ media = {out['summary_stats']['mean_c99_phi_delivery_pct']}% vs C99 AWS media = {out['summary_stats']['mean_c99_aws_delivery_pct']}% (umbral > 98.0%) -> {gate_deliv['verdict']}")
    for row in per_seed:
        print(f"   • Seed {row['seed']}: C99-φ⁻¹ P99={row['c99_phi_p99_ms']} ms (Deliv={row['c99_phi_delivery_pct']}%) | C99-AWS P99={row['c99_aws_p99_ms']} ms (Deliv={row['c99_aws_delivery_pct']}%) | Ratio={row['p99_ratio_c99_phi_over_aws']}")

if __name__ == "__main__":
    main()
