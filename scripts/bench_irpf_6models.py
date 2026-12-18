import json, time, urllib.request
from pathlib import Path

MODELS = [
    "oasis-crm:1.5b",
    "aether:1.5b",
    "oasis-sovereign:1.5b",
    "aether:fast",
    "oasis-flash:0.5b",
    "hf.co/UniversalMetricMismatch/Qwen2.5-0.5B-Instruct-V-CORE-L1-GGUF:latest",
]

SPECS = [
    (300.00, 200.00, 10, 21, 15), (150.00, 90.00, 0, 21, 7),
    (420.00, 180.00, 5, 10, 15),  (80.00, 45.00, 0, 4, 0),
    (1000.00, 250.00, 12, 21, 15),(210.50, 89.50, 0, 21, 15),
    (340.00, 160.00, 10, 10, 7),  (95.00, 55.00, 0, 21, 0),
    (600.00, 400.00, 15, 21, 15), (125.00, 75.00, 5, 10, 7),
    (500.00, 300.00, 0, 21, 15),  (180.00, 120.00, 10, 4, 7),
    (750.00, 250.00, 8, 21, 15),  (64.00, 36.00, 0, 10, 0),
    (920.00, 80.00, 5, 21, 15),   (240.00, 110.00, 10, 21, 7),
    (480.00, 120.00, 0, 10, 15),  (135.00, 65.00, 5, 4, 0),
    (850.00, 150.00, 10, 21, 15), (310.00, 190.00, 0, 21, 7),
]

def fmt_es(val, idx):
    s = f"{val:.2f}"
    return s.replace(".", ",") if idx % 2 == 0 else s

def parse_num(val):
    if isinstance(val, (int, float)):
        return abs(float(val))
    if isinstance(val, str):
        s = val.replace("EUR", "").replace("€", "").replace("-", "").replace("+", "").strip()
        s = s.replace(".", "").replace(",", ".") if "," in s and "." in s else s.replace(",", ".")
        try:
            return abs(float(s))
        except ValueError:
            return None
    return None

INVOICES = []
for idx, (l1, l2, dto_p, iva_p, irpf_p) in enumerate(SPECS, start=1):
    bruto = round(l1 + l2, 2)
    dto = round(bruto * dto_p / 100.0, 2)
    base = round(bruto - dto, 2)
    iva = round(base * iva_p / 100.0, 2)
    irpf = round(base * irpf_p / 100.0, 2)
    total = round(base + iva - irpf, 2)
    # Pre-parseo determinista: aislar exclusivamente la línea fiscal de totales
    fiscal_line = (
        f"BASE IMPONIBLE: {fmt_es(base, idx)} EUR | IVA ({iva_p}%): +{fmt_es(iva, idx)} EUR | "
        f"IRPF ({irpf_p}%): -{fmt_es(irpf, idx)} EUR | TOTAL LÍQUIDO: {fmt_es(total, idx)} EUR."
    )
    INVOICES.append({"id": idx, "line": fiscal_line, "truth": {"base_imponible": base, "iva_eur": iva, "irpf_eur": irpf, "total_eur": total}})

FEW_SHOT = (
    "Ejemplo:\n"
    "Texto: BASE IMPONIBLE: 450,00 EUR | IVA (21%): +94,50 EUR | IRPF (15%): -67,50 EUR | TOTAL LÍQUIDO: 477,00 EUR.\n"
    'JSON: {"base_imponible": 450.0, "iva_eur": 94.5, "irpf_eur": 67.5, "total_eur": 477.0}\n\n'
)

def run_model(model):
    exact, cuadra_cnt, delivered = 0, 0, 0
    latencies = []
    rows = []
    for inv in INVOICES:
        prompt = (
            "Extrae los 4 importes fiscales positivos en JSON con claves exactas "
            '{"base_imponible": number, "iva_eur": number, "irpf_eur": number, "total_eur": number}.\n\n'
            + FEW_SHOT
            + f"Texto:\n{inv['line']}\nJSON:"
        )
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.236, "seed": 202655 + inv["id"], "num_predict": 120}
        }
        req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                obj = json.loads(json.loads(r.read().decode("utf-8")).get("response", "{}"))
            ms = round((time.perf_counter() - t0) * 1000, 1)
            delivered += 1
            latencies.append(ms)
            b = parse_num(obj.get("base_imponible"))
            i = parse_num(obj.get("iva_eur"))
            r_irpf = parse_num(obj.get("irpf_eur"))
            t = parse_num(obj.get("total_eur"))
            tr = inv["truth"]
            ok = (
                b is not None and abs(b - tr["base_imponible"]) <= 0.01 and
                i is not None and abs(i - tr["iva_eur"]) <= 0.01 and
                r_irpf is not None and abs(r_irpf - tr["irpf_eur"]) <= 0.01 and
                t is not None and abs(t - tr["total_eur"]) <= 0.01
            )
            cuadra = (b is not None and i is not None and r_irpf is not None and t is not None and abs((b + i - r_irpf) - t) <= 0.01)
            exact += int(ok)
            cuadra_cnt += int(cuadra)
            rows.append({"factura": f"FP-2026-{inv['id']:03d}", "ok": ok, "cuadra": cuadra, "ms": ms})
        except Exception as err:
            print(f"  ⚠️ [{model}] FP-2026-{inv['id']:03d}: {err}")
            rows.append({"factura": f"FP-2026-{inv['id']:03d}", "ok": False, "cuadra": False, "ms": 0.0, "error": str(err)})
    avg_ms = round(sum(latencies) / len(latencies), 1) if latencies else 0.0
    print(f"   -> {model}: Exactas {exact}/20 ({exact*5}%) | Cuadra {cuadra_cnt}/20 | Entrega {delivered}/20 | {avg_ms} ms")
    return {"model": model, "exact": exact, "accuracy_pct": exact * 5.0, "cuadra": cuadra_cnt, "delivered": delivered, "avg_latency_ms": avg_ms, "rows": rows}

print("🧾 Evaluando 6 modelos locales con Pre-Parseo Determinista + 1-Shot (20 facturas IRPF)...")
results = [run_model(m) for m in MODELS]
ranked = sorted(results, key=lambda x: (-x["exact"], x["avg_latency_ms"]))

Path("vault/facturas_irpf_6models_result.json").write_text(json.dumps({"ranking": [{k: v for k, v in r.items() if k != "rows"} for r in ranked]}, indent=2, ensure_ascii=False), encoding="utf-8")
Path("vault/facturas_irpf_6models_detalle.json").write_text(json.dumps(ranked, indent=2, ensure_ascii=False), encoding="utf-8")

print("\n| Puesto | Modelo Local | Exactas (4/4 IRPF) | Precisión | Cuadra (Base+IVA-IRPF=Total) | Latencia Media |")
print("| :---: | :--- | :---: | :---: | :---: | :---: |")
for idx, r in enumerate(ranked, start=1):
    print(f"| {idx} | `{r['model']}` | {r['exact']}/20 | **{r['accuracy_pct']}%** | {r['cuadra']}/20 | {r['avg_latency_ms']} ms |")
