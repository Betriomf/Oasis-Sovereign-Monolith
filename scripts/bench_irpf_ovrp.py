import json, subprocess, time, urllib.request
from pathlib import Path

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
        s = val.replace("EUR", "").replace("€", "").replace("-", "").strip()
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
    text = (
        f"FACTURA FP-2026-{idx:03d} | Ref: CT-{7000+idx}\n"
        f"Línea 1: {fmt_es(l1, idx)} EUR | Línea 2: {fmt_es(l2, idx)} EUR | Dto ({dto_p}%): -{fmt_es(dto, idx)} EUR\n"
        f"BASE IMPONIBLE: {fmt_es(base, idx)} EUR | IVA ({iva_p}%): +{fmt_es(iva, idx)} EUR | "
        f"IRPF ({irpf_p}%): -{fmt_es(irpf, idx)} EUR | TOTAL LÍQUIDO: {fmt_es(total, idx)} EUR."
    )
    INVOICES.append({"id": idx, "text": text, "truth": {"base_imponible": base, "iva_eur": iva, "irpf_eur": irpf, "total_eur": total}})

def eval_one(model, inv):
    schema_hint = '{"base_imponible": number, "iva_eur": number, "irpf_eur": number, "total_eur": number}'
    prompt = f"Extrae los 4 importes finales en JSON positivo con claves {schema_hint}:\n\n{inv['text']}"
    payload = {"model": model, "prompt": prompt, "stream": False, "format": "json", "options": {"temperature": 0.236, "seed": 202699 + inv["id"], "num_predict": 85}}
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            obj = json.loads(json.loads(r.read().decode("utf-8")).get("response", "{}"))
        ms = round((time.perf_counter() - t0) * 1000, 1)
        b, i, r_irpf, t = parse_num(obj.get("base_imponible")), parse_num(obj.get("iva_eur")), parse_num(obj.get("irpf_eur")), parse_num(obj.get("total_eur"))
        tr = inv["truth"]
        coincide = (
            b is not None and abs(b - tr["base_imponible"]) <= 0.01 and
            i is not None and abs(i - tr["iva_eur"]) <= 0.01 and
            r_irpf is not None and abs(r_irpf - tr["irpf_eur"]) <= 0.01 and
            t is not None and abs(t - tr["total_eur"]) <= 0.01
        )
        cuadra = (b is not None and i is not None and r_irpf is not None and t is not None and abs((b + i - r_irpf) - t) <= 0.01)
        return {"delivered": True, "coincide": coincide, "cuadra": cuadre, "ms": ms, "extracted": {"base_imponible": b, "iva_eur": i, "irpf_eur": r_irpf, "total_eur": t}}
    except Exception:
        return {"delivered": False, "coincide": False, "cuadra": False, "ms": 0.0, "extracted": None}

print("🧾 Evaluando 20 facturas complejas (IRPF + descuentos) en 10 bloques disjuntos...")
detail, ratios, deliveries = [], [], []
crm_ok, fls_ok, crm_ms, fls_ms = 0, 0, [], []

for blk in range(10):
    inv1, inv2 = INVOICES[blk * 2], INVOICES[blk * 2 + 1]
    c1, c2 = eval_one("oasis-crm:1.5b", inv1), eval_one("oasis-crm:1.5b", inv2)
    f1, f2 = eval_one("oasis-flash:0.5b", inv1), eval_one("oasis-flash:0.5b", inv2)
    crm_ok += int(c1["coincide"]) + int(c2["coincide"])
    fls_ok += int(f1["coincide"]) + int(f2["coincide"])
    crm_ms.extend([c1["ms"], c2["ms"]])
    fls_ms.extend([f1["ms"], f2["ms"]])
    err_c = ((0 if c1["coincide"] else 1) + (0 if c2["coincide"] else 1)) / 2.0
    err_f = ((0 if f1["coincide"] else 1) + (0 if f2["coincide"] else 1)) / 2.0
    ratios.append(round((err_c + 0.01) / (err_f + 0.01), 6))
    deliveries.append(round(100.0 * (int(c1["delivered"]) + int(c2["delivered"])) / 2.0, 1))
    for inv, cr, fl in [(inv1, c1, f1), (inv2, c2, f2)]:
        detail.append({"factura": f"FP-2026-{inv['id']:03d}", "truth": inv["truth"], "oasis_crm_1_5b": cr, "oasis_flash_0_5b": fl})

Path("vault/facturas_complejas_irpf_detalle.json").write_text(json.dumps(detail, indent=2, ensure_ascii=False), encoding="utf-8")
res_path = Path("vault/facturas_complejas_irpf_result.json")
res_path.write_text(json.dumps({
    "experiment": "FACTURAS_ES_COMPLEJAS_IRPF_OVRP_V2_1",
    "treatment_model": "oasis-crm:1.5b",
    "control_model": "oasis-flash:0.5b",
    "crm_exact": crm_ok,
    "flash_exact": fls_ok,
    "crm_avg_ms": round(sum(crm_ms)/len(crm_ms), 1),
    "flash_avg_ms": round(sum(fls_ms)/len(fls_ms), 1),
    "values": ratios,
    "threshold": 0.50,
    "direction": "less_than",
    "has_internal_control": True,
    "delivery_pcts": deliveries,
    "min_delivery_pct": 95.0
}, indent=2, ensure_ascii=False), encoding="utf-8")

verdict_raw = subprocess.check_output(["ovrp-audit", "verify", str(res_path), "--prereg", "vault/preregistrations/facturas_complejas_irpf_prereg.json"], text=True)
Path("vault/facturas_complejas_irpf_verdict.json").write_text(verdict_raw, encoding="utf-8")
v = json.loads(verdict_raw)
print(f"\n📊 Global IRPF: oasis-crm:1.5b = {crm_ok}/20 ({crm_ok*5}%) | oasis-flash:0.5b = {fls_ok}/20 ({fls_ok*5}%)")
print("🛡️ Veredicto OVRP v2.1:", v["verdict"], "| IC95:", v["bootstrap_ci95"])
