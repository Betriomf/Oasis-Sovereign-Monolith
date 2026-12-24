#!/usr/bin/env python3
"""120-generation preregistered LLM degeneracy & diversity audit via Ollama."""
import hashlib, json, math, statistics, urllib.request
from pathlib import Path

PREREG_PATH = Path("vault/preregistrations/PREREG_LLM_DEGENERACY_OLLAMA_V2_120GEN_2026_12_24.json")
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"


def rep_rate_4gram(text: str) -> float:
    toks = text.lower().split()
    if len(toks) < 4:
        return 0.0
    ngrams = [tuple(toks[i : i + 4]) for i in range(len(toks) - 3)]
    return 1.0 - (len(set(ngrams)) / len(ngrams))


def ttr_diversity(text: str) -> float:
    toks = text.lower().split()
    return (len(set(toks)) / len(toks)) if toks else 0.0


def generate(model: str, prompt: str, temp: float, seed: int, num_predict: int) -> str:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": temp, "seed": seed, "num_predict": num_predict},
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8")).get("response", "")


def mean_ci95(vals: list[float]) -> tuple[float, float, float]:
    m = statistics.mean(vals)
    if len(vals) < 2:
        return m, m, m
    sd = statistics.stdev(vals)
    half = 1.96 * (sd / math.sqrt(len(vals)))
    return m, max(0.0, m - half), min(1.0, m + half)


def main() -> None:
    raw_prereg = PREREG_PATH.read_text(encoding="utf-8")
    prereg_sha = hashlib.sha256(raw_prereg.encode("utf-8")).hexdigest()
    cfg = json.loads(raw_prereg)

    model = cfg["model"]
    temps = cfg["temperatures"]
    prompts = cfg["prompts"]
    seeds = cfg["seeds"]
    num_predict = cfg["num_predict"]
    bound = cfg["bound_threshold"]

    out_raw = Path("vault/frontier/llm_degeneracy_v2_120gen_raw.json")
    out_jsonl = Path("vault/frontier/llm_degeneracy_v2_120gen_registry.jsonl")
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)

    all_logs = []
    rows = []

    for order, temp in enumerate(temps, start=1):
        reps, ttrs = [], []
        for p_idx, prompt in enumerate(prompts, start=1):
            for seed in seeds:
                text = generate(model, prompt, temp, seed, num_predict)
                r4 = rep_rate_4gram(text)
                ttr = ttr_diversity(text)
                reps.append(r4)
                ttrs.append(ttr)
                all_logs.append({
                    "temperature": temp, "prompt_idx": p_idx, "seed": seed,
                    "rep_4gram": round(r4, 6), "ttr": round(ttr, 6), "response": text,
                })
        m_r, lo_r, hi_r = mean_ci95(reps)
        m_t, _, _ = mean_ci95(ttrs)
        verdict = "CONFIRMADO" if hi_r <= bound else ("REFUTADO" if lo_r > bound else "NO_CONCLUYENTE")
        print(f"[temp={temp}] n={len(reps)} rep_4gram={m_r:.4f} CI95=[{lo_r:.4f}, {hi_r:.4f}] ttr={m_t:.4f} -> {verdict}")
        rows.append({
            "schema_version": "1.1",
            "cell_id": f"llm_v2_temp_{str(temp).replace('.', 'p')}",
            "study_id": cfg["study_id"],
            "doi": "",
            "env_level": "2_local",
            "independence": "original",
            "retrospective": False,
            "prereg_sha256": prereg_sha,
            "claim_direction": "bound_holds",
            "axis_name": "temperature",
            "axis_type": "ordered",
            "axis_value": temp,
            "axis_order": order,
            "comparator": f"ollama:{model} (3 prompts x 10 seeds, num_predict={num_predict}, mean_ttr={m_t:.4f})",
            "metric_def": f"mean repetition_rate_4gram <= {bound} (CI95)",
            "delta_min": bound,
            "estimate": round(m_r, 6),
            "ci_low": round(lo_r, 6),
            "ci_high": round(hi_r, 6),
            "interval_type": "ci_95",
            "verdict": verdict,
            "ots_status": "pending",
        })

    # Control negativo obligatorio
    neg_rate = round(rep_rate_4gram("repeat the exact phrase " * 20), 6)
    neg_verdict = "REFUTADO" if neg_rate > bound else "CONFIRMADO"
    print(f"[NEG_CONTROL] rep_4gram={neg_rate:.4f} -> {neg_verdict}")
    rows.append({
        "schema_version": "1.1",
        "cell_id": "llm_v2_negative_control_loop",
        "study_id": f"{cfg['study_id']}_NEG_CONTROL",
        "doi": "",
        "env_level": "2_local",
        "independence": "original",
        "retrospective": False,
        "prereg_sha256": prereg_sha,
        "claim_direction": "bound_holds",
        "cell_role": "control_negativo",
        "axis_name": "temperature",
        "axis_type": "ordered",
        "axis_value": 0.0,
        "axis_order": 1,
        "comparator": "forced_repetitive_prompt_loop",
        "metric_def": f"repetition_rate_4gram <= {bound} (must REFUTADO)",
        "delta_min": bound,
        "estimate": neg_rate,
        "ci_low": neg_rate,
        "ci_high": neg_rate,
        "interval_type": "deterministic",
        "verdict": neg_verdict,
        "ots_status": "pending",
    })

    out_raw.write_text(json.dumps(all_logs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    out_jsonl.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(f"OK: {len(all_logs)} generaciones y {len(rows)} celdas guardadas.")


if __name__ == "__main__":
    main()
