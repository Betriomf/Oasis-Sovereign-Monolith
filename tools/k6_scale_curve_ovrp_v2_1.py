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

class ScalableBoundedGateway(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 4096

    def __init__(self, server_address, RequestHandlerClass, max_workers: int, max_queue: int):
        super().__init__(server_address, RequestHandlerClass)
        self.active_sem = threading.Semaphore(max_workers)
        self.queue_lock = threading.Lock()
        self.in_flight = 0
        self.max_total = max_workers + max_queue

class ScalableHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        srv: ScalableBoundedGateway = self.server  # type: ignore
        with srv.queue_lock:
            if srv.in_flight >= srv.max_total:
                self.send_response(429)
                self.end_headers()
                self.wfile.write(b"429_BUSY")
                return
            srv.in_flight += 1

        try:
            with srv.active_sem:
                # Trabajo acotado determinista (~2.5 ms) para sostener hasta 2000 VUs en portátil
                time.sleep(0.0025)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"OK_200")
        finally:
            with srv.queue_lock:
                srv.in_flight -= 1

def run_k6_single(port: int, mode: str, seed: int, vus: int) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        summary_path = tf.name

    window_s = max(0.060, min(0.650, vus * 0.00035))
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
        http_reqs = float(metrics.get("http_reqs", {}).get("count", vus))
        http_failed_rate = float(metrics.get("http_req_failed", {}).get("value", 0.0))
        ok_pct = round(max(0.0, (1.0 - http_failed_rate) * 100.0), 2)
        return {
            "p99_ms": round(p99_ms, 2),
            "ok_pct": ok_pct,
            "total_http_reqs": int(http_reqs),
        }
    finally:
        if os.path.exists(summary_path):
            os.unlink(summary_path)

def main():
    prereg_rel = "vault/preregistrations/PREREG_K6_SCALE_CURVE_OVRP_V2_1_2026_12_07.json"
    prereg_bytes = Path(prereg_rel).read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    engine_sha256 = hashlib.sha256(Path("tools/ovrp_v2_1_verdict_engine.py").read_bytes()).hexdigest()

    chrono = verify_prereg_chronology(prereg_rel)
    regression = run_zero_regression_guard()
    pred = prereg["quantitative_prediction"]
    tiers = pred["scale_tiers_vus"]
    thresholds_by_tier = pred["p99_ratio_max_by_tier"]
    seeds = prereg["seeds"]

    tier_results = []
    all_ok_rates = []
    tier_verdicts = []

    for vus in tiers:
        workers = max(2, vus // 8)
        queue_cap = max(2, vus // 4)
        srv = ScalableBoundedGateway(("127.0.0.1", 0), ScalableHandler, max_workers=workers, max_queue=queue_cap)
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()

        per_seed_tier = []
        tier_ratios = []
        try:
            for idx, s in enumerate(seeds):
                if idx % 2 == 0:
                    r_aws = run_k6_single(port, "aws_jitter", s, vus)
                    time.sleep(0.05)
                    r_phi = run_k6_single(port, "phi_inv", s, vus)
                else:
                    r_phi = run_k6_single(port, "phi_inv", s, vus)
                    time.sleep(0.05)
                    r_aws = run_k6_single(port, "aws_jitter", s, vus)
                time.sleep(0.05)

                ratio = r_phi["p99_ms"] / max(r_aws["p99_ms"], 1e-6)
                tier_ratios.append(ratio)
                all_ok_rates.append(r_phi["ok_pct"])
                per_seed_tier.append({
                    "seed": s,
                    "phi_p99_ms": r_phi["p99_ms"],
                    "aws_p99_ms": r_aws["p99_ms"],
                    "p99_ratio": round(ratio, 4),
                    "phi_reqs": r_phi["total_http_reqs"],
                    "aws_reqs": r_aws["total_http_reqs"],
                })
        finally:
            srv.shutdown()
            srv.server_close()

        tier_thresh = float(thresholds_by_tier[str(vus)])
        gate_t = evaluate_experiment_v2_1(
            values=tier_ratios,
            threshold=tier_thresh,
            direction="less_than",
            has_internal_control=True,
            chronological_ok=chrono["chronological_ok"],
            min_runs=len(seeds),
        )
        tier_verdicts.append(gate_t["verdict"])
        tier_results.append({
            "vus": vus,
            "workers": workers,
            "max_queue": queue_cap,
            "prereg_ratio_threshold": tier_thresh,
            "measured_ratio_range": [gate_t["range_min"], gate_t["range_max"]],
            "mean_ratio": round(statistics.mean(tier_ratios), 4),
            "verdict": gate_t["verdict"],
            "seeds": per_seed_tier,
        })

    rank = {"REFUTADO": 0, "NO CONCLUYENTE": 1, "CONFIRMADO": 2}
    inv_rank = {0: "REFUTADO", 1: "NO CONCLUYENTE", 2: "CONFIRMADO"}
    overall = inv_rank[min(rank[v] for v in tier_verdicts)]

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, seeds)
    env_manifest["reproduction_command"] = prereg["reproduction_command"]
    env_manifest["generator"] = "k6 (Go compiled load generator)"
    Path("vault/k6_scale_curve_env_manifest.json").write_text(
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
        "tier_curve": tier_results,
    }
    Path("vault/k6_scale_curve_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO PRUEBA 12 (CURVA DE ESCALADO k6 [4..2000 VUs], OVRP v2.1): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    for tr in tier_results:
        print(f"   • {tr['vus']:4d} VUs (workers={tr['workers']:3d}, q={tr['max_queue']:3d}): Ratio P99 [mín..máx]=[{tr['measured_ratio_range'][0]:.4f} .. {tr['measured_ratio_range'][1]:.4f}] | Media={tr['mean_ratio']:.4f} | Umbral < {tr['prereg_ratio_threshold']:.2f} -> {tr['verdict']}")

if __name__ == "__main__":
    main()
