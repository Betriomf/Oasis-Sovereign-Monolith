import hashlib
import json
import random
import socket
import statistics
import threading
import time
from pathlib import Path
from ovrp_v2_1_verdict_engine import (
    ENGINE_VERSION,
    build_environment_manifest,
    evaluate_experiment_v2_1,
    run_zero_regression_guard,
    verify_prereg_chronology,
)

PHI_INV = (5.0 ** 0.5 - 1.0) / 2.0  # 0.6180339887498949

def run_single_udp_storm(mode: str, seed: int, n_clients: int = 120) -> dict:
    """
    Ejecuta una tormenta real de reconexión de `n_clients` sobre sockets UDP
    loopback reales del kernel de macOS (127.0.0.1) y mide latencia P99 de
    completado y tasa de entrega real.
    """
    rng = random.Random(seed)
    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    srv.bind(("127.0.0.1", 0))
    srv.settimeout(0.25)
    port = srv.getsockname()[1]

    received = {}
    stop_flag = threading.Event()

    def server_loop():
        while not stop_flag.is_set():
            try:
                data, _addr = srv.recvfrom(512)
                cid = int.from_bytes(data[:4], "big")
                if cid not in received:
                    received[cid] = time.perf_counter()
            except socket.timeout:
                continue
            except OSError:
                break

    th = threading.Thread(target=server_loop, daemon=True)
    th.start()

    # Ventana de dispersión de reconexión (12 ms)
    window_s = 0.012
    delays_s = []
    for i in range(n_clients):
        if mode == "phi_inv":
            # Secuencia de baja discrepancia de Weyl/Kronecker con paso áureo φ⁻¹
            phase = ((i + 1) * PHI_INV + rng.uniform(0.0, 0.02)) % 1.0
            delays_s.append(phase * window_s)
        else:
            # Rival fuerte: AWS Exponential Backoff with Decorrelated Jitter
            base = 0.0015
            cap = window_s
            sleep_s = min(cap, rng.uniform(base, base * 3.0))
            delays_s.append(sleep_s)

    order = sorted(range(n_clients), key=lambda idx: delays_s[idx])
    cli = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    t_start = time.perf_counter()
    prev_t = 0.0
    for cid in order:
        target_t = delays_s[cid]
        dt = target_t - prev_t
        if dt > 0:
            time.sleep(dt)
        prev_t = target_t
        payload = cid.to_bytes(4, "big") + b"OASIS_UDP_V2_1_PROBE_" + (b"X" * 96)
        cli.sendto(payload, ("127.0.0.1", port))

    # Espera breve de drenaje de cola FIFO del kernel
    time.sleep(0.025)
    stop_flag.set()
    cli.close()
    srv.close()
    th.join(timeout=0.5)

    latencies_ms = []
    for cid in range(n_clients):
        if cid in received:
            latencies_ms.append((received[cid] - t_start) * 1000.0)

    delivery_pct = 100.0 * len(latencies_ms) / n_clients
    lat_sorted = sorted(latencies_ms) if latencies_ms else [999.0]
    p99_idx = min(len(lat_sorted) - 1, int(0.99 * len(lat_sorted)))
    p99_ms = lat_sorted[p99_idx]

    return {
        "seed": seed,
        "mode": mode,
        "delivered": len(latencies_ms),
        "delivery_pct": round(delivery_pct, 2),
        "p99_ms": round(p99_ms, 4),
    }

def main():
    prereg_rel = "vault/preregistrations/PREREG_UDP_KERNEL_REAL_OVRP_V2_1_2026_12_07.json"
    prereg_bytes = Path(prereg_rel).read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    engine_sha256 = hashlib.sha256(Path("tools/ovrp_v2_1_verdict_engine.py").read_bytes()).hexdigest()

    chrono = verify_prereg_chronology(prereg_rel)
    regression = run_zero_regression_guard()
    seeds = prereg["seeds"]

    per_seed = []
    ratios = []
    deliveries_phi = []

    for s in seeds:
        r_rival = run_single_udp_storm("aws_decorrelated_jitter", seed=s, n_clients=120)
        r_phi = run_single_udp_storm("phi_inv", seed=s, n_clients=120)
        ratio = r_phi["p99_ms"] / max(r_rival["p99_ms"], 1e-6)
        ratios.append(ratio)
        deliveries_phi.append(r_phi["delivery_pct"])
        per_seed.append({
            "seed": s,
            "phi_p99_ms": r_phi["p99_ms"],
            "rival_p99_ms": r_rival["p99_ms"],
            "p99_ratio_phi_over_rival": round(ratio, 4),
            "phi_delivery_pct": r_phi["delivery_pct"],
            "rival_delivery_pct": r_rival["delivery_pct"],
        })

    # Evaluación mediante el motor separado e inmutable OVRP v2.1
    gate_ratio = evaluate_experiment_v2_1(
        values=ratios,
        threshold=prereg["quantitative_prediction"]["p99_latency_ratio_phi_over_rival_max"],
        direction="less_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=prereg["quantitative_prediction"]["min_independent_seeds_N"],
    )
    gate_delivery = evaluate_experiment_v2_1(
        values=deliveries_phi,
        threshold=prereg["quantitative_prediction"]["packet_delivery_min_pct"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=prereg["quantitative_prediction"]["min_independent_seeds_N"],
    )

    # El veredicto global toma el estado más conservador de ambas métricas preregistradas
    rank = {"REFUTADO": 0, "NO CONCLUYENTE": 1, "CONFIRMADO": 2}
    inv_rank = {0: "REFUTADO", 1: "NO CONCLUYENTE", 2: "CONFIRMADO"}
    overall = inv_rank[min(rank[gate_ratio["verdict"]], rank[gate_delivery["verdict"]])]

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, seeds)
    env_manifest["reproduction_command"] = prereg["reproduction_command"]
    Path("vault/udp_real_storm_env_manifest.json").write_text(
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
        "gate_packet_delivery": gate_delivery,
        "summary_stats": {
            "mean_ratio": round(statistics.mean(ratios), 4),
            "min_ratio": round(min(ratios), 4),
            "max_ratio": round(max(ratios), 4),
            "mean_phi_delivery_pct": round(statistics.mean(deliveries_phi), 2),
            "min_phi_delivery_pct": round(min(deliveries_phi), 2),
        },
        "claim_level_evidence": [
            {
                "claim_id": "UDP_C1_P99_RATIO_VS_AWS_JITTER",
                "statement": "P99 burst latency ratio (phi^-1 / AWS Decorrelated Jitter) across N=10 real macOS UDP seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_ratio["verdict"],
                "range": [gate_ratio["range_min"], gate_ratio["range_max"]],
            },
            {
                "claim_id": "UDP_C2_KERNEL_DELIVERY_FLOOR",
                "statement": "Loopback UDP packet delivery >= 95.0% across all N=10 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_delivery["verdict"],
                "range": [gate_delivery["range_min"], gate_delivery["range_max"]],
            },
        ],
        "per_seed_measurements": per_seed,
    }

    Path("vault/udp_real_storm_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO REAL EN KERNEL MACOS (OVRP v2.1): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    print(f"📊 Ratio P99 (φ⁻¹ / AWS Jitter) [mín..máx]: [{gate_ratio['range_min']} .. {gate_ratio['range_max']}] (umbral < 0.95) -> {gate_ratio['verdict']}")
    print(f"📦 Entrega UDP kernel [mín..máx]: [{gate_delivery['range_min']}% .. {gate_delivery['range_max']}%] (umbral > 95.0%) -> {gate_delivery['verdict']}")
    for row in per_seed:
        print(f"   • Seed {row['seed']}: φ⁻¹ P99={row['phi_p99_ms']} ms | Rival P99={row['rival_p99_ms']} ms | Ratio={row['p99_ratio_phi_over_rival']} | Entrega={row['phi_delivery_pct']}%")

if __name__ == "__main__":
    main()
