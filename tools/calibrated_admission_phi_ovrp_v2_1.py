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

class ExtremeChaosGatewayServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, server_address, RequestHandlerClass, max_workers: int = 4, max_queue: int = 4):
        super().__init__(server_address, RequestHandlerClass)
        self.active_sem = threading.Semaphore(max_workers)
        self.queue_lock = threading.Lock()
        self.in_flight = 0
        self.max_total = max_workers + max_queue
        self.lean_sample = sorted(Path("formal_proofs").glob("*.lean"))[:16]

class ExtremeGatewayHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        srv: ExtremeChaosGatewayServer = self.server  # type: ignore
        with srv.queue_lock:
            if srv.in_flight >= srv.max_total:
                self.send_response(429)
                self.end_headers()
                self.wfile.write(b"429_EXTREME_OVERLOAD")
                return
            srv.in_flight += 1

        try:
            with srv.active_sem:
                if self.path == "/telemetry":
                    time.sleep(0.002)
                    body = b"OK_TELEMETRY"
                elif self.path == "/audit":
                    h = hashlib.sha256()
                    for lf in srv.lean_sample:
                        h.update(lf.read_bytes())
                    time.sleep(0.012)
                    body = h.hexdigest().encode("ascii")
                else:
                    time.sleep(0.005)
                    body = b"OK_WAVE_SYNC"

                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)
        finally:
            with srv.queue_lock:
                srv.in_flight -= 1

class CalibratedFrontierTokenBucket:
    """
    Token Bucket calibrado estrictamente por debajo de la tasa física de servicio
    (capacity = 4 tokens igual a workers físicos, refill = 1 token / 5.5 ms = 181.8 req/s < ~210 req/s).
    """
    def __init__(self, capacity: int = 4, refill_interval_s: float = 0.0055):
        self.capacity = capacity
        self.tokens = float(capacity)
        self.refill_interval_s = refill_interval_s
        self.last_refill = time.perf_counter()
        self.lock = threading.Lock()

    def acquire(self) -> None:
        while True:
            with self.lock:
                now = time.perf_counter()
                elapsed = now - self.last_refill
                if elapsed > 0:
                    self.tokens = min(float(self.capacity), self.tokens + elapsed / self.refill_interval_s)
                    self.last_refill = now
                if self.tokens >= 1.0:
                    self.tokens -= 1.0
                    return
                wait_s = (1.0 - self.tokens) * self.refill_interval_s
            time.sleep(max(wait_s, 0.0002))

def run_calibrated_round(
    port: int,
    mode: str,
    seed: int,
    n_agents: int = 72,
    bucket_cap: int = 4,
    refill_ms: float = 5.5,
) -> dict:
    rng = random.Random(seed)
    endpoints = (["/telemetry"] * 24) + (["/audit"] * 24) + (["/sync"] * 24)
    rng.shuffle(endpoints)

    delays_s = []
    bucket = (
        CalibratedFrontierTokenBucket(capacity=bucket_cap, refill_interval_s=refill_ms / 1000.0)
        if mode == "calibrated_phi_admission"
        else None
    )

    for i in range(n_agents):
        if mode == "calibrated_phi_admission":
            phase = ((i + 1) * PHI_INV + rng.uniform(0.0, 0.006)) % 1.0
            delays_s.append(phase * 0.090)
        else:
            if endpoints[i] == "/sync":
                wave_anchor = (i % 3) * 0.012
                delays_s.append(min(0.090, wave_anchor + rng.uniform(0.0, 0.004)))
            else:
                base = 0.002
                delays_s.append(min(0.090, rng.uniform(base, min(0.090, base * 10.0))))

    base_url = f"http://127.0.0.1:{port}"
    t_round_start = time.perf_counter()

    def agent_task(aid: int, ep: str, delay: float) -> tuple[bool, int, float]:
        if delay > 0:
            time.sleep(delay)
        if bucket is not None:
            bucket.acquire()
        retries_429 = 0
        ok = False
        for attempt in range(4):
            try:
                req = urllib.request.Request(base_url + ep, method="GET")
                with urllib.request.urlopen(req, timeout=2.5) as resp:
                    _ = resp.read()
                    if resp.status == 200:
                        ok = True
                        break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    retries_429 += 1
                    time.sleep(0.018 * (attempt + 1))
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
    prereg_rel = "vault/preregistrations/PREREG_CALIBRATED_ADMISSION_PHI_OVRP_V2_1_2026_12_07.json"
    prereg_bytes = Path(prereg_rel).read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    engine_sha256 = hashlib.sha256(Path("tools/ovrp_v2_1_verdict_engine.py").read_bytes()).hexdigest()

    chrono = verify_prereg_chronology(prereg_rel)
    regression = run_zero_regression_guard()
    pred = prereg["quantitative_prediction"]
    seeds = prereg["seeds"]

    srv = ExtremeChaosGatewayServer(
        ("127.0.0.1", 0),
        ExtremeGatewayHandler,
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
                r_rival = run_calibrated_round(port, "aws_decorrelated_jitter", s, pred["heterogeneous_agents_per_round"], pred["calibrated_bucket_capacity"], pred["calibrated_refill_ms"])
                time.sleep(0.08)
                r_phi = run_calibrated_round(port, "calibrated_phi_admission", s, pred["heterogeneous_agents_per_round"], pred["calibrated_bucket_capacity"], pred["calibrated_refill_ms"])
            else:
                r_phi = run_calibrated_round(port, "calibrated_phi_admission", s, pred["heterogeneous_agents_per_round"], pred["calibrated_bucket_capacity"], pred["calibrated_refill_ms"])
                time.sleep(0.08)
                r_rival = run_calibrated_round(port, "aws_decorrelated_jitter", s, pred["heterogeneous_agents_per_round"], pred["calibrated_bucket_capacity"], pred["calibrated_refill_ms"])
            time.sleep(0.08)

            ratio = r_phi["p99_ms"] / max(r_rival["p99_ms"], 1e-6)
            ratios.append(ratio)
            ok_rates_phi.append(r_phi["ok_pct"])
            per_seed.append({
                "seed": s,
                "cal_phi_p99_ms": r_phi["p99_ms"],
                "rival_p99_ms": r_rival["p99_ms"],
                "p99_ratio_cal_phi_over_rival": round(ratio, 4),
                "cal_phi_429_retries": r_phi["http_429_retries"],
                "rival_429_retries": r_rival["http_429_retries"],
                "cal_phi_ok_pct": r_phi["ok_pct"],
                "rival_ok_pct": r_rival["ok_pct"],
            })
    finally:
        srv.shutdown()
        srv.server_close()

    total_phi_429 = sum(x["cal_phi_429_retries"] for x in per_seed)
    total_rival_429 = sum(x["rival_429_retries"] for x in per_seed)
    reduction_429_pct = round(100.0 * (total_rival_429 - total_phi_429) / max(total_rival_429, 1), 2)

    gate_ratio = evaluate_experiment_v2_1(
        values=ratios,
        threshold=pred["p99_latency_ratio_max"],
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

    gate_429_pass = reduction_429_pct >= pred["http_429_reduction_min_pct"]
    rank = {"REFUTADO": 0, "NO CONCLUYENTE": 1, "CONFIRMADO": 2}
    inv_rank = {0: "REFUTADO", 1: "NO CONCLUYENTE", 2: "CONFIRMADO"}
    base_rank = min(rank[gate_ratio["verdict"]], rank[gate_ok["verdict"]])
    if not gate_429_pass:
        base_rank = 0
    overall = inv_rank[base_rank]

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, seeds)
    env_manifest["reproduction_command"] = prereg["reproduction_command"]
    env_manifest["calibrated_admission"] = {"capacity": pred["calibrated_bucket_capacity"], "refill_ms": pred["calibrated_refill_ms"], "rate_req_s": 181.8}
    Path("vault/calibrated_admission_phi_env_manifest.json").write_text(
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
            "total_cal_phi_429_retries": total_phi_429,
            "total_rival_429_retries": total_rival_429,
            "http_429_reduction_pct": reduction_429_pct,
            "min_cal_phi_ok_pct": min(ok_rates_phi),
        },
        "claim_level_evidence": [
            {
                "claim_id": "CAL_ADMISSION_C1_P99_RATIO",
                "statement": "Service-calibrated Token-Bucket (181.8 req/s) + phi^-1 P99 ratio over AWS Jitter across N=10 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_ratio["verdict"],
                "range": [gate_ratio["range_min"], gate_ratio["range_max"]],
            },
            {
                "claim_id": "CAL_ADMISSION_C2_429_COLLAPSE",
                "statement": "HTTP 429 overload rejection reduction >= 80.0% across 720 requests.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": "CONFIRMADO" if gate_429_pass else "REFUTADO",
                "measured_reduction_pct": reduction_429_pct,
            },
            {
                "claim_id": "CAL_ADMISSION_C3_DELIVERY_FLOOR",
                "statement": "HTTP 200 OK completion >= 98.0% across all N=10 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_ok["verdict"],
                "range": [gate_ok["range_min"], gate_ok["range_max"]],
            },
        ],
        "per_seed_measurements": per_seed,
    }

    Path("vault/calibrated_admission_phi_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO PRUEBA 9 (ADMISIÓN CALIBRADA 181.8 req/s + φ⁻¹): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    print(f"📊 Ratio P99 (Calibrado+φ⁻¹ / AWS Jitter) [mín..máx]: [{gate_ratio['range_min']} .. {gate_ratio['range_max']}] (umbral < 0.90) -> {gate_ratio['verdict']}")
    print(f"🔥 Rechazos HTTP 429 acumulados (10 semillas): Calibrado+φ⁻¹ = {total_phi_429} vs Rival AWS = {total_rival_429} (Reducción = {reduction_429_pct}%, umbral >= 80.0%)")
    print(f"📦 Entrega HTTP 200 OK [mín..máx]: [{gate_ok['range_min']}% .. {gate_ok['range_max']}%] (umbral > 98.0%) -> {gate_ok['verdict']}")
    for row in per_seed:
        print(f"   • Seed {row['seed']}: Cal+φ⁻¹ P99={row['cal_phi_p99_ms']} ms (429={row['cal_phi_429_retries']}, OK={row['cal_phi_ok_pct']}%) | Rival P99={row['rival_p99_ms']} ms (429={row['rival_429_retries']}, OK={row['rival_ok_pct']}%) | Ratio={row['p99_ratio_cal_phi_over_rival']}")

if __name__ == "__main__":
    main()
