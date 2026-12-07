import concurrent.futures
import hashlib
import json
import random
import socket
import statistics
import time
from pathlib import Path
from ovrp_v2_1_verdict_engine import (
    ENGINE_VERSION,
    build_environment_manifest,
    evaluate_experiment_v2_1,
    run_zero_regression_guard,
    verify_prereg_chronology,
)

PHI_INV = (5.0 ** 0.5 - 1.0) / 2.0
DNS_TARGET = ("1.1.1.1", 53)

def build_dns_query(tx_id: int) -> bytes:
    header = (
        tx_id.to_bytes(2, "big")
        + b"\x01\x00"
        + b"\x00\x01"
        + b"\x00\x00\x00\x00\x00\x00"
    )
    qname = b"\x03one\x03one\x03one\x03one\x00"
    qtype_qclass = b"\x00\x01\x00\x01"
    return header + qname + qtype_qclass

def run_interleaved_dns_seed(seed: int, n_per_arm: int = 16, window_ms: float = 60.0) -> dict:
    """
    Ejecuta ambos brazos (phi_inv y aws_decorrelated_jitter) de forma SIMULTÁNEA
    e intercalada dentro de la misma ventana de `window_ms` contra 1.1.1.1:53.
    """
    rng = random.Random(seed)
    window_s = window_ms / 1000.0

    tasks = []
    # 16 consultas phi^-1
    for i in range(n_per_arm):
        phase = ((i + 1) * PHI_INV + rng.uniform(0.0, 0.01)) % 1.0
        tasks.append(("phi_inv", i, phase * window_s))

    # 16 consultas AWS Decorrelated Jitter en el mismo intervalo
    for i in range(n_per_arm):
        tasks.append(("aws_jitter", i, rng.uniform(0.0, window_s)))

    # Mezclamos el orden de lanzamiento de hilos manteniendo los tiempos objetivo exactos
    rng.shuffle(tasks)
    t_burst_start = time.perf_counter()

    def worker(arm: str, idx: int, delay: float) -> tuple[str, bool, float]:
        if delay > 0:
            time.sleep(delay)
        arm_bit = 0x8000 if arm == "phi_inv" else 0x0000
        tx_id = (arm_bit | ((seed * 37 + idx) & 0x7FFF)) or 1
        pkt = build_dns_query(tx_id)
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(2.0)
        ok = False
        try:
            sock.sendto(pkt, DNS_TARGET)
            resp, _ = sock.recvfrom(512)
            ok = (len(resp) >= 12 and int.from_bytes(resp[:2], "big") == tx_id)
        except Exception:
            ok = False
        finally:
            sock.close()
        total_ms = (time.perf_counter() - t_burst_start) * 1000.0
        return arm, ok, total_ms

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=n_per_arm * 2) as pool:
        futs = [pool.submit(worker, arm, idx, delay) for arm, idx, delay in tasks]
        for f in concurrent.futures.as_completed(futs):
            results.append(f.result())

    phi_lats = sorted(r[2] for r in results if r[0] == "phi_inv" and r[1])
    aws_lats = sorted(r[2] for r in results if r[0] == "aws_jitter" and r[1])

    phi_resp_pct = round(100.0 * len(phi_lats) / n_per_arm, 2)
    aws_resp_pct = round(100.0 * len(aws_lats) / n_per_arm, 2)

    p99_phi = round(phi_lats[min(len(phi_lats) - 1, int(0.99 * len(phi_lats)))], 2) if phi_lats else 9999.0
    p99_aws = round(aws_lats[min(len(aws_lats) - 1, int(0.99 * len(aws_lats)))], 2) if aws_lats else 9999.0

    return {
        "seed": seed,
        "phi_p99_ms": p99_phi,
        "aws_p99_ms": p99_aws,
        "p99_ratio_phi_over_aws": round(p99_phi / max(p99_aws, 1e-6), 4),
        "phi_resp_pct": phi_resp_pct,
        "aws_resp_pct": aws_resp_pct,
    }

def main():
    prereg_rel = "vault/preregistrations/PREREG_WAN_INTERLEAVED_AB_OVRP_V2_1_2026_12_07.json"
    prereg_bytes = Path(prereg_rel).read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    engine_sha256 = hashlib.sha256(Path("tools/ovrp_v2_1_verdict_engine.py").read_bytes()).hexdigest()

    chrono = verify_prereg_chronology(prereg_rel)
    regression = run_zero_regression_guard()
    pred = prereg["quantitative_prediction"]
    seeds = prereg["seeds"]

    per_seed = []
    ratios = []
    resp_phi = []

    for s in seeds:
        row = run_interleaved_dns_seed(
            seed=s,
            n_per_arm=pred["queries_per_arm_per_seed"],
            window_ms=pred["simultaneous_window_ms"],
        )
        per_seed.append(row)
        ratios.append(row["p99_ratio_phi_over_aws"])
        resp_phi.append(row["phi_resp_pct"])
        time.sleep(0.20)

    # Cálculo del rango recortado (percentil 10 al percentil 90 sobre N=20 semillas)
    sorted_ratios = sorted(ratios)
    trimmed_ratios = sorted_ratios[2:18]  # indices 2..17 (10th to 90th percentile for N=20)
    p90_trimmed_max = round(max(trimmed_ratios), 4)

    gate_full = evaluate_experiment_v2_1(
        values=ratios,
        threshold=pred["full_range_p99_ratio_max"],
        direction="less_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_seeds_N"],
    )
    gate_trimmed = evaluate_experiment_v2_1(
        values=trimmed_ratios,
        threshold=pred["trimmed_p99_ratio_max"],
        direction="less_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=len(trimmed_ratios),
    )
    gate_resp = evaluate_experiment_v2_1(
        values=resp_phi,
        threshold=pred["min_udp_response_rate_pct"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_seeds_N"],
    )

    # Regla preregistrada exacta:
    # REFUTADO si trimmed >= 0.92 o resp < 98.0%
    # NO CONCLUYENTE si trimmed < 0.92 pero rango completo >= 1.00
    # CONFIRMADO si ambos pasan
    if gate_trimmed["verdict"] == "REFUTADO" or gate_resp["verdict"] != "CONFIRMADO":
        overall = "REFUTADO"
    elif gate_trimmed["verdict"] == "CONFIRMADO" and gate_full["verdict"] == "CONFIRMADO":
        overall = "CONFIRMADO"
    else:
        overall = "NO CONCLUYENTE"

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, seeds)
    env_manifest["reproduction_command"] = prereg["reproduction_command"]
    env_manifest["design"] = "Simultaneous Interleaved A/B (16 phi_inv + 16 aws_jitter in 60ms window)"
    Path("vault/wan_interleaved_ab_env_manifest.json").write_text(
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
        "gate_full_range": gate_full,
        "gate_trimmed_p10_p90": gate_trimmed,
        "gate_udp_response": gate_resp,
        "summary_stats": {
            "mean_ratio": round(statistics.mean(ratios), 4),
            "median_ratio": round(statistics.median(ratios), 4),
            "trimmed_p10_p90_range": [round(min(trimmed_ratios), 4), p90_trimmed_max],
            "full_range": [round(min(ratios), 4), round(max(ratios), 4)],
            "mean_phi_resp_pct": round(statistics.mean(resp_phi), 2),
        },
        "claim_level_evidence": [
            {
                "claim_id": "WAN_INTERLEAVED_C1_TRIMMED_P99",
                "statement": "Trimmed P10-P90 P99 ratio (phi^-1 / AWS Jitter) under simultaneous interleaved WAN DNS across N=20 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_trimmed["verdict"],
                "range": [round(min(trimmed_ratios), 4), p90_trimmed_max],
            },
            {
                "claim_id": "WAN_INTERLEAVED_C2_FULL_RANGE_P99",
                "statement": "Worst-case full range across all N=20 interleaved WAN DNS seeds < 1.00.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_full["verdict"],
                "range": [round(min(ratios), 4), round(max(ratios), 4)],
            },
            {
                "claim_id": "WAN_INTERLEAVED_C3_DELIVERY_FLOOR",
                "statement": "UDP DNS response rate >= 98.0% across all N=20 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_resp["verdict"],
                "range": [gate_resp["range_min"], gate_resp["range_max"]],
            },
        ],
        "per_seed_measurements": per_seed,
    }

    Path("vault/wan_interleaved_ab_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO PRUEBA 7 (WAN INTERLEAVED A/B, N=20): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    print(f"📊 Rango Recortado P10-P90 [mín..máx]: [{min(trimmed_ratios):.4f} .. {p90_trimmed_max:.4f}] (umbral < 0.92) -> {gate_trimmed['verdict']}")
    print(f"📈 Rango Completo N=20 [mín..máx]: [{min(ratios):.4f} .. {max(ratios):.4f}] (umbral < 1.00) -> {gate_full['verdict']}")
    print(f"📡 Respuesta UDP 1.1.1.1:53 [mín..máx]: [{gate_resp['range_min']}% .. {gate_resp['range_max']}%] (umbral > 98.0%) -> {gate_resp['verdict']}")
    for row in per_seed:
        print(f"   • Seed {row['seed']}: φ⁻¹ P99={row['phi_p99_ms']} ms | AWS P99={row['aws_p99_ms']} ms | Ratio={row['p99_ratio_phi_over_aws']} | Resp={row['phi_resp_pct']}%")

if __name__ == "__main__":
    main()
