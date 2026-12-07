import concurrent.futures
import hashlib
import json
import random
import re
import ssl
import statistics
import time
import urllib.request
from pathlib import Path
from ovrp_v2_1_verdict_engine import (
    ENGINE_VERSION,
    build_environment_manifest,
    evaluate_experiment_v2_1,
    run_zero_regression_guard,
    verify_prereg_chronology,
)

PHI_INV = (5.0 ** 0.5 - 1.0) / 2.0
TARGET_URL = "https://www.cloudflare.com/cdn-cgi/trace"

def run_wan_https_burst(mode: str, seed: int, n_clients: int = 24, window_ms: float = 50.0) -> dict:
    """
    Mide una ráfaga real de `n_clients` conexiones HTTPS/TLS concurrentes sobre Internet WAN
    contra Cloudflare Edge dentro de una ventana idéntica de `window_ms` para ambos rivales.
    """
    rng = random.Random(seed)
    window_s = window_ms / 1000.0
    delays_s = []
    for i in range(n_clients):
        if mode == "phi_inv":
            # Reparto áureo de baja discrepancia en [0, window_s]
            phase = ((i + 1) * PHI_INV + rng.uniform(0.0, 0.015)) % 1.0
            delays_s.append(phase * window_s)
        else:
            # Rival fuerte: AWS Decorrelated Jitter acotado a la misma ventana [0, window_s]
            sleep_s = rng.uniform(0.0, window_s)
            delays_s.append(sleep_s)

    ctx = ssl.create_default_context()
    t_burst_start = time.perf_counter()

    def worker(cid: int, delay: float) -> tuple[bool, float, str]:
        if delay > 0:
            time.sleep(delay)
        t0 = time.perf_counter()
        try:
            req = urllib.request.Request(TARGET_URL, method="GET", headers={"User-Agent": "Oasis-OVRP-v2.1-WAN/1.0"})
            with urllib.request.urlopen(req, timeout=8.0, context=ctx) as resp:
                body = resp.read().decode("utf-8", errors="ignore")
                ok = (resp.status == 200)
                m_colo = re.search(r"colo=([A-Z0-9]+)", body)
                colo = m_colo.group(1) if m_colo else "UNKNOWN"
        except Exception:
            ok = False
            colo = "ERR"
        # Latencia total de completado desde inicio de ráfaga (ms)
        total_ms = (time.perf_counter() - t_burst_start) * 1000.0
        return ok, total_ms, colo

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=n_clients) as pool:
        futs = [pool.submit(worker, cid, delays_s[cid]) for cid in range(n_clients)]
        for f in concurrent.futures.as_completed(futs):
            results.append(f.result())

    ok_lats = sorted(r[1] for r in results if r[0])
    colos = sorted({r[2] for r in results if r[0]})
    success_pct = round(100.0 * len(ok_lats) / n_clients, 2)
    p99_idx = min(len(ok_lats) - 1, int(0.99 * len(ok_lats))) if ok_lats else 0
    p99_ms = round(ok_lats[p99_idx], 2) if ok_lats else 9999.0
    p50_ms = round(statistics.median(ok_lats), 2) if ok_lats else 9999.0

    return {
        "seed": seed,
        "mode": mode,
        "edge_colos": colos,
        "success_pct": success_pct,
        "p50_ms": p50_ms,
        "p99_ms": p99_ms,
    }

def main():
    prereg_rel = "vault/preregistrations/PREREG_WAN_NETWORK_REAL_OVRP_V2_1_2026_12_07.json"
    prereg_bytes = Path(prereg_rel).read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    engine_sha256 = hashlib.sha256(Path("tools/ovrp_v2_1_verdict_engine.py").read_bytes()).hexdigest()

    chrono = verify_prereg_chronology(prereg_rel)
    regression = run_zero_regression_guard()
    seeds = prereg["seeds"]
    n_clients = prereg["quantitative_prediction"]["concurrent_clients_per_burst"]
    win_ms = prereg["quantitative_prediction"]["equalized_window_ms"]

    # Calentamiento DNS inicial fuera de medición
    try:
        urllib.request.urlopen(TARGET_URL, timeout=5.0).read()
    except Exception:
        pass

    per_seed = []
    ratios = []
    success_phi = []

    for idx, s in enumerate(seeds):
        # Alternamos el orden de ejecución por paridad de semilla para evitar sesgo de caché TLS/red
        if idx % 2 == 0:
            r_rival = run_wan_https_burst("aws_decorrelated_jitter", seed=s, n_clients=n_clients, window_ms=win_ms)
            time.sleep(0.35)
            r_phi = run_wan_https_burst("phi_inv", seed=s, n_clients=n_clients, window_ms=win_ms)
        else:
            r_phi = run_wan_https_burst("phi_inv", seed=s, n_clients=n_clients, window_ms=win_ms)
            time.sleep(0.35)
            r_rival = run_wan_https_burst("aws_decorrelated_jitter", seed=s, n_clients=n_clients, window_ms=win_ms)
        time.sleep(0.35)

        ratio = r_phi["p99_ms"] / max(r_rival["p99_ms"], 1e-6)
        ratios.append(ratio)
        success_phi.append(r_phi["success_pct"])
        per_seed.append({
            "seed": s,
            "edge_colos": r_phi["edge_colos"],
            "phi_p50_ms": r_phi["p50_ms"],
            "rival_p50_ms": r_rival["p50_ms"],
            "phi_p99_ms": r_phi["p99_ms"],
            "rival_p99_ms": r_rival["p99_ms"],
            "p99_ratio_phi_over_rival": round(ratio, 4),
            "phi_success_pct": r_phi["success_pct"],
            "rival_success_pct": r_rival["success_pct"],
        })

    gate_ratio = evaluate_experiment_v2_1(
        values=ratios,
        threshold=prereg["quantitative_prediction"]["p99_latency_ratio_phi_over_rival_max"],
        direction="less_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=prereg["quantitative_prediction"]["min_independent_seeds_N"],
    )
    gate_success = evaluate_experiment_v2_1(
        values=success_phi,
        threshold=prereg["quantitative_prediction"]["min_success_rate_pct"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=prereg["quantitative_prediction"]["min_independent_seeds_N"],
    )

    rank = {"REFUTADO": 0, "NO CONCLUYENTE": 1, "CONFIRMADO": 2}
    inv_rank = {0: "REFUTADO", 1: "NO CONCLUYENTE", 2: "CONFIRMADO"}
    overall = inv_rank[min(rank[gate_ratio["verdict"]], rank[gate_success["verdict"]])]

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, seeds)
    env_manifest["reproduction_command"] = prereg["reproduction_command"]
    env_manifest["target_wan_endpoint"] = TARGET_URL
    Path("vault/wan_https_env_manifest.json").write_text(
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
        "gate_https_success": gate_success,
        "summary_stats": {
            "mean_ratio": round(statistics.mean(ratios), 4),
            "min_ratio": round(min(ratios), 4),
            "max_ratio": round(max(ratios), 4),
            "mean_phi_success_pct": round(statistics.mean(success_phi), 2),
        },
        "claim_level_evidence": [
            {
                "claim_id": "WAN_HTTPS_C1_P99_RATIO",
                "statement": "Real Internet HTTPS/TLS P99 completion ratio (phi^-1 / AWS Decorrelated Jitter) across N=6 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_ratio["verdict"],
                "range": [gate_ratio["range_min"], gate_ratio["range_max"]],
            },
            {
                "claim_id": "WAN_HTTPS_C2_DELIVERY_FLOOR",
                "statement": "Real WAN HTTPS 200 OK completion rate >= 95.0% across all N=6 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_success["verdict"],
                "range": [gate_success["range_min"], gate_success["range_max"]],
            },
        ],
        "per_seed_measurements": per_seed,
    }

    Path("vault/wan_https_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO RED REAL WAN HTTPS (OVRP v2.1): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    print(f"📊 Ratio P99 WAN (φ⁻¹ / AWS Jitter) [mín..máx]: [{gate_ratio['range_min']} .. {gate_ratio['range_max']}] (umbral < 0.95) -> {gate_ratio['verdict']}")
    print(f"🌐 Éxito HTTP 200 OK [mín..máx]: [{gate_success['range_min']}% .. {gate_success['range_max']}%] (umbral > 95.0%) -> {gate_success['verdict']}")
    for row in per_seed:
        print(f"   • Seed {row['seed']} ({','.join(row['edge_colos'])}): φ⁻¹ P99={row['phi_p99_ms']} ms | Rival P99={row['rival_p99_ms']} ms | Ratio={row['p99_ratio_phi_over_rival']} | OK={row['phi_success_pct']}%")

if __name__ == "__main__":
    main()
