import json, re, time, urllib.request
from pathlib import Path

MODELS = ["oasis-sovereign:1.5b", "oasis-flash:0.5b"]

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

def inject_ocr_noise(val: float, idx: int) -> str:
    s = f"{val:.2f}"
    # Alterna separadores europeos/anglosajones y mete erratas típicas de OCR
    if idx % 2 == 0:
        s = s.replace(".", ",")
    if idx % 3 == 0:
        s = s.replace("0", "O")
    if idx % 4 == 0:
        s = s.replace("1", "l")
    return s

def clean_ocr_text(raw: str) -> str:
    # 1. Re-unir saltos de línea partidos dentro de etiquetas fiscales
    s = re.sub(r"\s*\n\s*", " ", raw)
    # 2. Reparar O->0 y l/I->1 cuando están pegados a dígitos o separadores decimales
    s = re.sub(r"(?<=\d)[Oo](?=[\d.,\s])|(?<=[\s:+\-.,])[Oo](?=[\d.,])", "0", s)
    s = re.sub(r"(?<=\d)[lI](?=[\d.,\s])|(?<=[\s:+\-.,])[lI](?=[\d.,])", "1", s)
    # 3. Normalizar múltiples espacios
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s

def parse_num(val):
    if isinstance(val, (int, float)):
        return abs(float(val))
    if isinstance(val, str):
        s = val.replace("EUR", "").replace("€", "").replace("-", "").replace("+", "").strip()
        s = s.replace("O", "0").replace("o", "0").replace("l", "1")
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
    noisy = (
        f"BASE\nIMPONlBLE: {inject_ocr_noise(base, idx)} EUR | "
        f"IVA ({iva_p}%): +{inject_ocr_noise(iva, idx)} €\n"
        f"IRPF ({irpf_p}%): -{inject_ocr_noise(irpf, idx)} EUR | "
        f"TOTAL\nLIQUIDO: {inject_ocr_noise(total, idx)} €"
    )
    INVOICES.append({"id": idx, "noisy": noisy, "truth": {"base_imponible": base, "iva_eur": iva, "irpf_eur": irpf, "total_eur": total}})

FEW_SHOT = (
    "Ejemplo:\n"
    "Texto: BASE IMPONIBLE: 450,00 EUR | IVA (21%): +94,50 EUR | IRPF (15%): -67,50 EUR | TOTAL LÍQUIDO: 477,00 EUR.\n"
    'JSON: {"base_imponible": 450.0, "iva_eur": 94.5, "irpf_eur": 67.5, "total_eur": 477.0}\n\n'
)

def eval_suite(model: str, use_cleaner: bool):
    exact, cuadra_cnt, delivered = 0, 0, 0
    latencies = []
    for inv in INVOICES:
        src = clean_ocr_text(inv["noisy"]) if use_cleaner else inv["noisy"]
        prompt = (
            "Extrae los 4 importes fiscales positivos en JSON con claves exactas "
            '{"base_imponible": number, "iva_eur": number, "irpf_eur": number, "total_eur": number}.\n\n'
            + FEW_SHOT
            + f"Texto:\n{src}\nJSON:"
        )
        payload = {"model": model, "prompt": prompt, "stream": False, "format": "json", "options": {"temperature": 0.236, "seed": 202688 + inv["id"], "num_predict": 120}}
        req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                obj = json.loads(json.loads(r.read().decode("utf-8")).get("response", "{}"))
            latencies.append(round((time.perf_counter() - t0) * 1000, 1))
            delivered += 1
            b, i, r_irpf, t = parse_num(obj.get("base_imponible")), parse_num(obj.get("iva_eur")), parse_num(obj.get("irpf_eur")), parse_num(obj.get("total_eur"))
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
        except Exception as err:
            print(f"  ⚠️ [{model}] FP-OCR-{inv['id']:03d}: {err}")
    avg_ms = round(sum(latencies) / len(latencies), 1) if latencies else 0.0
    return {"model": model, "cleaner": use_cleaner, "exact": exact, "accuracy_pct": exact * 5.0, "cuadra": cuadra_cnt, "delivered": delivered, "avg_latency_ms": avg_ms}

print("🧾 Evaluando estrés OCR ruidoso (O/0, l/1, saltos de línea partidos)...")
out = []
for m in MODELS:
    raw_res = eval_suite(m, False)
    cln_res = eval_suite(m, True)
    print(f"   -> {m} | Sin saneador OCR: {raw_res['exact']}/20 ({raw_res['accuracy_pct']}%) | Con saneador OCR: {cln_res['exact']}/20 ({cln_res['accuracy_pct']}%)")
    out.extend([raw_res, cln_res])

Path("vault/facturas_irpf_ocr_result.json").write_text(json.dumps({"results": out}, indent=2, ensure_ascii=False), encoding="utf-8")

print("\n| Modelo Local | Saneador OCR Regex | Exactas (4/4 IRPF) | Precisión | Cuadra | Latencia Media |")
print("| :--- | :---: | :---: | :---: | :---: | :---: |")
for r in out:
    print(f"| `{r['model']}` | {'SÍ' if r['cleaner'] else 'NO'} | {r['exact']}/20 | **{r['accuracy_pct']}%** | {r['cuadra']}/20 | {r['avg_latency_ms']} ms |")
