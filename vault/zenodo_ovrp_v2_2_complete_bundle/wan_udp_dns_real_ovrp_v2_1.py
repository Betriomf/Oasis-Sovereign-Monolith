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
    """Construye una consulta DNS UDP estándar (A record para one.one.one.one)."""
    header = (
        tx_id.to_bytes(2, "big")
        + b"\x01\x00"  # Standard query, recursion desired
        + b"\x00\x01"  # QDCOUNT = 1
        + b"\x00\x00\x00\x00\x00\x00"
    )
    qname = b"\x03one\x03one\x03one\x03one\x00"
    qtype_qclass = b"\x00\x01\x00\x01"  # Type A, Class IN
    return header + qname + qtype_qclass

def run_wan_udp_dns_burst(mode: str, seed: int, n_clients: int = 24, window_ms: float = 40.0) -> dict:
    """
    Envía `n_clients` datagramas UDP DNS reales a 1.1.1.1:53 sobre Internet WAN
    dentro de una ventana idéntica de `window_ms` y mide la latencia P99 de completado.
    """
    rng = random.Random(seed)
    window_s = window_ms / 1000.0
    delays_s = []
    for i in range(n_clients):
        if mode == "phi_inv":
            phase = ((i + 1) * PHI_INV + rng.uniform(0.0, 0.015)) % 1.0
            delays_s.append(phase * window_s)
        else:
            delays_s.append(rng.uniform(0.0, window_s))

    t_burst_start = time.perf_counter()

    def worker(cid: int, delay: float) -> tuple[bool, float]:
        if delay > 0:
            time.sleep(delay)
        tx_id = ((seed * 31 + cid) & 0xFFFF) or 1
        pkt = build_dns_query(tx_id)
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(2.0)
        ok = False
        try:
            sock.sendto(pkt, DNS_TARGET)
            resp, _addr = sock.recvfrom(512)
            ok = (len(resp) >= 12 and int.from_bytes(resp[:2], "big") == tx_id)
        except Exception:
            ok = False
        finally:
            sock.close()
        total_ms = (time.perf_counter() - t_burst_start) * 1000.0
        return ok, total_ms

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=n_clients) as pool:
        futs = [pool.submit(worker, cid, delays_s[cid]) for cid in range(n_clients)]
        for f in concurrent.futures.as_completed(futs):
            results.append(f.result())

    ok_lats = sorted(r[1] for r in results if r[0])
    resp_pct = round(100.0 * len(ok_lats) / n_clients, 2)
    p99_idx = min(len(ok_lats) - 1, int(0.99 * len(ok_lats))) if ok_lats else 0
    p99_ms = round(ok_lats[p99_idx], 2) if ok_lats else 9999.0
    p50_ms = round(statistics.median(ok_lats), 2) if ok_lats else 9999.0

    return {
        "seed": seed,
        "mode": mode,
        "response_pct": resp_pct,
        "p50_ms": p50_ms,
        "p99_ms": p99_ms,
    }

def main():
    prereg_rel = "vault/preregistrations/PREREG_WAN_UDP_DNS_REAL_OVRP_V2_1_2026_12_07.json"
    prereg_bytes = Path(prereg_rel).read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    engine_sha256 = hashlib.sha256(Path("tools/ovrp_v2_1_verdict_engine.py").read_bytes()).hexdigest()

    chrono = verify_prereg_chronology(prereg_rel)
    regression = run_zero_regression_guard()
    seeds = prereg["seeds"]
    n_clients = prereg["quantitative_prediction"]["concurrent_clients_per_burst"]
    win_ms = prereg["quantitative_prediction"]["equalized_window_ms"]

    per_seed = []
    ratios = []
    resp_phi = []

    for idx, s in enumerate(seeds):
        if idx % 2 == 0:
            r_rival = run_wan_udp_dns_burst("aws_decorrelated_jitter", seed=s, n_clients=n_clients, window_ms=win_ms)
            time.sleep(0.25)
            r_phi = run_wan_udp_dns_burst("phi_inv", seed=s, n_clients=n_clients, window_ms=win_ms)
        else:
            r_phi = run_wan_udp_dns_burst("phi_inv", seed=s, n_clients=n_clients, window_ms=win_ms)
            time.sleep(0.25)
            r_rival = run_wan_udp_dns_burst("aws_decorrelated_jitter", seed=s, n_clients=n_clients, window_ms=win_ms)
        time.sleep(0.25)

        ratio = r_phi["p99_ms"] / max(r_rival["p99_ms"], 1e-6)
        ratios.append(ratio)
        resp_phi.append(r_phi["response_pct"])
        per_seed.append({
            "seed": s,
            "phi_p50_ms": r_phi["p50_ms"],
            "rival_p50_ms": r_rival["p50_ms"],
            "phi_p99_ms": r_phi["p99_ms"],
            "rival_p99_ms": r_rival["p99_ms"],
            "p99_ratio_phi_over_rival": round(ratio, 4),
            "phi_response_pct": r_phi["response_pct"],
            "rival_response_pct": r_rival["response_pct"],
        })

    gate_ratio = evaluate_experiment_v2_1(
        values=ratios,
        threshold=prereg["quantitative_prediction"]["p99_latency_ratio_phi_over_rival_max"],
        direction="less_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=prereg["quantitative_prediction"]["min_independent_seeds_N"],
    )
    gate_resp = evaluate_experiment_v2_1(
        values=resp_phi,
        threshold=prereg["quantitative_prediction"]["min_udp_response_rate_pct"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=prereg["quantitative_prediction"]["min_independent_seeds_N"],
    )

    rank = {"REFUTADO": 0, "NO CONCLUYENTE": 1, "CONFIRMADO": 2}
    inv_rank = {0: "REFUTADO", 1: "NO CONCLUYENTE", 2: "CONFIRMADO"}
    overall = inv_rank[min(rank[gate_ratio["verdict"]], rank[gate_resp["verdict"]])]

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, seeds)
    env_manifest["reproduction_command"] = prereg["reproduction_command"]
    env_manifest["target_dns_anycast"] = "1.1.1.1:53"
    Path("vault/wan_udp_dns_env_manifest.json").write_text(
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
        "gate_udp_response": gate_resp,
        "summary_stats": {
            "mean_ratio": round(statistics.mean(ratios), 4),
            "min_ratio": round(min(ratios), 4),
            "max_ratio": round(max(ratios), 4),
            "mean_phi_response_pct": round(statistics.mean(resp_phi), 2),
        },
        "claim_level_evidence": [
            {
                "claim_id": "WAN_UDP_DNS_C1_P99_RATIO",
                "statement": "Raw Internet UDP DNS Anycast (1.1.1.1:53) P99 ratio (phi^-1 / AWS Jitter) across N=6 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_ratio["verdict"],
                "range": [gate_ratio["range_min"], gate_ratio["range_max"]],
            },
            {
                "claim_id": "WAN_UDP_DNS_C2_RESPONSE_FLOOR",
                "statement": "Raw WAN UDP DNS response rate >= 95.0% across all N=6 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_resp["verdict"],
                "range": [gate_resp["range_min"], gate_resp["range_max"]],
            },
        ],
        "per_seed_measurements": per_seed,
    }

    Path("vault/wan_udp_dns_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO RED REAL WAN UDP DNS (OVRP v2.1): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    print(f"📊 Ratio P99 WAN UDP (φ⁻¹ / AWS Jitter) [mín..máx]: [{gate_ratio['range_min']} .. {gate_ratio['range_max']}] (umbral < 0.95) -> {gate_ratio['verdict']}")
    print(f"📡 Respuesta UDP 1.1.1.1:53 [mín..máx]: [{gate_resp['range_min']}% .. {gate_resp['range_max']}%] (umbral > 95.0%) -> {gate_resp['verdict']}")
    for row in per_seed:
        print(f"   • Seed {row['seed']}: φ⁻¹ P99={row['phi_p99_ms']} ms | Rival P99={row['rival_p99_ms']} ms | Ratio={row['p99_ratio_phi_over_rival']} | Resp={row['phi_response_pct']}%")

if __name__ == "__main__":
    main()
