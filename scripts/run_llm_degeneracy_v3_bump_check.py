#!/usr/bin/env python3
"""Paired contrast v3: temp=0.5 vs temp=0.8 across 6 prompts x 20 seeds (240 gen)."""
import hashlib, json, math, statistics, urllib.request
from pathlib import Path

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL = "qwen2.5:0.5b"
NUM_PREDICT = 160
PROMPTS = [
    "Explain in one concise paragraph why numerical reproducibility across operating systems matters in scientific computing.",
    "Describe in one concise paragraph how a feedback loop can cause an autonomous software agent to stall.",
    "Summarize in one concise paragraph the trade-off between precision and speed in quantized local language models.",
    "Explain in one concise paragraph why deterministic seeding is useful when benchmarking language models.",
    "Describe in one concise paragraph how memory limits affect local inference on consumer laptops.",
    "Summarize in one concise paragraph the difference between syntax errors and logic errors in Python scripts.",
]
SEEDS = list(range(101, 121))  # 20 nuevas semillas independientes

def rep_rate_4gram(text: str) -> float:
    toks = text.lower().split()
    if len(toks) < 4:
        return 0.0
    ngrams = [tuple(toks[i : i + 4]) for i in range(len(toks) - 3)]
    return 1.0 - (len(set(ngrams)) / len(ngrams))

def generate(prompt: str, temp: float, seed: int) -> str:
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": temp, "seed": seed, "num_predict": NUM_PREDICT},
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
    sd = statistics.stdev(vals)
    half = 1.96 * (sd / math.sqrt(len(vals)))
    return m, m - half, m + half

def main() -> None:
    prereg_path = Path("vault/preregistrations/PREREG_LLM_DEGENERACY_V3_BUMP_05_VS_08_2026_12_24.json")
    prereg = {
        "study_id": "PREREG_LLM_DEGENERACY_V3_BUMP_05_VS_08_2026_12_24",
        "model": MODEL,
        "num_predict": NUM_PREDICT,
        "prompts": PROMPTS,
        "seeds": SEEDS,
        "contrast": "paired diff = rep_4gram(temp=0.5) - rep_4gram(temp=0.8)",
        "null_hypothesis": "CI95 of paired diff contains 0",
    }
    raw_p = json.dumps(prereg, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    prereg_path.write_text(raw_p, encoding="utf-8")
    sha = hashlib.sha256(raw_p.encode("utf-8")).hexdigest()
    print(f"prereg_sha256_v3: {sha}")

    r05, r08, diffs = [], [], []
    for p_idx, prompt in enumerate(PROMPTS, start=1):
        for seed in SEEDS:
            v05 = rep_rate_4gram(generate(prompt, 0.5, seed))
            v08 = rep_rate_4gram(generate(prompt, 0.8, seed))
            r05.append(v05)
            r08.append(v08)
            diffs.append(v05 - v08)
        print(f"  Prompt {p_idx}/{len(PROMPTS)} completado...")

    m05, lo05, hi05 = mean_ci95(r05)
    m08, lo08, hi08 = mean_ci95(r08)
    md, lod, hid = mean_ci95(diffs)
    verdict = "DIFERENCIA_REAL" if (lod > 0 or hid < 0) else "SOLAPADO_RUIDO"

    out = {
        "prereg_sha256": sha,
        "n_pairs": len(diffs),
        "temp_0p5": {"mean": round(m05, 6), "ci95": [round(lo05, 6), round(hi05, 6)]},
        "temp_0p8": {"mean": round(m08, 6), "ci95": [round(lo08, 6), round(hi08, 6)]},
        "paired_diff_0p5_minus_0p8": {"mean": round(md, 6), "ci95": [round(lod, 6), round(hid, 6)]},
        "verdict": verdict,
    }
    out_path = Path("vault/frontier/llm_degeneracy_v3_bump_summary.json")
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    main()
