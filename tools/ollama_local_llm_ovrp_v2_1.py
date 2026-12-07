import concurrent.futures
import hashlib
import json
import random
import statistics
import subprocess
import time
import urllib.error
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
OLLAMA_BASE = "http://127.0.0.1:11434"

def ensure_ollama_and_pick_model() -> tuple[str, subprocess.Popen | None]:
    started_proc = None
    try:
        with urllib.request.urlopen(f"{OLLAMA_BASE}/api/tags", timeout=2.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        started_proc = subprocess.Popen(
            ["ollama", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        data = {"models": []}
        for _ in range(30):
            time.sleep(0.5)
            try:
                with urllib.request.urlopen(f"{OLLAMA_BASE}/api/tags", timeout=2.0) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    break
            except Exception:
                continue

    models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
    if not models:
        raise RuntimeError("No local Ollama models found on 127.0.0.1:11434.")

    preferred = ["oasis-phi3", "riona-oasis", "phi3", "llama3"]
    chosen = models[0]
    for pref in preferred:
        for m in models:
            if pref in m:
                chosen = m
                break
        if pref in chosen:
            break

    # Warm-up call fuera de medicion para cargar pesos en RAM unificada
    warm_payload = json.dumps({
        "model": chosen,
        "prompt": "Reply with OK.",
        "stream": False,
        "options": {"num_predict": 4, "temperature": 0, "seed": 42},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{OLLAMA_BASE}/api/generate",
        data=warm_payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60.0) as resp:
        _ = resp.read()

    return chosen, started_proc

def run_ollama_burst(model: str, mode: str, seed: int, n_agents: int = 12, window_ms: float = 180.0, num_predict: int = 12) -> dict:
    rng = random.Random(seed)
    window_s = window_ms / 1000.0

    delays_s = []
    if mode == "phi_inv":
        for i in range(n_agents):
            phase = ((i + 1) * PHI_INV + rng.uniform(0.0, 0.005)) % 1.0
            delays_s.append(phase * window_s)
    else:
        base = 0.005
        sleep_s = base
        for _ in range(n_agents):
            sleep_s = min(window_s, rng.uniform(base, max(base * 1.1, sleep_s * 3.0)))
            delays_s.append(sleep_s)

    prompts = [
        "State Newton's second law in one short sentence.",
        "Define entropy in information theory briefly.",
        "What is the golden ratio conjugate value?",
        "Name three states of matter in physics.",
    ]

    t_round_start = time.perf_counter()

    def agent_call(aid: int, delay: float) -> tuple[bool, float]:
        if delay > 0:
            time.sleep(delay)
        payload = json.dumps({
            "model": model,
            "prompt": prompts[aid % len(prompts)],
            "stream": False,
            "options": {"num_predict": num_predict, "temperature": 0, "seed": 42},
        }).encode("utf-8")
        ok = False
        try:
            req = urllib.request.Request(
                f"{OLLAMA_BASE}/api/generate",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60.0) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                ok = (resp.status == 200 and bool(body.get("response")))
        except Exception:
            ok = False
        elapsed_ms = (time.perf_counter() - t_round_start) * 1000.0
        return ok, elapsed_ms

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=n_agents) as pool:
        futs = [pool.submit(agent_call, i, delays_s[i]) for i in range(n_agents)]
        for f in concurrent.futures.as_completed(futs):
            results.append(f.result())

    ok_lats = sorted(r[1] for r in results if r[0])
    ok_pct = round(100.0 * len(ok_lats) / n_agents, 2)
    p99_idx = min(len(ok_lats) - 1, int(0.99 * len(ok_lats))) if ok_lats else 0
    p99_ms = round(ok_lats[p99_idx], 2) if ok_lats else 99999.0

    return {
        "seed": seed,
        "mode": mode,
        "ok_pct": ok_pct,
        "p99_ms": p99_ms,
        "mean_ms": round(statistics.mean(ok_lats), 2) if ok_lats else 99999.0,
    }

def main():
    prereg_rel = "vault/preregistrations/PREREG_OLLAMA_LOCAL_LLM_OVRP_V2_1_2026_12_07.json"
    prereg_bytes = Path(prereg_rel).read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))
    engine_sha256 = hashlib.sha256(Path("tools/ovrp_v2_1_verdict_engine.py").read_bytes()).hexdigest()

    chrono = verify_prereg_chronology(prereg_rel)
    regression = run_zero_regression_guard()
    pred = prereg["quantitative_prediction"]
    seeds = prereg["seeds"]

    model_name, proc = ensure_ollama_and_pick_model()
    per_seed = []
    ratios = []
    ok_rates_phi = []

    try:
        for idx, s in enumerate(seeds):
            if idx % 2 == 0:
                r_aws = run_ollama_burst(model_name, "aws_jitter", s, pred["concurrent_llm_agents"], pred["dispatch_window_ms"], pred["num_predict_tokens"])
                time.sleep(0.25)
                r_phi = run_ollama_burst(model_name, "phi_inv", s, pred["concurrent_llm_agents"], pred["dispatch_window_ms"], pred["num_predict_tokens"])
            else:
                r_phi = run_ollama_burst(model_name, "phi_inv", s, pred["concurrent_llm_agents"], pred["dispatch_window_ms"], pred["num_predict_tokens"])
                time.sleep(0.25)
                r_aws = run_ollama_burst(model_name, "aws_jitter", s, pred["concurrent_llm_agents"], pred["dispatch_window_ms"], pred["num_predict_tokens"])
            time.sleep(0.25)

            ratio = r_phi["p99_ms"] / max(r_aws["p99_ms"], 1e-6)
            ratios.append(ratio)
            ok_rates_phi.append(r_phi["ok_pct"])
            per_seed.append({
                "seed": s,
                "model": model_name,
                "phi_p99_ms": r_phi["p99_ms"],
                "aws_p99_ms": r_aws["p99_ms"],
                "p99_ratio_phi_over_aws": round(ratio, 4),
                "phi_ok_pct": r_phi["ok_pct"],
                "aws_ok_pct": r_aws["ok_pct"],
            })
    finally:
        if proc is not None:
            proc.terminate()

    gate_ratio = evaluate_experiment_v2_1(
        values=ratios,
        threshold=pred["p99_latency_ratio_phi_over_aws_max"],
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
    env_manifest["ollama_model"] = model_name
    Path("vault/ollama_local_llm_env_manifest.json").write_text(
        json.dumps(env_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    out = {
        "preregistration_id": prereg["preregistration_id"],
        "preregistration_sha256": prereg_sha256,
        "engine_version": ENGINE_VERSION,
        "engine_sha256": engine_sha256,
        "ollama_model": model_name,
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
        "claim_level_evidence": [
            {
                "claim_id": "OLLAMA_C1_P99_RATIO",
                "statement": f"Local Ollama ({model_name}) 12-agent concurrent inference P99 ratio (phi^-1 / AWS Jitter) across N=10 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_ratio["verdict"],
                "range": [gate_ratio["range_min"], gate_ratio["range_max"]],
            },
            {
                "claim_id": "OLLAMA_C2_DELIVERY_FLOOR",
                "statement": "HTTP 200 inference completion >= 99.0% across all N=10 seeds.",
                "evidence_label": "MEDIDO EN REAL",
                "verdict": gate_ok["verdict"],
                "range": [gate_ok["range_min"], gate_ok["range_max"]],
            },
        ],
        "per_seed_measurements": per_seed,
    }

    Path("vault/ollama_local_llm_ovrp_v2_1_verdict.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"🚦 VEREDICTO PRUEBA 11 (OLLAMA LOCAL LLM '{model_name}', OVRP v2.1): {overall}")
    print(f"🕒 Cronología Git + OTS verificada: {chrono['chronological_ok']}")
    print(f"📊 Ratio P99 Inferencia Local (φ⁻¹ / AWS Jitter) [mín..máx]: [{gate_ratio['range_min']} .. {gate_ratio['range_max']}] (umbral < 0.92) -> {gate_ratio['verdict']}")
    print(f"📦 Entrega HTTP 200 OK [mín..máx]: [{gate_ok['range_min']}% .. {gate_ok['range_max']}%] (umbral > 99.0%) -> {gate_ok['verdict']}")
    for row in per_seed:
        print(f"   • Seed {row['seed']}: φ⁻¹ P99={row['phi_p99_ms']} ms | AWS P99={row['aws_p99_ms']} ms | Ratio={row['p99_ratio_phi_over_aws']} | OK={row['phi_ok_pct']}%")

if __name__ == "__main__":
    main()
