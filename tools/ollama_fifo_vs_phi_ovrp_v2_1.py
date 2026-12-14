"""
OVRP v2.1 Experiment 17: Local Ollama (oasis-flash:0.5b) Train/Test Benchmark
Compares 3 arms under 12-agent concurrent bursts on Intel Core i5-8210Y (8 GB RAM):
  1. raw_unthrottled: 12 concurrent requests directly to Ollama
  2. fifo_only: Strict FIFO semaphore (max_concurrent=2 physical cores)
  3. hybrid_fifo_phi: FIFO semaphore (2) + C99 oasis-golden-pace admission & W-coupled phi^-1 pacing
"""
import concurrent.futures
import hashlib
import json
import math
import statistics
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "packages" / "oasis-golden-pace" / "src"))

from ovrp_v2_1_verdict_engine import (
    ENGINE_VERSION,
    build_environment_manifest,
    evaluate_experiment_v2_1,
    run_zero_regression_guard,
    verify_prereg_chronology,
)
from oasis_golden_pace import GoldenPacer

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL_NAME = "oasis-flash:0.5b"

PROMPTS_TRAIN = [
    "Summarize OVRP pre-registration in one short sentence.",
    "Define low-discrepancy sequence in ten words.",
    "State why finite queues suffer tail latency spikes.",
]

PROMPTS_TEST = [
    "Explain why bounded concurrency prevents CPU thrashing on dual-core laptops.",
    "Give one sentence on cryptographic timestamping for reproducible benchmarks.",
    "Describe fixed-point token bucket admission control briefly.",
    "Why does pacing arrivals reduce P99 queueing delay?",
    "Summarize golden-ratio Weyl phase spacing in twelve words.",
]


def query_ollama(prompt: str, timeout_s: float = 25.0) -> tuple[bool, float]:
    payload = json.dumps({
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "keep_alive": "10m",
        "options": {"num_predict": 16, "temperature": 0, "num_ctx": 512},
    }).encode("utf-8")
    req = urllib.request.Request(
        OLLAMA_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            ok = (resp.status == 200) and bool(body.get("response"))
            return ok, (time.perf_counter() - t0) * 1000.0
    except Exception:
        return False, (time.perf_counter() - t0) * 1000.0


def p99_ms(samples: list[float]) -> float:
    if not samples:
        return 99999.0
    s = sorted(samples)
    idx = min(len(s) - 1, math.ceil(0.99 * len(s)) - 1)
    return s[idx]


def run_burst(arm: str, seed: int, n_agents: int, max_workers: int, prompts: list[str], pacer: GoldenPacer | None, window_ms: float) -> dict:
    sem = threading.Semaphore(max_workers) if arm in ("fifo_only", "hybrid_fifo_phi") else None
    latencies = []
    ok_count = 0
    lock = threading.Lock()
    t_wall0 = time.perf_counter()

    def worker(agent_idx: int):
        nonlocal ok_count
        prompt = prompts[(seed + agent_idx) % len(prompts)]
        if arm == "hybrid_fifo_phi" and pacer is not None:
            while True:
                dec = pacer.pace(window_ms=window_ms, sleep=True)
                if dec["admitted"]:
                    break
                time.sleep(0.015)

        if sem is not None:
            with sem:
                ok, dt_ms = query_ollama(prompt)
        else:
            ok, dt_ms = query_ollama(prompt)

        with lock:
            latencies.append(dt_ms)
            if ok:
                ok_count += 1

    with concurrent.futures.ThreadPoolExecutor(max_workers=n_agents) as pool:
        futs = [pool.submit(worker, i) for i in range(n_agents)]
        concurrent.futures.wait(futs)

    wall_s = max(time.perf_counter() - t_wall0, 1e-6)
    ok_pct = 100.0 * ok_count / n_agents
    cpm = (ok_count / wall_s) * 60.0
    return {
        "p99_ms": round(p99_ms(latencies), 2),
        "mean_ms": round(statistics.mean(latencies), 2),
        "ok_pct": round(ok_pct, 2),
        "completions_per_min": round(cpm, 2),
    }


def main():
    prereg_path = ROOT / "vault" / "preregistrations" / "PREREG_OLLAMA_FIFO_VS_PHI_OVRP_V2_1_2026_12_09.json"
    prereg_bytes = prereg_path.read_bytes()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()

    engine_path = ROOT / "tools" / "ovrp_v2_1_verdict_engine.py"
    engine_sha256 = hashlib.sha256(engine_path.read_bytes()).hexdigest()

    chrono = verify_prereg_chronology("PREREG_OLLAMA_FIFO_VS_PHI_OVRP_V2_1_2026_12_09.json")
    regression = run_zero_regression_guard()

    pred = prereg["quantitative_prediction"]
    n_agents = pred["concurrent_agents"]
    max_workers = pred["max_concurrent_workers"]
    train_seeds = pred["calibration_train_seeds"]
    test_seeds = prereg["seeds"]

    # Warmup model in RAM
    ok_warm, _ = query_ollama("Warmup.", timeout_s=60.0)
    if not ok_warm:
        raise RuntimeError(f"Ollama model '{MODEL_NAME}' is not responding at {OLLAMA_URL}")

    # Phase 1: Train calibration (3 seeds)
    train_means = []
    for s in train_seeds:
        res_tr = run_burst("fifo_only", s, n_agents, max_workers, PROMPTS_TRAIN, None, 0.0)
        train_means.append(res_tr["mean_ms"])
    tau_train_ms = statistics.mean(train_means)
    coupled_window_ms = round(0.35 * tau_train_ms, 2)
    calibrated_rate = max(1, int(round(1000.0 / max(tau_train_ms / max_workers, 50.0))))
    print(f"🔧 Calibración Train (3 semillas): tau_medio={tau_train_ms:.1f} ms -> W_acoplada={coupled_window_ms:.1f} ms | rate={calibrated_rate} req/s")

    # Phase 2: Held-out Test evaluation (5 seeds)
    per_seed = []
    p99_ratios_hybrid_fifo = []
    tput_ratios_hybrid_raw = []
    ok_rates_hybrid = []

    for idx, s in enumerate(test_seeds):
        pacer = GoldenPacer(rate_per_sec=calibrated_rate, burst_cap=max_workers * 2, seed=s)
        order = ["raw_unthrottled", "fifo_only", "hybrid_fifo_phi"] if idx % 2 == 0 else ["hybrid_fifo_phi", "fifo_only", "raw_unthrottled"]
        arm_res = {}
        for arm in order:
            arm_res[arm] = run_burst(arm, s, n_agents, max_workers, PROMPTS_TEST, pacer, coupled_window_ms)
            time.sleep(0.25)

        r_p99 = arm_res["hybrid_fifo_phi"]["p99_ms"] / max(arm_res["fifo_only"]["p99_ms"], 1e-6)
        r_tput = arm_res["hybrid_fifo_phi"]["completions_per_min"] / max(arm_res["raw_unthrottled"]["completions_per_min"], 1e-6)

        p99_ratios_hybrid_fifo.append(r_p99)
        tput_ratios_hybrid_raw.append(r_tput)
        ok_rates_hybrid.append(arm_res["hybrid_fifo_phi"]["ok_pct"])

        per_seed.append({
            "seed": s,
            "raw_p99_ms": arm_res["raw_unthrottled"]["p99_ms"],
            "raw_cpm": arm_res["raw_unthrottled"]["completions_per_min"],
            "raw_ok_pct": arm_res["raw_unthrottled"]["ok_pct"],
            "fifo_p99_ms": arm_res["fifo_only"]["p99_ms"],
            "fifo_cpm": arm_res["fifo_only"]["completions_per_min"],
            "fifo_ok_pct": arm_res["fifo_only"]["ok_pct"],
            "hybrid_p99_ms": arm_res["hybrid_fifo_phi"]["p99_ms"],
            "hybrid_cpm": arm_res["hybrid_fifo_phi"]["completions_per_min"],
            "hybrid_ok_pct": arm_res["hybrid_fifo_phi"]["ok_pct"],
            "p99_ratio_hybrid_over_fifo": round(r_p99, 4),
            "throughput_ratio_hybrid_over_raw": round(r_tput, 4),
        })

    gate_p99 = evaluate_experiment_v2_1(
        values=p99_ratios_hybrid_fifo,
        threshold=pred["p99_ratio_hybrid_over_fifo_max"],
        direction="less_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["evaluation_test_seeds_N"],
    )
    gate_tput = evaluate_experiment_v2_1(
        values=tput_ratios_hybrid_raw,
        threshold=pred["throughput_ratio_hybrid_over_raw_min"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["evaluation_test_seeds_N"],
    )
    gate_ok = evaluate_experiment_v2_1(
        values=ok_rates_hybrid,
        threshold=pred["min_200_ok_delivery_pct"],
        direction="greater_than",
        has_internal_control=True,
        chronological_ok=chrono["chronological_ok"],
        min_runs=pred["evaluation_test_seeds_N"],
    )

    rank = {"REFUTADO": 0, "NO CONCLUYENTE": 1, "CONFIRMADO": 2}
    inv_rank = {0: "REFUTADO", 1: "NO CONCLUYENTE", 2: "CONFIRMADO"}
    overall = inv_rank[min(rank[gate_p99["verdict"]], rank[gate_tput["verdict"]], rank[gate_ok["verdict"]])]

    env_manifest = build_environment_manifest(prereg_sha256, engine_sha256, test_seeds)
    env_manifest["model"] = MODEL_NAME
    env_manifest["coupled_window_ms"] = coupled_window_ms
    env_manifest["calibrated_rate_req_s"] = calibrated_rate
    Path("vault/ollama_fifo_vs_phi_env_manifest.json").write_text(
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
        "calibration": {
            "tau_train_ms": round(tau_train_ms, 2),
            "coupled_window_ms": coupled_window_ms,
            "calibrated_rate_req_s": calibrated_rate,
        },
        "gate_p99_hybrid_over_fifo": gate_p99,
        "gate_throughput_hybrid_over_raw": gate_tput,
        "gate_200_ok_delivery": gate_ok,
        "per_seed_measurements": per_seed,
    }
    Path("vault/ollama_fifo_vs_phi_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO PRUEBA 17 (OLLAMA '{MODEL_NAME}' TRAIN/TEST, OVRP v2.1): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    print(f"📊 Ratio P99 (Híbrido FIFO+φ⁻¹ / Solo FIFO) [mín..máx]: [{gate_p99['range_min']} .. {gate_p99['range_max']}] (umbral < 0.90) -> {gate_p99['verdict']}")
    print(f"⚡ Ratio Throughput (Híbrido / Sin control) [mín..máx]: [{gate_tput['range_min']}x .. {gate_tput['range_max']}x] (umbral > 1.10x) -> {gate_tput['verdict']}")
    print(f"📦 Entrega HTTP 200 OK [mín..máx]: [{gate_ok['range_min']}% .. {gate_ok['range_max']}%] -> {gate_ok['verdict']}")
    for row in per_seed:
        print(f"   • Test Seed {row['seed']}: Raw={row['raw_p99_ms']} ms ({row['raw_cpm']} resp/m) | FIFO={row['fifo_p99_ms']} ms ({row['fifo_cpm']} resp/m) | Híbrido={row['hybrid_p99_ms']} ms ({row['hybrid_cpm']} resp/m) | P99_H/F={row['p99_ratio_hybrid_over_fifo']} | Tput_H/R={row['throughput_ratio_hybrid_over_raw']}x")


if __name__ == "__main__":
    main()
