#!/usr/bin/env python3
"""Compara ajuste de envolvente en curvas récord: c1 * ln(N) vs c2 * ln(N) / ln(ln(N)) (forma de Brumer)."""
import json, math
from pathlib import Path

# Curvas récord de menor conductor por rango (r = 1..6)
RECORDS = [
    {"label": "37.a1",      "N": 37,         "r": 1},
    {"label": "389.a1",     "N": 389,        "r": 2},
    {"label": "5077.a1",    "N": 5077,       "r": 3},
    {"label": "234446.a1",  "N": 234446,     "r": 4},
    {"label": "19047851",   "N": 19047851,   "r": 5},
    {"label": "5187563742", "N": 5187563742, "r": 6},
]

def fit_scale(xs, ys):
    return sum(x * y for x, y in zip(xs, ys)) / sum(x * x for x in xs)

def rmse(preds, ys):
    return math.sqrt(sum((p - y) ** 2 for p, y in zip(preds, ys)) / len(ys))

r_vals = [c["r"] for c in RECORDS]
x_lin = [math.log(c["N"]) for c in RECORDS]
x_bru = [math.log(c["N"]) / math.log(math.log(c["N"])) for c in RECORDS]

c_lin = fit_scale(x_lin, r_vals)
c_bru = fit_scale(x_bru, r_vals)

rmse_lin = rmse([c_lin * x for x in x_lin], r_vals)
rmse_bru = rmse([c_bru * x for x in x_bru], r_vals)
winner = "BRUMER (ln N / ln ln N)" if rmse_bru < rmse_lin else "LINEAL (ln N)"

out = {
    "n_records": len(RECORDS),
    "c_linear_fit": round(c_lin, 4),
    "rmse_linear": round(rmse_lin, 4),
    "c_brumer_fit": round(c_bru, 4),
    "rmse_brumer": round(rmse_bru, 4),
    "winner": winner,
    "c_oasis_prereg": round(2.3 / (math.log(10) ** 2), 4),
}
Path("vault/bsd_bounds_compare_result.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

print(f"📊 Comparativa de forma de cota en curvas récord (r=1..6):")
print(f"   - Lineal  c1·ln(N)             : c1 = {c_lin:.4f} | RMSE = {rmse_lin:.4f}")
print(f"   - Brumer  c2·ln(N)/ln(ln(N))   : c2 = {c_bru:.4f} | RMSE = {rmse_bru:.4f}")
print(f"   - Ganador (menor RMSE)         : **{winner}**")
