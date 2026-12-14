import csv, json, re, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path

nota = " ".join(sys.argv[1:]).strip() or "La prueba duró 30 segundos y terminó 97 de 100 peticiones."

schema_prompt = (
    "Extrae los datos de esta nota en un JSON con exactamente estas 3 claves numéricas "
    '(usa null si un dato no aparece en la nota, no inventes nada): '
    '{"duracion_s": number|null, "completadas": int|null, "total": int|null}.\n'
    f"Nota: {nota}"
)

payload = {
    "model": "aether:1.5b",
    "prompt": schema_prompt,
    "stream": False,
    "format": "json",
    "options": {"temperature": 0.236, "num_predict": 60}
}

req = urllib.request.Request(
    "http://127.0.0.1:11434/api/generate",
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"}
)

with urllib.request.urlopen(req, timeout=20) as r:
    raw = json.loads(r.read().decode("utf-8")).get("response", "{}")

ficha = json.loads(raw)

# Validación determinista contra la nota original (cero alucinaciones)
numeros_en_nota = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", nota)}
errores = []
for clave in ("duracion_s", "completadas", "total"):
    val = ficha.get(clave)
    if val is None:
        errores.append(f"falta_{clave}")
    elif not isinstance(val, (int, float)) or float(val) not in numeros_en_nota:
        errores.append(f"dato_no_verificado_{clave}:{val}")

if errores:
    print("❌ Ficha rechazada por el validador:", ", ".join(errores))
    print("   Salida bruta IA:", ficha)
    sys.exit(1)

entrega_pct = round(100.0 * ficha["completadas"] / max(ficha["total"], 1), 2)
csv_path = Path("vault/fichas_pruebas.csv")
nuevo = not csv_path.exists()

with csv_path.open("a", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    if nuevo:
        w.writerow(["timestamp_utc", "duracion_s", "completadas", "total", "entrega_pct", "nota_original"])
    w.writerow([datetime.now(timezone.utc).isoformat(), ficha["duracion_s"], ficha["completadas"], ficha["total"], entrega_pct, nota])

print(f"✅ Ficha validada y guardada en {csv_path}: {ficha} -> entrega {entrega_pct}%")
