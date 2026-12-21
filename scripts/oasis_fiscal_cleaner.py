"""Módulo reutilizable de limpieza OCR y validación contable IRPF/IVA (Oasis Sovereign Monolith)."""
import re
from typing import Optional

def clean_ocr_text(raw: str) -> str:
    """Normaliza saltos partidos y repara erratas típicas de OCR (O->0, l/I->1) pegadas a dígitos."""
    s = re.sub(r"\s*\n\s*", " ", raw)
    s = re.sub(r"(?<=\d)[Oo](?=[\d.,\s])|(?<=[\s:+\-.,])[Oo](?=[\d.,])", "0", s)
    s = re.sub(r"(?<=\d)[lI](?=[\d.,\s])|(?<=[\s:+\-.,])[lI](?=[\d.,])", "1", s)
    return re.sub(r"\s{2,}", " ", s).strip()

def parse_num(val) -> Optional[float]:
    """Convierte importes en formato europeo o anglosajón a float positivo."""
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

def validate_invoice(obj: dict, tol: float = 0.01) -> dict:
    """Valida el cuadre contable: Base + IVA - IRPF == Total."""
    b = parse_num(obj.get("base_imponible"))
    i = parse_num(obj.get("iva_eur"))
    r = parse_num(obj.get("irpf_eur", 0.0))
    t = parse_num(obj.get("total_eur"))
    ok = (
        b is not None and i is not None and r is not None and t is not None
        and abs((b + i - r) - t) <= tol
    )
    return {"base_imponible": b, "iva_eur": i, "irpf_eur": r, "total_eur": t, "cuadra": ok}


def canonicalize_invoice_line(raw: str) -> str:
    """Limpia OCR, normaliza importes y reordena a: BASE | IVA | IRPF | TOTAL."""
    s = clean_ocr_text(raw)
    patterns = {
        "BASE IMPONIBLE": r"(?:BASE\s*IMPONIBLE|Subtotal\s*Base|Importe\s*Base|BASE)\s*:?\s*([+-]?[\d.,]+)",
        "IVA": r"(?:Cuota\s*IVA|IVA)\s*(?:\([^)]*\)|\d+%)?\s*:?\s*([+-]?[\d.,]+)",
        "IRPF": r"(?:Retenci[oó]n\s*IRPF|Ret\.\s*IRPF|IRPF)\s*(?:\([^)]*\)|\d+%)?\s*:?\s*([+-]?[\d.,]+)",
        "TOTAL": r"(?:TOTAL\s*L[ÍI]QUIDO|TOTAL\s*A\s*PAGAR|TOTAL\s*FACTURA|TOTAL)\s*:?\s*([+-]?[\d.,]+)",
    }
    parts = []
    for label, pat in patterns.items():
        m = re.search(pat, s, flags=re.I)
        if m:
            num = parse_num(m.group(1))
            if num is not None:
                parts.append(f"{label}: {num:.2f} EUR")
    return " | ".join(parts) if len(parts) >= 3 else s

if __name__ == "__main__":
    sample = "BASE\nIMPONlBLE: 45O,00 EUR | IVA (21%): +94,5O €\nIRPF (15%): -67,50 EUR | TOTAL\nLIQUIDO: 477,00 €"
    print("Limpio:", clean_ocr_text(sample))
    print("Validación:", validate_invoice({"base_imponible": "45O,00", "iva_eur": "94,5O", "irpf_eur": "67,50", "total_eur": "477,00"}))
