import hashlib
import json
import os
import re
import socketserver
import statistics
import subprocess
import tempfile
import threading
import time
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

class WanBoundedGateway(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 2048

    def __init__(self, server_address, RequestHandlerClass, max_workers: int, max_queue: int):
        super().__init__(server_address, RequestHandlerClass)
        self.active_sem = threading.Semaphore(max_workers)
        self.queue_lock = threading.Lock()
        self.in_flight = 0
        self.max_total = max_workers + max_queue

class WanGatewayHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        srv: WanBoundedGateway = self.server  # type: ignore
        with srv.queue_lock:
            if srv.in_flight >= srv.max_total:
                self.send_response(429)
                self.end_headers()
                self.wfile.write(b"429_WAN_EDGE_OVERLOAD")
                return
            srv.in_flight += 1

        try:
            with srv.active_sem:
                time.sleep(0.004)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"OK_WAN_200")
        finally:
            with srv.queue_lock:
                srv.in_flight -= 1

def open_public_tunnel(local_port: int) -> tuple[subprocess.Popen, str]:
    proc = subprocess.Popen(
        [
            "ssh",
            "-o", "StrictHostKeyChecking=no",
            "-o", "UserKnownHostsFile=/dev/null",
            "-o", "ServerAliveInterval=15",
            "-R", f"80:127.0.0.1:{local_port}",
            "nokey@localhost.run",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    public_url = ""
    url_re = re.compile(r"https://[a-zA-Z0-9.-]+\.lhr\.life")
    deadline = time.time() + 25.0
    assert proc.stdout is not None

    while time.time() < deadline:
        line = proc.stdout.readline()
        if not line:
            if proc.poll() is not None:
                break
            time.sleep(0.1)
            continue
        m = url_re.search(line)
        if m:
            public_url = m.group(0)
            break

    if not public_url:
        proc.terminate()
        raise RuntimeError("No se pudo obtener URL HTTPS pública desde localhost.run en 25s.")

    # Verificación de alcance externo antes de iniciar la medición
    for _ in range(10):
        try:
            with urllib.request.urlopen(f"{public_url}/work", timeout=5.0) as resp:
                if resp.status == 200:
                    return proc, public_url
        except Exception:
            time.sleep(0.5)

    return proc, public_url

def run_k6_wan_round(target_url: str, mode: str, seed: int, vus: int) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        summary_path = tf.name

    env = os.environ.copy()
    env.update({
        "MODE": mode,
        "SEED": str(seed),
        "VUS": str(vus),
        "WINDOW_S": "0.3500",
        "TARGET_URL": target_url,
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
    prereg_rel = "vault/preregistrations/PREREG_WAN_TUNNEL_500VU_OVRP_V2_1_2026_12_07.json"
    prereg_bytes = Path(prereg_rel).read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    engine_sha256 = hashlib.sha256(Path("tools/ovrp_v2_1_verdict_engine.py").read_bytes()).hexdigest()

    chrono = verify_prereg_chronology(prereg_rel)
    regression = run_zero_regression_guard()
    pred = prereg["quantitative_prediction"]
    seeds = prereg["seeds"]
    vus = pred["concurrent_vus"]

    srv = WanBoundedGateway(
        ("127.0.0.1", 0),
        WanGatewayHandler,
        max_workers=pred["gateway_workers"],
        max_queue=pred["gateway_max_queue"],
    )
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()

    tunnel_proc = None
    per_seed = []
    ratios = []
    ok_rates_phi = []

    try:
        tunnel_proc, public_url = open_public_tunnel(port)
        target_url = f"{public_url}/work"
        print(f"🌐 Túnel HTTPS público activo en Internet: {target_url}")

        for idx, s in enumerate(seeds):
            if idx % 2 == 0:
                r_aws = run_k6_wan_round(target_url, "aws_jitter", s, vus)
                time.sleep(0.35)
                r_phi = run_k6_wan_round(target_url, "phi_inv", s, vus)
            else:
                r_phi = run_k6_wan_round(target_url, "phi_inv", s, vus)
                time.sleep(0.35)
                r_aws = run_k6_wan_round(target_url, "aws_jitter", s, vus)
            time.sleep(0.35)

            ratio = r_phi["p99_ms"] / max(r_aws["p99_ms"], 1e-6)
            ratios.append(ratio)
            ok_rates_phi.append(r_phi["ok_pct"])
            per_seed.append({
                "seed": s,
                "phi_p99_ms": r_phi["p99_ms"],
                "aws_p99_ms": r_aws["p99_ms"],
                "p99_ratio_phi_over_aws": round(ratio, 4),
                "phi_ok_pct": r_phi["ok_pct"],
                "aws_ok_pct": r_aws["ok_pct"],
            })
    finally:
        if tunnel_proc is not None:
            tunnel_proc.terminate()
            try:
                tunnel_proc.wait(timeout=5)
            except Exception:
                tunnel_proc.kill()
        srv.shutdown()
        srv.server_close()

    gate_ratio = evaluate_experiment_v2_1(
        values=ratios,
        threshold=pred["p99_latency_ratio_phi_over_aws_max"],
        direction="less_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_runs_N"],
    )
    gate_ok = evaluate_experiment_v2_1(
        values=ok_rates_phi,
        threshold=pred["min_200_ok_delivery_pct"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["min_independent_runs_N"],
    )

    rank = {"REFUTADO": 0, "NO CONCLUYENTE": 1, "CONFIRMADO": 2}
    inv_rank = {0: "REFUTADO", 1: "NO CONCLUYENTE", 2: "CONFIRMADO"}
    overall = inv_rank[min(rank[gate_ratio["verdict"]], rank[gate_ok["verdict"]])]

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, seeds)
    env_manifest["reproduction_command"] = prereg["reproduction_command"]
    env_manifest["wan_edge_provider"] = "localhost.run public HTTPS reverse tunnel"
    Path("vault/wan_tunnel_500vu_env_manifest.json").write_text(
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
            "mean_phi_ok_pct": round(statistics.mean(ok_rates_phi), 2),
        },
        "per_seed_measurements": per_seed,
    }
    Path("vault/wan_tunnel_500vu_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO PRUEBA 16 (500 VUs SOBRE TÚNEL WAN INTERNET REAL, OVRP v2.1): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    print(f"📊 Ratio P99 WAN Edge (φ⁻¹ / AWS Jitter) [mín..máx]: [{gate_ratio['range_min']} .. {gate_ratio['range_max']}] (umbral < 0.85) -> {gate_ratio['verdict']}")
    print(f"📦 Entrega HTTP 200 OK [mín..máx]: [{gate_ok['range_min']}% .. {gate_ok['range_max']}%] (umbral > 95.0%) -> {gate_ok['verdict']}")
    for row in per_seed:
        print(f"   • Seed {row['seed']}: φ⁻¹ P99={row['phi_p99_ms']} ms (OK={row['phi_ok_pct']}%) | AWS P99={row['aws_p99_ms']} ms (OK={row['aws_ok_pct']}%) | Ratio={row['p99_ratio_phi_over_aws']}")

if __name__ == "__main__":
    main()
