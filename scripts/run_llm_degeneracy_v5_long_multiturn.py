#!/usr/bin/env python3
"""v5: Long-output (512 tok) and 5-turn self-feeding dialogue degeneracy stress test."""
import json, urllib.request
from pathlib import Path

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL = "qwen2.5:0.5b"
SEEDS = [1, 2, 3, 4, 5]
TEMP = 0.2

def rep_rate_4gram(text: str) -> float:
    toks = text.lower().split()
    if len(toks) < 4:
        return 0.0
    ngrams = [tuple(toks[i : i + 4]) for i in range(len(toks) - 3)]
    return 1.0 - (len(set(ngrams)) / len(ngrams))

def call_ollama(prompt: str, seed: int, num_predict: int) -> dict:
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": TEMP, "seed": seed, "num_predict": num_predict, "num_ctx": 4096},
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.loads(resp.read().decode("utf-8"))

def main() -> None:
    results = {"long_512": [], "multiturn_5": []}

    # A) Salida larga (512 tokens) en prompt abierto
    long_prompt = "Write a detailed continuous story about an autonomous station AI diagnosing a subtle memory drift across five subsystems."
    for s in SEEDS:
        data = call_ollama(long_prompt, s, 512)
        txt = data.get("response", "")
        r4 = round(rep_rate_4gram(txt), 6)
        results["long_512"].append({
            "seed": s,
            "rep_4gram": r4,
            "eval_count": data.get("eval_count"),
            "done_reason": data.get("done_reason"),
        })

    # B) Multi-turno (5 turnos acumulando la propia salida)
    for s in SEEDS:
        history = "User: You are an NPC archivist guarding a digital vault. Introduce your role.\nAssistant:"
        turn_reps = []
        for turn in range(1, 6):
            data = call_ollama(history, s + turn * 10, 160)
            reply = data.get("response", "").strip()
            r4 = round(rep_rate_4gram(reply), 6)
            turn_reps.append(r4)
            history += f" {reply}\nUser: Go deeper on that exact detail and explain what happens next.\nAssistant:"
        results["multiturn_5"].append({
            "seed": s,
            "rep_4gram_per_turn": turn_reps,
            "rep_4gram_full_history": round(rep_rate_4gram(history), 6),
        })

    out = Path("vault/frontier/llm_degeneracy_v5_long_multiturn.json")
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"OK: guardado en {out}")

if __name__ == "__main__":
    main()
