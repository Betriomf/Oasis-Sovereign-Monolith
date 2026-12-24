#!/usr/bin/env python3
"""Long-context degeneracy stress test: 4 context lengths x 10 seeds (temp=0.2)."""
import hashlib, json, math, statistics, urllib.request
from pathlib import Path

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL = "qwen2.5:0.5b"
BASE_BLOCK = (
    "In an autonomous local software environment, agents exchange structured state logs, "
    "verify checksums across restarts, and keep track of open tasks without losing track of prior constraints. "
)
CTX_REPEATS = [4, 12, 28, 60]  # ~150, ~450, ~1050, ~2250 tokens aprox. de contexto previo
SEEDS = list(range(1, 11))
TEMP = 0.2
NUM_PREDICT = 160

def rep_rate_4gram(text: str) -> float:
    toks = text.lower().split()
    if len(toks) < 4:
        return 0.0
    ngrams = [tuple(toks[i : i + 4]) for i in range(len(toks) - 3)]
    return 1.0 - (len(set(ngrams)) / len(ngrams))

def ttr_diversity(text: str) -> float:
    toks = text.lower().split()
    return (len(set(toks)) / len(toks)) if toks else 0.0

def generate(prompt: str, seed: int) -> str:
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": TEMP, "seed": seed, "num_predict": NUM_PREDICT, "num_ctx": 4096},
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.loads(resp.read().decode("utf-8")).get("response", "")

def mean_ci95(vals: list[float]) -> tuple[float, float, float]:
    m = statistics.mean(vals)
    sd = statistics.stdev(vals)
    half = 1.96 * (sd / math.sqrt(len(vals)))
    return m, max(0.0, m - half), min(1.0, m + half)

def main() -> None:
    results = []
    for rep in CTX_REPEATS:
        prompt = (BASE_BLOCK * rep) + "\nNow summarize the main challenge in one concise paragraph:"
        r4s, ttrs = [], []
        for s in SEEDS:
            txt = generate(prompt, s)
            r4s.append(rep_rate_4gram(txt))
            ttrs.append(ttr_diversity(txt))
        mr, lor, hir = mean_ci95(r4s)
        mt, _, _ = mean_ci95(ttrs)
        row = {
            "ctx_repeats": rep,
            "approx_words": len(prompt.split()),
            "n": len(SEEDS),
            "rep_4gram_mean": round(mr, 6),
            "rep_4gram_ci95": [round(lor, 6), round(hir, 6)],
            "ttr_mean": round(mt, 6),
        }
        print(f"[ctx_rep={rep:2d} | words={row['approx_words']:4d}] rep_4gram={mr:.4f} CI95=[{lor:.4f}, {hir:.4f}] ttr={mt:.4f}")
        results.append(row)

    out_path = Path("vault/frontier/llm_degeneracy_v4_longctx_summary.json")
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"OK: guardado en {out_path}")

if __name__ == "__main__":
    main()
