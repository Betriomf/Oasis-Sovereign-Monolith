#!/usr/bin/env python3
"""Auditoría falsable OVRP v2 de la hipótesis Oasis BSD: r ≈ 0.809 * log10(N) y cota 0.434 * ln(N)."""
import json
import math
from pathlib import Path

# Curvas emblemáticas LMFDB + rangos crecientes (N = conductor aproximado o exacto de catálogo)
CURVES = [
    {"label": "11.a1",     "N": 11,      "r": 0},
    {"label": "37.a1",     "N": 37,      "r": 1},
    {"label": "389.a1",    "N": 389,     "r": 2},
    {"label": "5077.a1",   "N": 5077,    "r": 3},
    {"label": "234446.a1", "N": 234446,  "r": 4},
    {"label": "19047851",  "N": 19047851,"r": 5},
    {"label": "5187563742","N": 5187563742, "r": 6},
]

ALPHA = 0.809          # 2.3 * phi / (2 * ln(10)) ≈ 0.8089
C_MAX = 2.3 / (math.log(10) ** 2)  # ≈ 0.4337

rows = []
hits_tol_05 = 0
bound_ok = 0

for c in CURVES:
    N, r = c["N"], c["r"]
    log10_N = math.log10(N)
    ln_N = math.log(N)
    r_pred = ALPHA * log10_N
    r_max = C_MAX * ln_N
    kappa_10 = r / log10_N if log10_N > 0 else 0.0
    kappa_ln = r / ln_N if ln_N > 0 else 0.0
    err = abs(r_pred - r)
    in_tol = err <= 0.5
    under_bound = r <= r_max
    hits_tol_05 += int(in_tol)
    bound_ok += int(under_bound)
    rows.append({
        "label": c["label"],
        "N": N,
        "r_real": r,
        "r_pred_0809": round(r_pred, 3),
        "err_abs": round(err, 3),
        "r_max_0434": round(r_max, 3),
        "under_bound": under_bound,
        "kappa_log10": round(kappa_10, 3),
        "kappa_ln": round(kappa_ln, 3),
    })

# Criterio falsable OVRP v2: si >= 80% acierta en +-0.5 -> CONFIRMADO; si no -> REFUTADO
ratio = hits_tol_05 / len(CURVES)
verdict = "CONFIRMADO" if ratio >= 0.80 else "REFUTADO"

out = {
    "hypothesis": "r ≈ 0.809 * log10(N) (tolerancia ±0.5) sobre curvas LMFDB",
    "alpha": ALPHA,
    "c_max_ln": round(C_MAX, 4),
    "hits_tol_05": f"{hits_tol_05}/{len(CURVES)}",
    "under_bound_0434": f"{bound_ok}/{len(CURVES)}",
    "verdict": verdict,
    "rows": rows,
}
Path("vault/bsd_oasis_audit_verdict.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

print(f"🔎 Auditoría OVRP v2 — Veredicto fórmula lineal (0.809·log10 N): **{verdict}** ({hits_tol_05}/{len(CURVES)} en ±0.5)")
print(f"   Cota superior (0.434·ln N): {bound_ok}/{len(CURVES)} curvas por debajo\n")
print("| Curva | N | r real | 0.809·log₁₀(N) | Error | 0.434·ln(N) | κ (log₁₀) | κ (ln) | ¿Bajo cota? |")
print("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
for row in rows:
    print(f"| `{row['label']}` | {row['N']} | {row['r_real']} | {row['r_pred_0809']} | {row['err_abs']} | {row['r_max_0434']} | {row['kappa_log10']} | {row['kappa_ln']} | {'SÍ' if row['under_bound'] else 'NO'} |")
