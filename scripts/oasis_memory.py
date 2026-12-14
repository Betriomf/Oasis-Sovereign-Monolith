import json, re, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path

MEM_PATH = Path("vault/oasis_memory.json")

DEFAULT_NOTES = [
    {
        "id": "pilar370_combinado",
        "fuente": "DOI: 10.5281/zenodo.25185651 (vault/pilar370_json_grammar_verdict.json)",
        "estado": "CONFIRMADO",
        "texto": "En aether:1.5b, combinar format='json' con T=0.236 redujo el error estructural a 0 frente a salida libre a T=0.70 (cociente 0.009901, IC95 [0.009901, 0.009901], entrega 100%)."
    },
    {
        "id": "pilar370_ablacion",
        "fuente": "DOI: 10.5281/zenodo.25185651 (vault/pilar370_ablation_verdict.json)",
        "estado": "REFUTADO",
        "texto": "Al activar format='json' en ambos brazos, bajar la temperatura a T=0.236 frente a T=0.70 no dio ventaja adicional de formato (0 fallos en ambos, cociente 1.0, IC95 [1.0, 1.0])."
    },
    {
        "id": "exp_v25_pacing",
        "fuente": "DOI: 10.5281/zenodo.25070889 (vault/exp_v2_5_phi_vs_fixed_verdict.json)",
        "estado": "REFUTADO",
        "texto": "Frente a tráfico ya regularizado con reloj uniforme fijo, la cadencia áurea (phi^-1) elevó P99 en 9 de 10 semillas; su ventaja se acota a ráfagas simultáneas o llegadas estocásticas."
    }
]

def load_mem():
    if not MEM_PATH.exists():
        MEM_PATH.write_text(json.dumps(DEFAULT_NOTES, indent=2, ensure_ascii=False), encoding="utf-8")
    return json.loads(MEM_PATH.read_text(encoding="utf-8"))

def save_mem(notes):
    MEM_PATH.write_text(json.dumps(notes, indent=2, ensure_ascii=False), encoding="utf-8")

def search_notes(query: str, top_k: int = 2):
    tokens = {t for t in re.findall(r"[a-zA-Z0-9áéíóúñÁÉÍÓÚÑ_.-]{3,}", query.lower())}
    scored = []
    for n in load_mem():
        hay = (n["id"] + " " + n["texto"] + " " + n["fuente"]).lower()
        score = sum(1 for t in tokens if t in hay)
        if score > 0:
            scored.append((score, n))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [n for _, n in scored[:top_k]]

def ask_with_memory(question: str):
    hits = search_notes(question, top_k=2)
    if not hits:
        print("📭 Sin respaldo en el cuaderno local para esa consulta. Usa: python3 scripts/oasis_memory.py add <id> <fuente> <texto>")
        return
    context = "\n".join(f"- [{h['estado']}] ({h['fuente']}): {h['texto']}" for h in hits)
    prompt = (
        "Responde en español en máximo 3 líneas usando EXCLUSIVAMENTE estas notas verificadas. "
        "Cita la fuente o DOI al final. Si las notas no bastan, di 'No tengo datos suficientes'.\n\n"
        f"Notas:\n{context}\n\nPregunta: {question}"
    )
    payload = {
        "model": "aether:1.5b",
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.15, "num_predict": 140}
    }
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        ans = json.loads(r.read().decode("utf-8")).get("response", "").strip()
    print(ans)
    print("\n📚 Fuentes recuperadas:")
    for h in hits:
        print(f"  • {h['fuente']} [{h['estado']}]")

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "ask"
    if cmd == "add" and len(sys.argv) >= 5:
        notes = load_mem()
        notes.append({"id": sys.argv[2], "fuente": sys.argv[3], "estado": "CONFIRMADA", "texto": " ".join(sys.argv[4:])})
        save_mem(notes)
        print("✅ Nota guardada en vault/oasis_memory.json")
    else:
        q = " ".join(sys.argv[2:] if cmd == "ask" else sys.argv[1:]).strip() or "¿Qué aprendimos con el Pilar 370?"
        ask_with_memory(q)
