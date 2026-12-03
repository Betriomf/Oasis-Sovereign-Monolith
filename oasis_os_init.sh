#!/usr/bin/env zsh
set -e

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$REPO_DIR"

export OLLAMA_ORIGINS="*"

echo "=== 1. Verificando Ollama en 127.0.0.1:11434 ==="
if ! curl -sf http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  if command -v ollama >/dev/null 2>&1; then
    nohup ollama serve > /tmp/oasis_ollama.log 2>&1 &
    sleep 2
  fi
fi
curl -sf http://127.0.0.1:11434/api/tags >/dev/null 2>&1 \
  && echo "✅ Ollama activo (OLLAMA_ORIGINS='*')" \
  || echo "ℹ️ Ollama no está en marcha (Hermes usará respaldo de bóveda / nodo remoto)"

echo "=== 2. Verificando Gateway Oasis en 127.0.0.1:8080 ==="
if ! curl -sf http://127.0.0.1:8080/v1/health >/dev/null 2>&1; then
  pkill -f "agents_core/oasis_render_gateway.py" 2>/dev/null || true
  sleep 1
  nohup python3 -u agents_core/oasis_render_gateway.py > gateway.log 2>&1 &
  sleep 1
fi

python3 - << 'PYEOF'
import json, urllib.request

for path in ["/v1/health", "/v1/vault/files", "/v1/hermes/peers"]:
    url = "http://127.0.0.1:8080" + path
    with urllib.request.urlopen(url, timeout=4) as r:
        data = json.loads(r.read().decode("utf-8"))
        if "files" in data:
            print(f"✅ {path} -> HTTP {r.status} ({len(data['files'])} archivos en bóveda)")
        elif "peers" in data:
            print(f"✅ {path} -> HTTP {r.status} ({data.get('count', 0)} nodos activos)")
        else:
            print(f"✅ {path} -> HTTP {r.status} (estado={data.get('status')})")
PYEOF

echo "=== 3. Accesos listos ==="
echo "  • Terminal local : http://127.0.0.1:8080/terminal"
echo "  • Terminal Render: https://oasis-sovereign-wind-node.onrender.com/terminal"
