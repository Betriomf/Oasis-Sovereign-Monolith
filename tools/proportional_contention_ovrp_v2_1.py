import hashlib
import json
import os
import socketserver
import statistics
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from ovrp_v2_1_verdict_engine import (
    ENGINE_VERSION,
    build_environment_manifest,
    evaluate_experiment_v2_1,
    run_zero_regression_guard,
    verify_prereg_chronology,
)

class ProportionalBoundedGateway(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 512

    def __init__(self, server_address, RequestHandlerClass, max_workers: int, max_queue: int):
        super().__init__(server_address, RequestHandlerClass)
        self.active_sem = threading.Semaphore(max_workers)
        self.queue_lock = threading.Lock()
        self.in_flight = 0
        self.max_total = max_workers + max_queue

class ProportionalHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        srv: ProportionalBoundedGateway = self.server  # type: ignore
        with srv.queue_lock:
            if srv.in_flight >= srv.max_total:
                self.send_response(429)
                self.end_headers()
                self.wfile.write(b"429_CONTENTION_BUSY")
                return
            srv.in_flight += 1

        try:
            with srv.active_sem:
                # Carga de servicio acotada (6 ms) equivalente a la Prueba 4 (36 agentes)
                time.sleep(0.006)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"OK_PROPORTIONAL_200")
        finally:
            with srv.queue_lock:
                srv.in_flight -= 1

def run_k6_tier_seed(port: int, mode: str, seed: int, vus: int) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        summary_path = tf.name

    # Ventana de dispersión escalada al bloque de trabajo para mantener acoplamiento temporal
    window_s = 0.090
    env = os.environ.copy()
    env.update({
        "MODE": mode,
        "SEED": str(seed),
        "VUS": str(vus),
        "WINDOW_S": f"{window_s:.4f}",
        "TARGET_URL": f"http://127.0.0.1:{port}/work",
    })

    try:
        subprocess.run(
            ["k6", "run", "--quiet", "--summary-export", summary_path, "tools/k6_scale_workload.js"],
            env=env,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        data = json.loads(Path(summary_path).read_text(encoding="utf-8"))
        metrics = data.get("metrics", {})
        iter_dur = metrics.get("iteration_duration", {})
        p99_ms = float(iter_dur.get("p(99)", iter_dur.get("max", 9999.0)))
        http_failed_rate = float(metrics.get("http_req_failed", {}).get("value", 0.0))
        ok_pct = round(max(0.0, (1.0 - http_failed_rate) * 100.0), 2)
        return {
            "p99_ms": round(p99_ms, 2),
            "ok_pct": ok_pct,
        }
    finally:
        if os.path.exists(summary_path):
            os.unlink(summary_path)

def main():
    prereg_rel = "vault/preregistrations/PREREG_PROPORTIONAL_CONTENTION_OVRP_V2_1_2026_12_07.json"
    prereg_bytes = Path(prereg_rel).read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    engine_sha256 = hashlib.sha256(Path("tools/ovrp_v2_1_verdict_engine.py").read_bytes()).hexdigest()

    chrono = verify_prereg_chronology(prereg_rel)
    regression = run_zero_regression_guard()
    pred = prereg["quantitative_prediction"]
    tiers = pred["proportional_tiers"]
    seeds = prereg["seeds"]

    tier_results = []
    tier_verdicts = []
    all_ok_rates = []

    for tier in tiers:
        vus = tier["vus"]
        workers = tier["workers"]
        max_queue = tier["max_queue"]

        srv = ProportionalBoundedGateway(("127.0.0.1", 0), ProportionalHandler, max_workers=workers, max_queue=max_queue)
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()

        per_seed = []
        tier_ratios = []
        try:
            for idx, s in enumerate(seeds):
                if idx % 2 == 0:
                    r_aws = run_k6_tier_seed(port, "aws_jitter", s, vus)
                    time.sleep(0.05)
                    r_phi = run_k6_tier_seed(port, "phi_inv", s, vus)
                else:
                    r_phi = run_k6_tier_seed(port, "phi_inv", s, vus)
                    time.sleep(0.05)
                    r_aws = run_k6_tier_seed(port, "aws_jitter", s, vus)
                time.sleep(0.05)

                ratio = r_phi["p99_ms"] / max(r_aws["p99_ms"], 1e-6)
                tier_ratios.append(ratio)
                all_ok_rates.append(r_phi["ok_pct"])
                per_seed.append({
                    "seed": s,
                    "phi_p99_ms": r_phi["p99_ms"],
                    "aws_p99_ms": r_aws["p99_ms"],
                    "p99_ratio": round(ratio, 4),
                    "phi_ok_pct": r_phi["ok_pct"],
                })
        finally:
            srv.shutdown()
            srv.server_close()

        gate_t = evaluate_experiment_v2_1(
            values=tier_ratios,
            threshold=pred["p99_latency_ratio_max"],
            direction="less_than",
            has_internal_control=True,
            chronological_ok=chrono["chronological_ok"],
            min_runs=pred["min_independent_seeds_N"],
        )
        tier_verdicts.append(gate_t["verdict"])
        tier_results.append({
            "vus": vus,
            "workers": workers,
            "max_queue": max_queue,
            "density_ratio": "9:1",
            "measured_ratio_range": [gate_t["range_min"], gate_t["range_max"]],
            "mean_ratio": round(statistics.mean(tier_ratios), 4),
            "verdict": gate_t["verdict"],
            "seeds": per_seed,
        })

    gate_ok = evaluate_experiment_v2_1(
        values=all_ok_rates,
        threshold=pred["min_200_ok_delivery_pct"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=len(all_ok_rates),
    )

    rank = {"REFUTADO": 0, "NO CONCLUYENTE": 1, "CONFIRMADO": 2}
    inv_rank = {0: "REFUTADO", 1: "NO CONCLUYENTE", 2: "CONFIRMADO"}
    overall = inv_rank[min([rank[v] for v in tier_verdicts] + [rank[gate_ok["verdict"]]])]

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, seeds)
    env_manifest["reproduction_command"] = prereg["reproduction_command"]
    env_manifest["invariant_density"] = "9 VUs per worker"
    Path("vault/proportional_contention_env_manifest.json").write_text(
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
        "gate_200_ok_delivery": gate_ok,
        "proportional_tiers": tier_results,
    }
    Path("vault/proportional_contention_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO PRUEBA 14 (CONTENCIÓN PROPORCIONAL INVARIANTE 9:1, OVRP v2.1): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    print(f"📦 Entrega HTTP 200 OK [mín..máx]: [{gate_ok['range_min']}% .. {gate_ok['range_max']}%] (umbral > 98.0%) -> {gate_ok['verdict']}")
    for tr in tier_results:
        print(f"   • {tr['vus']:2d} VUs / {tr['workers']} workers (q={tr['max_queue']:2d}): Ratio P99 [mín..máx]=[{tr['measured_ratio_range'][0]:.4f} .. {tr['measured_ratio_range'][1]:.4f}] | Media={tr['mean_ratio']:.4f} (umbral < 0.80) -> {tr['verdict']}")

if __name__ == "__main__":
    main()
