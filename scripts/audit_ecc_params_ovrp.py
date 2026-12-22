#!/usr/bin/env python3
"""Baseline reproducible (OVRP v2) de verificación de parámetros ECC.
- Curvas estándar: constantes de SEC 2, FIPS 186-4 y RFC 7748.
- Controles sintéticos (F_11): conteo real de puntos #E(F_p) por fuerza bruta desde (a, b).
"""
import hashlib, json
from pathlib import Path

def count_points_fp(p: int, a: int, b: int) -> int:
    """Cuenta exactamente #E(F_p) incluyendo el punto al infinito para y^2 = x^3 + ax + b (mod p)."""
    count = 1  # punto al infinito O
    for x in range(p):
        rhs = (x * x * x + a * x + b) % p
        if rhs == 0:
            count += 1
        elif pow(rhs, (p - 1) // 2, p) == 1:
            count += 2
    return count

STANDARD_CURVES = [
    {
        "name": "secp256k1",
        "group": "standard",
        "source": "SEC 2 v2.0",
        "equation": "y^2 = x^3 + 7 (mod p)",
        "p": 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F,
        "n": 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141,
        "h": 1,
        "twist_note": "requires point validation on Weierstrass form",
    },
    {
        "name": "NIST_P256",
        "group": "standard",
        "source": "FIPS 186-4",
        "equation": "y^2 = x^3 - 3x + b (mod p)",
        "p": 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF,
        "n": 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551,
        "h": 1,
        "twist_note": "requires point validation on Weierstrass form",
    },
    {
        "name": "Curve25519",
        "group": "standard",
        "source": "RFC 7748",
        "equation": "y^2 = x^3 + 486662x^2 + x (mod p)",
        "p": (1 << 255) - 19,
        "n": (1 << 252) + 0x14DEF9DEA2F79CD65812631A5CF5D3ED,
        "h": 8,
        "twist_note": "twist-secure Montgomery curve (scalar clamping recommended)",
    },
]

SYNTHETIC_CONTROLS = [
    {
        "name": "Test_Anomalous_F11",
        "group": "synthetic_control",
        "source": "computed_from_equation",
        "p": 11, "a": 1, "b": 5,  # y^2 = x^3 + x + 5 mod 11 -> #E = 11, t = 1 (anómala real)
        "h": 1,
        "twist_note": "computed via brute force over F_11",
    },
    {
        "name": "Test_Supersingular_F11",
        "group": "synthetic_control",
        "source": "computed_from_equation",
        "p": 11, "a": 0, "b": 1,  # y^2 = x^3 + 1 mod 11 -> #E = 12, t = 0
        "h": 1,
        "twist_note": "computed via brute force over F_11",
    },
]

results = []
standards_ok = True
controls_flagged = True

for c in STANDARD_CURVES:
    p, n, h = c["p"], c["n"], c["h"]
    order = n * h
    t = p + 1 - order
    twist_order = p + 1 + t
    non_supersingular = (t % p) != 0
    non_anomalous = order != p
    cofactor_and_size = (h <= 8) and (n >= (1 << 220))
    all_pass = non_supersingular and non_anomalous and cofactor_and_size
    if not all_pass:
        standards_ok = False
    results.append({
        "name": c["name"], "group": c["group"], "source": c["source"],
        "equation": c["equation"], "computed_order": False,
        "p_bits": p.bit_length(), "n_bits": n.bit_length(), "cofactor_h": h,
        "order": str(order), "frobenius_trace_t": str(t),
        "non_supersingular": non_supersingular, "non_anomalous": non_anomalous,
        "cofactor_and_size_ok": cofactor_and_size, "passed_all": all_pass,
        "twist_order_bits": twist_order.bit_length(), "note": c["twist_note"],
    })

for c in SYNTHETIC_CONTROLS:
    p, a, b, h = c["p"], c["a"], c["b"], c["h"]
    order = count_points_fp(p, a, b)
    t = p + 1 - order
    twist_order = p + 1 + t
    non_supersingular = (t % p) != 0
    non_anomalous = order != p
    cofactor_and_size = (h <= 8) and (order >= (1 << 220))
    all_pass = non_supersingular and non_anomalous and cofactor_and_size
    if all_pass:
        controls_flagged = False
    results.append({
        "name": c["name"], "group": c["group"], "source": c["source"],
        "equation": f"y^2 = x^3 + {a}x + {b} (mod {p})", "computed_order": True,
        "p_bits": p.bit_length(), "n_bits": order.bit_length(), "cofactor_h": h,
        "order": str(order), "frobenius_trace_t": str(t),
        "non_supersingular": non_supersingular, "non_anomalous": non_anomalous,
        "cofactor_and_size_ok": cofactor_and_size, "passed_all": all_pass,
        "twist_order_bits": twist_order.bit_length(), "note": c["twist_note"],
    })

verdict = "CONFIRMADO" if (standards_ok and controls_flagged) else "REFUTADO"
out_data = {
    "protocol": "OVRP v2",
    "verdict": verdict,
    "standards_all_pass": standards_ok,
    "synthetic_controls_all_flagged": controls_flagged,
    "results": results,
}
out_txt = json.dumps(out_data, indent=2, ensure_ascii=False) + "\n"
Path("vault/ecc_audit_verdict.json").write_text(out_txt, encoding="utf-8")
sha = hashlib.sha256(out_txt.encode("utf-8")).hexdigest()

print(f"🔐 Auditoría ECC OVRP v2 — Veredicto: **{verdict}** | SHA-256: {sha[:16]}...\n")
print("| Curva | Fuente | #E | t | No supersing. | No anómala | Cota h,n | ¿Pasa? |")
print("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |")
for r in results:
    ord_disp = r["order"] if r["computed_order"] else f"~2^{r['p_bits']}"
    t_disp = r["frobenius_trace_t"] if r["computed_order"] else f"{r['frobenius_trace_t'][:8]}…"
    print(f"| `{r['name']}` | {r['source']} | {ord_disp} | {t_disp} | {'SÍ' if r['non_supersingular'] else 'NO'} | {'SÍ' if r['non_anomalous'] else 'NO'} | {'SÍ' if r['cofactor_and_size_ok'] else 'NO'} | {'SÍ' if r['passed_all'] else 'NO'} |")
