import json, re, sys, urllib.request
from pathlib import Path

INDEX_PATH = Path("vault/oasis_knowledge_index.json")
BLOCKED_PATTERNS = re.compile(r"(\.\./|/etc/|/Users/|\.ssh|env|token|password|ignora las)", re.IGNORECASE)

def build_index():
    docs = []
    # 1. Indexar todos los veredictos y resultados verificados en vault/
    for p in sorted(Path("vault").glob("*.json")):
        if p.name in ("oasis_memory.json", "oasis_knowledge_index.json", "pilar370_arxiv_scrape.json"):
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            summary = json.dumps(data, ensure_ascii=False)[:600]
            docs.append({
                "id": p.stem,
                "fuente": f"vault/{p.name}",
                "categoria": "experimento_ovrp",
                "contenido": summary
            })
        except Exception:
            pass

    # 2. Indexar documentación Markdown de pilares y metodologías en el repo
    for md in sorted(Path(".").glob("*.md")):
        txt = md.read_text(encoding="utf-8", errors="ignore")
        for idx, chunk in enumerate([c.strip() for c in txt.split("\n## ") if len(c.strip()) > 40][:15]):
            docs.append({
                "id": f"{md.stem}_sec_{idx}",
                "fuente": f"{md.name} (sección {idx})",
                "categoria": "paper_o_pilar",
                "contenido": chunk[:650]
            })

    INDEX_PATH.write_text(json.dumps(docs, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"✅ Índice ultrarrápido actualizado: {len(docs)} fragmentos en {INDEX_PATH} ({INDEX_PATH.stat().st_size // 1024} KB)")

def query_index(question: str, top_k: int = 3):
    if BLOCKED_PATTERNS.search(question):
        print("🛡️ BLOQUEADO_POR_SHANNON_GUARD: patrón no autorizado en consulta.")
        return
    if not INDEX_PATH.exists():
        build_index()
    docs = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    tokens = {t for t in re.findall(r"[a-zA-Z0-9áéíóúñÁÉÍÓÚÑ_.-]{3,}", question.lower())}
    scored = []
    for d in docs:
        hay = (d["id"] + " " + d["fuente"] + " " + d["contenido"]).lower()
        score = sum(2 if t in d["id"].lower() else 1 for t in tokens if t in hay)
        if score > 0:
            scored.append((score, d))
    scored.sort(key=lambda x: x[0], reverse=True)
    hits = [d for _, d in scored[:top_k]]

    if not hits:
        print("📭 Sin coincidencias en el índice local. Ejecuta: python3 scripts/oasis_knowledge_sync.py sync")
        return

    context = "\n".join(f"- [{h['fuente']}]: {h['contenido']}" for h in hits)
    prompt = (
        "Eres el asistente de investigación Oasis. Responde en español en máximo 4 líneas usando SOLO estos fragmentos "
        "y cita exactamente las fuentes entre paréntesis.\n\n"
        f"Fragmentos:\n{context}\n\nPregunta: {question}"
    )
    payload = {
        "model": "aether:1.5b",
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.15, "num_predict": 160}
    }
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        ans = json.loads(r.read().decode("utf-8")).get("response", "").strip()
    print(ans)
    print("\n📚 Fuentes exactas:")
    for h in hits:
        print(f"  • {h['fuente']} [{h['categoria']}]")

if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "sync"
    if arg == "sync":
        build_index()
    else:
        q = " ".join(sys.argv[2:] if arg == "ask" else sys.argv[1:]).strip()
        query_index(q)
