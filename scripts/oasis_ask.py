import json, os, sys, urllib.error, urllib.request

model = os.environ.get("OASIS_MODEL", "aether:1.5b")
args = sys.argv[1:]
if args and args[0].startswith("@"):
    model = args[0][1:]
    args = args[1:]

q = " ".join(args).strip() or "¿Qué conclusiones sacamos del Pilar 370?"
body = json.dumps({
    "model": model,
    "prompt": q,
    "stream": False,
    "options": {"temperature": 0.15, "num_predict": 160}
}).encode("utf-8")

req = urllib.request.Request(
    "http://127.0.0.1:11435/api/generate",
    data=body,
    headers={"Content-Type": "application/json"}
)

try:
    with urllib.request.urlopen(req, timeout=45) as r:
        res = json.loads(r.read().decode("utf-8"))
    print(f"\n🧠 [{model}]:\n" + res.get("response", "").strip())
    if res.get("oasis_sources"):
        print("\n📚 Fuentes de bóveda usadas:", ", ".join(res["oasis_sources"]))
except urllib.error.HTTPError as e:
    err = json.loads(e.read().decode("utf-8"))
    print("\n" + err.get("response", f"HTTP {e.code}"))
except Exception as e:
    print(f"\n⚠️ Proxy :11435 no activo ({e}). Ejecuta: oasis-up")
