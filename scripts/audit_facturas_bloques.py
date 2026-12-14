import json, subprocess, urllib.request
from pathlib import Path

CASES = [
    (100.00, 21), (250.50, 21), (80.00, 10), (45.00, 4), (1200.00, 21),
    (340.20, 10), (15.50, 4), (620.00, 21), (95.00, 10), (500.00, 21),
    (180.00, 21), (72.40, 10), (30.00, 4), (890.00, 21), (410.00, 10),
    (125.00, 21), (60.00, 4), (315.50, 21), (220.00, 10), (999.00, 21),
]

def parse_num(val):
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        s = val.replace("EUR", "").replace("€", "").strip()
        s = s.replace(".", "").replace(",", ".") if "," in s and "." in s else s.replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return None
    return None

def run_invoice(model: str, idx: int, base: float, pct: int):
    iva = round(base * pct / 100.0, 2)
    total = round(base + iva, 2)
    b_s = f"{base:.2f}".replace(".", ",") if idx % 2 == 0 else f"{base:.2f}"
    i_s = f"{iva:.2f}".replace(".", ",") if idx % 2 == 0 else f"{iva:.2f}"
    t_s = f"{total:.2f}".replace(".", ",") if idx % 2 == 0 else f"{total:.2f}"
    text = (
        f"FACTURA N.º FAC-2026-{idx:03d} | Pedido Ref: {9000+idx} | Fecha: 14/12/2026\n"
        f"Proveedor: Servicios Técnicos Mediterráneo S.L. (NIF B65{100000+idx})\n"
        f"Base imponible: {b_s} EUR | Tipo IVA ({pct}%): {i_s} EUR | TOTAL A PAGAR: {t_s} EUR."
    )
    prompt = 'Extrae de la factura los importes numéricos en JSON con exactamente estas 3 claves: {"base_imponible": number, "iva_eur": number, "total_eur": number}.\n\n' + text
    payload = {"model": model, "prompt": prompt, "stream": False, "format": "json", "options": {"temperature": 0.236, "seed": 202612 + idx, "num_predict": 65}}
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            obj = json.loads(json.loads(r.read().decode("utf-8")).get("response", "{}"))
        b, i, t = parse_num(obj.get("base_imponible")), parse_num(obj.get("iva_eur")), parse_num(obj.get("total_eur"))
        coincide = (
            b is not None and abs(b - base) <= 0.01 and
            i is not None and abs(i - iva) <= 0.01 and
            t is not None and abs(t - total) <= 0.01
        )
        cuadra = (b is not None and i is not None and t is not None and abs((b + i) - t) <= 0.01)
        return {"delivered": True, "coincide": coincide, "cuadra": cuadra, "extracted": {"base": b, "iva": i, "total": t}, "truth": {"base": base, "iva": iva, "total": total}}
    except Exception:
        return {"delivered": False, "coincide": False, "cuadra": False, "extracted": None, "truth": {"base": base, "iva": iva, "total": total}}

rows, ratios, deliveries = [], [], []
for block in range(10):
    i1, i2 = block * 2 + 1, block * 2 + 2
    b1, p1 = CASES[i1 - 1]
    b2, p2 = CASES[i2 - 1]
    c_1 = run_invoice("oasis-crm:1.5b", i1, b1, p1)
    c_2 = run_invoice("oasis-crm:1.5b", i2, b2, p2)
    f_1 = run_invoice("oasis-flash:0.5b", i1, b1, p1)
    f_2 = run_invoice("oasis-flash:0.5b", i2, b2, p2)

    err_crm = ((0 if c_1["coincide"] else 1) + (0 if c_2["coincide"] else 1)) / 2.0
    err_fls = ((0 if f_1["coincide"] else 1) + (0 if f_2["coincide"] else 1)) / 2.0
    ratios.append(round((err_crm + 0.01) / (err_fls + 0.01), 6))
    deliveries.append(round(100.0 * ((1 if c_1["delivered"] else 0) + (1 if c_2["delivered"] else 0)) / 2.0, 1))

    for idx_f, c_res, f_res in [(i1, c_1, f_1), (i2, c_2, f_2)]:
        rows.append({"factura": f"FAC-2026-{idx_f:03d}", "truth": c_res["truth"], "oasis_crm_1_5b": c_res, "oasis_flash_0_5b": f_res})

Path("vault/facturas_es_20_detalle.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

prev = json.loads(Path("vault/facturas_es_6models_result.json").read_text(encoding="utf-8"))
prev["values"] = ratios
prev["delivery_pcts"] = deliveries
prev["block_design"] = "10_disjoint_blocks_of_2_invoices"
prev["detail_file"] = "vault/facturas_es_20_detalle.json"
Path("vault/facturas_es_6models_result.json").write_text(json.dumps(prev, indent=2, ensure_ascii=False), encoding="utf-8")

verdict_md = subprocess.check_output(["ovrp-audit", "verify", "vault/facturas_es_6models_result.json", "--prereg", "vault/preregistrations/facturas_es_6models_prereg.json", "--markdown"], text=True)
print(verdict_md)
