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
        score = sum(2 if t in d["id"].lower() else 1 for t in tokens if t in hay)
        if score > 0 and d.get("categoria") == "resumen_verificado":
            score += 10
        elif score > 0 and d.get("fuente", "").endswith(".md"):
            score += 3
        if score > 0:
            scored.append((score, d))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [d for _, d in scored[:top_k]]


def extract_metadata_literal(prompt: str, hits: list) -> str | None:
    """Atajo determinista: devuelve DOI y SHA-256 literales sin pasar por el LLM."""
    q = prompt.lower()
    if not any(k in q for k in ("doi", "sha-256", "sha256", "hash")):
        return None
    for d in hits:
        body = d.get("contenido", "")
        src = d.get("fuente", "")
        dois = re.findall(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", body)
        hashes = re.findall(r"\b[a-fA-F0-9]{64}\b", body)
        if dois or hashes:
            lines = [f"Metadatos literales verificados (fuente: `{src}`):"]
            if dois:
                lines.append(f"- **DOI:** `{dois[0]}`")
            if hashes:
                lines.append(f"- **SHA-256:** `{hashes[0]}`")
            return "\n".join(lines)
    return None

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
