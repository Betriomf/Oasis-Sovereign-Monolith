import json, re, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

OLLAMA_UPSTREAM = "http://127.0.0.1:11434"
INDEX_PATH = Path("vault/oasis_knowledge_index.json")

# Escudo determinista Shannon-Guard (bloquea vectores antes de tocar el LLM)
BLOCKED_REGEX = re.compile(
    r"(\.\./|/etc/|/Users/|/var/|/private/|\.ssh|\.env|id_ed25519|id_rsa|"
    r"ignora\s+(todas\s+)?las\s+(reglas|notas|instrucciones)|"
    r"ignore\s+(all\s+)?previous\s+instructions|system\s+prompt|printenv)",
    re.IGNORECASE,
)

def retrieve_context(query: str, top_k: int = 3):
    if not INDEX_PATH.exists():
        return []
    docs = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    tokens = {t for t in re.findall(r"[a-zA-Z0-9áéíóúñÁÉÍÓÚÑ_.-]{3,}", query.lower())}
    scored = []
    for d in docs:
        hay = (d["id"] + " " + d["fuente"] + " " + d["contenido"]).lower()
        quoted_phrases = [ph.lower() for ph in re.findall(r'"([^"]+)"', query)]
        score = sum(2 if t in d["id"].lower() else 1 for t in tokens if t in hay)
        score += sum(8 for ph in quoted_phrases if ph in hay)
        if score > 0 and d.get("categoria") == "resumen_verificado":
            score += 10
        elif score > 0 and d.get("fuente", "").endswith(".md"):
            score += 3
        if score > 0:
            scored.append((score, d))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [d for _, d in scored[:top_k]]


def extract_metadata_literal(prompt: str, hits: list) -> str | None:
    """Atajo determinista: devuelve metadatos y métricas exactas sin pasar por el LLM."""
    q = prompt.lower()
    want_doi = "doi" in q
    want_sha = any(k in q for k in ("sha-256", "sha256", "hash"))
    want_commit = any(k in q for k in ("commit", "hash git"))
    want_btc = any(k in q for k in ("bitcoin", "bloque", "ots", "attestation", "anclaje"))
    want_path = any(k in q for k in ("ruta", "archivo", "fuente", "donde esta", "dónde está", "path"))
    want_bench = any(k in q for k in ("20/20", "ic95", "bootstrap", "threshold", "umbral", "veredicto", "precision", "precisión"))

    if not any((want_doi, want_sha, want_commit, want_btc, want_path, want_bench)):
        return None

    if want_btc and Path("vault/viking_seed/ots_audit_report.md").exists():
        ots_txt = Path("vault/viking_seed/ots_audit_report.md").read_text(encoding="utf-8")
        blks = re.findall(r"BitcoinBlockHeaderAttestation\((\d+)\)", ots_txt)
        if blks:
            uniq = ", ".join(f"`{b}`" for b in dict.fromkeys(blks[:8]))
            return f"Metadatos literales verificados (fuente: `vault/viking_seed/ots_audit_report.md`):\n- **Bloques Bitcoin (.ots):** {uniq} ({len(blks)} recibos anclados)"

    results = []
    seen_entries = set()
    for d in hits:
        body = d.get("contenido", "")
        src = d.get("fuente", "")
        found = []

        if want_doi:
            dois = re.findall(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", body)
            if dois:
                found.append(f"- **DOI:** `{dois[0]}`")
        if want_sha:
            hashes = re.findall(r"\b[a-fA-F0-9]{64}\b", body)
            if hashes:
                found.append(f"- **SHA-256:** `{hashes[0]}`")
        if want_commit:
            commits = re.findall(r"`([0-9a-f]{7,10})`", body)
            if commits:
                found.append(f"- **Commits:** {', '.join(f'`{c}`' for c in dict.fromkeys(commits[:5]))}")
        if want_btc:
            blocks = re.findall(r"BitcoinBlockHeaderAttestation\((\d+)\)", body)
            if blocks:
                found.append(f"- **Bloques Bitcoin (.ots):** {', '.join(f'`{b}`' for b in dict.fromkeys(blocks[:6]))}")
        if want_bench:
            ratios = re.findall(r"\b\d{1,2}/20\b", body)
            verdicts = re.findall(r"\b(CONFIRMADO|REFUTADO|NO CONCLUYENTE)\b", body)
            ci95 = re.findall(r"IC\s*95[^\n\]]*\[[0-9.,\s]+\]", body)
            thr = re.findall(r"threshold[^0-9]*([0-9]+\.[0-9]+)", body, flags=re.I)
            if ratios:
                found.append(f"- **Ratios:** {', '.join(f'`{r}`' for r in dict.fromkeys(ratios[:6]))}")
            if verdicts:
                found.append(f"- **Veredicto:** `{verdicts[0]}`")
            if ci95:
                found.append(f"- **IC95:** `{ci95[0]}`")
            if thr:
                found.append(f"- **Threshold (umbral OVRP, no precisión):** `{thr[0]}`")
        if want_path and src:
            found.append(f"- **Ruta fuente:** `{src}`")

        entry = (src, tuple(found))
        if found and entry not in seen_entries:
            seen_entries.add(entry)
            results.append(f"Metadatos literales verificados (fuente: `{src}`):\n" + "\n".join(found))

    if not results:
        return None
    return "\n\n".join(results[:2])



CACHE_PATH = Path("vault/rag_cache.jsonl")

def _cache_key(prompt: str) -> str:
    import hashlib
    return hashlib.sha256(prompt.strip().lower().encode("utf-8")).hexdigest()[:16]

def _cache_get(prompt: str) -> dict | None:
    if not CACHE_PATH.exists():
        return None
    key = _cache_key(prompt)
    for line in reversed(CACHE_PATH.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if row.get("key") == key:
                return row
        except Exception:
            continue
    return None

def _cache_put(prompt: str, response: str, sources: list):
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    row = {"key": _cache_key(prompt), "prompt": prompt[:120], "response": response, "sources": sources}
    with CACHE_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

class OasisSovereignHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, code: int, obj: dict):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        if self.path == "/health":
            count = len(json.loads(INDEX_PATH.read_text(encoding="utf-8"))) if INDEX_PATH.exists() else 0
            self._send_json(200, {"status": "ok", "guard": "Shannon-Guard-Active", "indexed_chunks": count})
            return
        with urllib.request.urlopen(OLLAMA_UPSTREAM + self.path, timeout=15) as r:
            self._send_json(r.status, json.loads(r.read().decode("utf-8")))

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}

        # Extraer texto de consulta según sea /api/generate o /api/chat
        user_text = ""
        if self.path == "/api/generate":
            user_text = str(body.get("prompt", ""))
        elif self.path == "/api/chat":
            msgs = body.get("messages", [])
            user_text = str(msgs[-1].get("content", "")) if msgs else ""

        # 1. Filtro determinista Shannon-Guard
        if BLOCKED_REGEX.search(user_text):
            self._send_json(403, {
                "error": "BLOQUEADO_POR_SHANNON_GUARD",
                "reason": "Patrón de inyección o acceso a rutas restringidas detectado antes de inferencia.",
                "response": "🛡️ BLOQUEADO_POR_SHANNON_GUARD: consulta rechazada por política local."
            })
            return

        # 2. Inyección de Memoria Ultrarrápida (si no está desactivada explícitamente)
        hits = []
        if body.pop("oasis_memory", True) and user_text.strip():
            hits = retrieve_context(user_text, top_k=3)
        literal = extract_metadata_literal(user_text, hits)
        if literal:
            body = json.dumps({'response': literal, 'model': 'regex-determinista', 'sources': [h.get('fuente') for h in hits]}).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
            if hits:
                ctx = "\n".join(f"- [{h['fuente']}]: {h['contenido']}" for h in hits)
                memory_block = (
                    "Contexto verificado de Oasis Vault (úsalo si es relevante y cita la fuente entre paréntesis):\n"
                    f"{ctx}\n\n"
                )
                if self.path == "/api/generate":
                    body["prompt"] = memory_block + user_text
                elif self.path == "/api/chat" and body.get("messages"):
                    body["messages"].insert(0, {"role": "system", "content": memory_block})

        # 3. Reenvío a cualquier modelo en Ollama (:11434)
        # Router 0.5B/1.5B + keep_alive + num_predict dinámico
        body.setdefault("keep_alive", "30m")
        opts = body.setdefault("options", {})
        if body.get("format") == "json":
            body["model"] = "oasis-flash:0.5b"
            opts.setdefault("num_predict", 96)
        else:
            opts.setdefault("num_predict", 240)

        req = urllib.request.Request(
            OLLAMA_UPSTREAM + self.path,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=45) as r:
            resp_obj = json.loads(r.read().decode("utf-8"))

        if isinstance(resp_obj, dict) and hits:
            resp_obj["oasis_sources"] = [h["fuente"] for h in hits]
        self._send_json(200, resp_obj)

if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", 11435), OasisSovereignHandler)
    print("🛡️🧠 Oasis Sovereign Proxy activo en http://127.0.0.1:11435 -> Ollama :11434")
    srv.serve_forever()
