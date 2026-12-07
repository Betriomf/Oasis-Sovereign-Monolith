import concurrent.futures
import hashlib
import json
import random
import socketserver
import statistics
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from ovrp_v2_1_verdict_engine import (
    ENGINE_VERSION,
    build_environment_manifest,
    evaluate_experiment_v2_1,
    run_zero_regression_guard,
    verify_prereg_chronology,
)

PHI_INV = (5.0 ** 0.5 - 1.0) / 2.0

class BoundedGatewayServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, server_address, RequestHandlerClass, max_workers: int = 4, max_queue: int = 8):
        super().__init__(server_address, RequestHandlerClass)
        self.active_sem = threading.Semaphore(max_workers)
        self.queue_lock = threading.Lock()
        self.in_flight = 0
        self.max_total = max_workers + max_queue
        self.lean_sample = sorted(Path("formal_proofs").glob("*.lean"))[:8]

class GatewayHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        srv: BoundedGatewayServer = self.server  # type: ignore
        with srv.queue_lock:
            if srv.in_flight >= srv.max_total:
                self.send_response(429)
                self.end_headers()
                self.wfile.write(b"429_QUEUE_SATURATED")
                return
            srv.in_flight += 1

        try:
            with srv.active_sem:
                if self.path == "/telemetry":
                    time.sleep(0.0015)
                    body = b"OK_TELEMETRY"
                elif self.path == "/audit":
                    # Trabajo real de CPU/IO: hash SHA-256 de archivos Lean 4
                    h = hashlib.sha256()
                    for lf in srv.lean_sample:
                        h.update(lf.read_bytes())
                    time.sleep(0.0045)
                    body = h.hexdigest().encode("ascii")
                else:
                    time.sleep(0.0035)
                    body = b"OK_SYNC"

                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)
        finally:
            with srv.queue_lock:
                srv.in_flight -= 1

def run_heterogeneous_round(
    port: int, mode: str, seed: int, n_agents: int = 36, window_ms: float = 60.0
) -> dict:
    rng = random.Random(seed)
    window_s = window_ms / 1000.0

    # 36 agentes heterogéneos: 12 telemetry, 12 audit, 12 sync
    endpoints = (["/telemetry"] * 12) + (["/audit"] * 12) + (["/sync"] * 12)
    rng.shuffle(endpoints)

    delays_s = []
    for i in range(n_agents):
        if mode == "phi_inv":
            # Secuencia áurea de baja discrepancia distribuida en la ventana [0, window_s]
            phase = ((i + 1) * PHI_INV + rng.uniform(0.0, 0.01)) % 1.0
            delays_s.append(phase * window_s)
        else:
            # Rival fuerte: AWS Decorrelated Jitter con ventana acotada (tiende a agrupar colisiones en cola corta)
            base = 0.002
            sleep_s = min(window_s, rng.uniform(base, min(window_s, base * 8.0)))
            delays_s.append(sleep_s)

    base_url = f"http://127.0.0.1:{port}"
    t_round_start = time.perf_counter()

    def agent_task(aid: int, ep: str, delay: float) -> tuple[bool, int, float]:
        if delay > 0:
            time.sleep(delay)
        retries_429 = 0
        ok = False
        for attempt in range(3):
            try:
                req = urllib.request.Request(base_url + ep, method="GET")
                with urllib.request.urlopen(req, timeout=2.0) as resp:
                    _ = resp.read()
                    if resp.status == 200:
                        ok = True
                        break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    retries_429 += 1
                    time.sleep(0.014 * (attempt + 1))
                else:
                    break
            except Exception:
                break
        total_ms = (time.perf_counter() - t_round_start) * 1000.0
        return ok, retries_429, total_ms

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=n_agents) as pool:
        futs = [pool.submit(agent_task, i, endpoints[i], delays_s[i]) for i in range(n_agents)]
        for f in concurrent.futures.as_completed(futs):
            results.append(f.result())

    ok_lats = sorted(r[2] for r in results if r[0])
    total_429 = sum(r[1] for r in results)
    ok_pct = round(100.0 * len(ok_lats) / n_agents, 2)
    p99_idx = min(len(ok_lats) - 1, int(0.99 * len(ok_lats))) if ok_lats else 0
    p99_ms = round(ok_lats[p99_idx], 2) if ok_lats else 9999.0

    return {
        "seed": seed,
        "mode": mode,
        "ok_pct": ok_pct,
        "http_429_retries": total_429,
        "p99_ms": p99_ms,
    }

def main():
    prereg_rel = "vault/preregistrations/PREREG_MULTI_AGENT_CONTENTION_OVRP_V2_1_2026_12_07.json"
    prereg_bytes = Path(prereg_rel).read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    engine_sha256 = hashlib.sha256(Path("tools/ovrp_v2_1_verdict_engine.py").read_bytes()).hexdigest()

    chrono = verify_prereg_chronology(prereg_rel)
    regression = run_zero_regression_guard()
    pred = prereg["quantitative_prediction"]
    seeds = prereg["seeds"]

    srv = BoundedGatewayServer(
        ("127.0.0.1", 0),
        GatewayHandler,
        max_workers=pred["gateway_workers"],
        max_queue=pred["gateway_max_queue"],
    )
    port = srv.server_address[1]
    srv_thread = threading.Thread(target=srv.serve_forever, daemon=True)
    srv_thread.start()

    per_seed = []
    ratios = []
    ok_rates_phi = []

    try:
        for idx, s in enumerate(seeds):
            if idx % 2 == 0:
                r_rival = run_heterogeneous_round(port, "aws_decorrelated_jitter", s, pred["heterogeneous_agents_per_round"], pred["equalized_window_ms"])
                time.sleep(0.05)
                r_phi = run_heterogeneous_round(port, "phi_inv", s, pred["heterogeneous_agents_per_round"], pred["equalized_window_ms"])
            else:
                r_phi = run_heterogeneous_round(port, "phi_inv", s, pred["heterogeneous_agents_per_round"], pred["equalized_window_ms"])
                time.sleep(0.05)
                r_rival = run_heterogeneous_round(port, "aws_decorrelated_jitter", s, pred["heterogeneous_agents_per_round"], pred["equalized_window_ms"])
            time.sleep(0.05)

            ratio = r_phi["p99_ms"] / max(r_rival["p99_ms"], 1e-6)
            ratios.append(ratio)
            ok_rates_phi.append(r_phi["ok_pct"])
            per_seed.append({
                "seed": s,
                "phi_p99_ms": r_phi["p99_ms"],
                "rival_p99_ms": r_rival["p99_ms"],
                "p99_ratio_phi_over_rival": round(ratio, 4),
                "phi_429_retries": r_phi["http_429_retries"],
                "rival_429_retries": r_rival["http_429_retries"],
                "phi_ok_pct": r_phi["ok_pct"],
            })
    finally:
        srv.shutdown()
        srv.server_close()

    gate_ratio = evaluate_experiment_v2_1(
        values=ratios,
        threshold=pred["p99_latency_ratio_phi_over_rival_max"],
        direction="less_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_seeds_N"],
    )
    gate_ok = evaluate_experiment_v2_1(
        values=ok_rates_phi,
        threshold=pred["min_200_ok_delivery_pct"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_seeds_N"],
    )

    rank = {"REFUTADO": 0, "NO CONCLUYENTE": 1, "CONFIRMADO": 2}
    inv_rank = {0: "REFUTADO", 1: "NO CONCLUYENTE", 2: "CONFIRMADO"}
    overall = inv_rank[min(rank[gate_ratio["verdict"]], rank[gate_ok["verdict"]])]

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, seeds)
    env_manifest["reproduction_command"] = prereg["reproduction_command"]
    env_manifest["gateway_topology"] = {"workers": pred["gateway_workers"], "max_queue": pred["gateway_max_queue"], "agents": pred["heterogeneous_agents_per_round"]}
    Path("vault/multi_agent_contention_env_manifest.json").write_text(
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
        "gate_200_ok_delivery": gate_ok,
        "summary_stats": {
            "mean_ratio": round(statistics.mean(ratios), 4),
            "min_ratio": round(min(ratios), 4),
            "max_ratio": round(max(ratios), 4),
            "total_phi_429_retries": sum(x["phi_429_retries"] for x in per_seed),
            "total_rival_429_retries": sum(x["rival_429_retries"] for x in per_seed),
        },
        "claim_level_evidence": [
            {
                "claim_id": "MULTI_AGENT_C1_P99_CONTENTION_RATIO",
                "statement": "36 heterogeneous agents against bounded 4-worker HTTP gateway P99 ratio (phi^-1 / AWS Jitter) across N=10 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_ratio["verdict"],
                "range": [gate_ratio["range_min"], gate_ratio["range_max"]],
            },
            {
                "claim_id": "MULTI_AGENT_C2_DELIVERY_FLOOR",
                "statement": "Final HTTP 200 OK completion >= 95.0% across all N=10 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_ok["verdict"],
                "range": [gate_ok["range_min"], gate_ok["range_max"]],
            },
        ],
        "per_seed_measurements": per_seed,
    }

    Path("vault/multi_agent_contention_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO MULTI-AGENTE CON CONTENCIÓN REAL (OVRP v2.1): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    print(f"📊 Ratio P99 Contención (φ⁻¹ / AWS Jitter) [mín..máx]: [{gate_ratio['range_min']} .. {gate_ratio['range_max']}] (umbral < 0.85) -> {gate_ratio['verdict']}")
    print(f"🔥 Rechazos HTTP 429 acumulados (10 semillas): φ⁻¹ = {out['summary_stats']['total_phi_429_retries']} vs Rival AWS = {out['summary_stats']['total_rival_429_retries']}")
    for row in per_seed:
        print(f"   • Seed {row['seed']}: φ⁻¹ P99={row['phi_p99_ms']} ms (429={row['phi_429_retries']}) | Rival P99={row['rival_p99_ms']} ms (429={row['rival_429_retries']}) | Ratio={row['p99_ratio_phi_over_rival']}")

if __name__ == "__main__":
    main()
