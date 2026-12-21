#!/usr/bin/env python3
"""Benchmark OVRP: 12 facturas españolas anonimizadas de layout variado (IVA 4/10/21% y retenciones IRPF mixtas)."""
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.oasis_fiscal_cleaner import clean_ocr_text, canonicalize_invoice_line, parse_num, validate_invoice

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODELS = ["oasis-sovereign:1.5b", "oasis-flash:0.5b"]

INVOICES = [
    {"id": 1, "desc": "IVA 21% + IRPF 15% (clásico)", "raw": "BASE IMPONIBLE: 1.000,00 EUR\nIVA (21%): +210,00 €\nIRPF (15%): -150,00 EUR\nTOTAL LÍQUIDO: 1.060,00 €", "truth": {"base_imponible": 1000.0, "iva_eur": 210.0, "irpf_eur": 150.0, "total_eur": 1060.0}},
    {"id": 2, "desc": "IVA 10% + IRPF 0% (hostelería)", "raw": "Subtotal Base\n250,00 € | IVA 10%: 25,00 € | Retención IRPF: 0,00 € | TOTAL A PAGAR: 275,00 EUR", "truth": {"base_imponible": 250.0, "iva_eur": 25.0, "irpf_eur": 0.0, "total_eur": 275.0}},
    {"id": 3, "desc": "IVA 4% + IRPF 0% (superreducido)", "raw": "Importe Base: 80.50 EUR | Cuota IVA (4%): 3.22 EUR | IRPF: 0.00 EUR | TOTAL: 83.72 EUR", "truth": {"base_imponible": 80.50, "iva_eur": 3.22, "irpf_eur": 0.0, "total_eur": 83.72}},
    {"id": 4, "desc": "IVA 21% + IRPF 7% (nuevo autónomo)", "raw": "TOTAL LÍQUIDO: 684,00 EUR\nIRPF (7%): -42,00 €\nIVA (21%): +126,00 €\nBASE IMPONIBLE: 600,00 €", "truth": {"base_imponible": 600.0, "iva_eur": 126.0, "irpf_eur": 42.0, "total_eur": 684.0}},
    {"id": 5, "desc": "IVA 21% + IRPF 19% (alquiler local)", "raw": "Arrendamiento local | Base: 1200,00 EUR | IVA 21%: +252,00 | Ret. IRPF 19%: -228,00 | Total: 1224,00 EUR", "truth": {"base_imponible": 1200.0, "iva_eur": 252.0, "irpf_eur": 228.0, "total_eur": 1224.0}},
    {"id": 6, "desc": "IVA 21% + IRPF 15% (OCR O/0)", "raw": "BASE IMPONIBLE: 45O,00 EUR | IVA (21%): +94,5O EUR | IRPF (15%): -67,5O EUR | TOTAL: 477,00 €", "truth": {"base_imponible": 450.0, "iva_eur": 94.5, "irpf_eur": 67.5, "total_eur": 477.0}},
    {"id": 7, "desc": "IVA 10% + IRPF 7% (reforma)", "raw": "Base\n500,00 € | +IVA (l0%): 50,00 € | -IRPF (7%): 35,00 € | TOTAL FACTURA: 515,00 €", "truth": {"base_imponible": 500.0, "iva_eur": 50.0, "irpf_eur": 35.0, "total_eur": 515.0}},
    {"id": 8, "desc": "IVA 21% + IRPF 0% (SaaS B2B)", "raw": "BASE IMPONIBLE: 99,00 EUR | IVA (21%): 20,79 EUR | IRPF (0%): 0,00 EUR | TOTAL: 119,79 EUR", "truth": {"base_imponible": 99.0, "iva_eur": 20.79, "irpf_eur": 0.0, "total_eur": 119.79}},
    {"id": 9, "desc": "IVA 4% + IRPF 15% (mixto)", "raw": "Concepto: Edición | Base: 300,00 EUR | IVA 4%: +12,00 EUR | IRPF 15%: -45,00 EUR | TOTAL: 267,00 EUR", "truth": {"base_imponible": 300.0, "iva_eur": 12.0, "irpf_eur": 45.0, "total_eur": 267.0}},
    {"id": 10, "desc": "IVA 21% + IRPF 15% (formato US)", "raw": "BASE: 850.00 EUR | IVA (21%): +178.50 EUR | IRPF (15%): -127.50 EUR | TOTAL: 901.00 EUR", "truth": {"base_imponible": 850.0, "iva_eur": 178.5, "irpf_eur": 127.5, "total_eur": 901.0}},
    {"id": 11, "desc": "IVA 10% + IRPF 15% (saltos partidos)", "raw": "BASE\nIMPONIBLE: 720,00\nEUR | IVA (10%): +72,00 EUR | IRPF (15%): -108,00 EUR | TOTAL: 684,00 EUR", "truth": {"base_imponible": 720.0, "iva_eur": 72.0, "irpf_eur": 108.0, "total_eur": 684.0}},
    {"id": 12, "desc": "IVA 21% + IRPF 19% (orden inverso)", "raw": "TOTAL: 1530,00 € | IRPF 19%: -285,00 € | IVA 21%: +315,00 € | BASE: 1500,00 €", "truth": {"base_imponible": 1500.0, "iva_eur": 315.0, "irpf_eur": 285.0, "total_eur": 1530.0}},
]

ONE_SHOT = (
    'Extrae los 4 importes fiscales positivos en JSON con claves exactas '
    '{"base_imponible": number, "iva_eur": number, "irpf_eur": number, "total_eur": number}.\n'
    'Ejemplo:\n'
    'Texto: BASE IMPONIBLE: 450,00 EUR | IVA (21%): +94,50 EUR | IRPF (15%): -67,50 EUR | TOTAL LÍQUIDO: 477,00 EUR.\n'
    'JSON: {"base_imponible": 450.0, "iva_eur": 94.5, "irpf_eur": 67.5, "total_eur": 477.0}\n\n'
    'Texto:\n{text}\nJSON:'
)

def eval_model(model: str) -> dict:
    exact = 0
    cuadra = 0
    latencies = []
    rows = []
    for inv in INVOICES:
        cleaned = canonicalize_invoice_line(inv["raw"])
        prompt = ONE_SHOT.replace("{text}", cleaned)
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "keep_alive": "30m",
            "options": {"temperature": 0.236, "seed": 202612 + inv["id"], "num_predict": 96},
        }
        req = urllib.request.Request(OLLAMA_URL, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                raw_resp = json.loads(r.read().decode("utf-8")).get("response", "{}")
            ms = round((time.perf_counter() - t0) * 1000, 1)
            latencies.append(ms)
            obj = json.loads(raw_resp)
            val = validate_invoice(obj)
            tr = inv["truth"]
            ok = (
                val["base_imponible"] is not None and abs(val["base_imponible"] - tr["base_imponible"]) <= 0.01 and
                val["iva_eur"] is not None and abs(val["iva_eur"] - tr["iva_eur"]) <= 0.01 and
                val["irpf_eur"] is not None and abs(val["irpf_eur"] - tr["irpf_eur"]) <= 0.01 and
                val["total_eur"] is not None and abs(val["total_eur"] - tr["total_eur"]) <= 0.01
            )
            exact += int(ok)
            cuadra += int(val["cuadra"])
            rows.append({"id": inv["id"], "desc": inv["desc"], "ok": ok, "cuadra": val["cuadra"], "ms": ms})
        except Exception as err:
            rows.append({"id": inv["id"], "desc": inv["desc"], "ok": False, "cuadra": False, "ms": 0.0, "error": str(err)})
    avg_ms = round(sum(latencies) / len(latencies), 1) if latencies else 0.0
    return {"model": model, "exact": exact, "total": len(INVOICES), "accuracy_pct": round(exact / len(INVOICES) * 100, 1), "cuadra": cuadra, "avg_latency_ms": avg_ms, "rows": rows}

print("🧾 Evaluando 12 facturas anonimizadas de layout variado (IVA 4/10/21% + IRPF 0/7/15/19%)...")
results = [eval_model(m) for m in MODELS]
Path("vault/facturas_layout_variado_result.json").write_text(json.dumps({"results": results}, indent=2, ensure_ascii=False), encoding="utf-8")

print("\n| Modelo Local | Exactas (4/4) | Precisión | Cuadra (Base+IVA-IRPF=Total) | Latencia Media |")
print("| :--- | :---: | :---: | :---: | :---: |")
for r in results:
    print(f"| `{r['model']}` | {r['exact']}/{r['total']} | **{r['accuracy_pct']}%** | {r['cuadra']}/{r['total']} | {r['avg_latency_ms']} ms |")
