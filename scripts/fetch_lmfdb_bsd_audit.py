#!/usr/bin/env python3
"""Auditoría fuera de muestra (OVRP v2) contra la API pública de la LMFDB."""
import hashlib, json, math, urllib.parse, urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

API_BASE = "https://www.lmfdb.org/api/ec_curvedata/"
C_MAX = 2.3 / (math.log(10) ** 2)  # ≈ 0.4337 (prerregistrada)

def fetch_batch(params: dict, limit: int = 20) -> list:
    q = dict(params)
    q["_format"] = "json"
    q["_limit"] = str(limit)
    q["_fields"] = "lmfdb_label,conductor,rank,cm,torsion,torsion_structure,root_number"
    url = f"{API_BASE}?{urllib.parse.urlencode(q)}"
    req = urllib.request.Request(url, headers={"User-Agent": "Oasis-Sovereign-OVRP/2.5"})
    with urllib.request.urlopen(req, timeout=25) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data.get("data", [])

queries = [
    ("rank_0_ctrl", {"rank": "0"}),
    ("rank_1_ctrl", {"rank": "1"}),
    ("rank_2",      {"rank": "2"}),
    ("rank_3",      {"rank": "3"}),
    ("rank_4",      {"rank": "4"}),
    ("cm_any",      {"cm": {"$ne": 0}, "rank": {"$gte": 1}}),
]

all_curves = {}
errors = []
for name, params in queries:
    try:
        rows = fetch_batch(params, limit=25)
        for row in rows:
            lbl = row.get("lmfdb_label")
            if lbl and lbl not in all_curves:
                all_curves[lbl] = row
        print(f"  🌐 {name}: {len(rows)} curvas descargadas")
    except Exception as e:
        errors.append(f"{name}: {e}")
        print(f"  ⚠️ {name}: error ({e})")

curves = list(all_curves.values())
if not curves:
    print("❌ No se pudieron descargar curvas de LMFDB (revisa conexión o rate limit).")
    raise SystemExit(1)

# Guardar snapshot congelado + SHA-256
snap_path = Path("vault/lmfdb_bsd_sample.json")
snap_txt = json.dumps({"fetched_utc": datetime.now(timezone.utc).isoformat(), "count": len(curves), "data": curves}, indent=2, ensure_ascii=False)
snap_path.write_text(snap_txt, encoding="utf-8")
snap_sha = hashlib.sha256(snap_txt.encode("utf-8")).hexdigest()

# Auditoría de envolvente r <= C_MAX * ln(N) estratificada por familia
violations = []
by_cm = defaultdict(list)
by_tors = defaultdict(list)
by_root = defaultdict(list)

for c in curves:
    N = int(c.get("conductor", 1))
    r = int(c.get("rank", 0))
    ln_N = math.log(N) if N > 1 else 1e-9
    bound = C_MAX * ln_N
    kappa = r / ln_N if ln_N > 0 else 0.0
    if r > bound:
        violations.append({"label": c.get("lmfdb_label"), "N": N, "r": r, "bound": round(bound, 3), "kappa": round(kappa, 3)})
    by_cm["CM" if c.get("cm", 0) != 0 else "non-CM"].append(kappa)
    ts = str(c.get("torsion_structure", []))
    by_tors[ts].append(kappa)
    by_root[str(c.get("root_number", "?"))].append(kappa)

verdict = "CONFIRMADO" if len(violations) == 0 else "REFUTADO"
summary = {
    "source": "LMFDB API (ec_curvedata)",
    "snapshot_sha256": snap_sha,
    "n_curves": len(curves),
    "c_max_prereg": round(C_MAX, 4),
    "violations_count": len(violations),
    "violations": violations[:20],
    "verdict_envelope": verdict,
    "kappa_max_by_cm": {k: round(max(v), 4) for k, v in by_cm.items()},
    "kappa_max_by_root_number": {k: round(max(v), 4) for k, v in by_root.items()},
    "kappa_max_by_torsion_top": dict(sorted({k: round(max(v), 4) for k, v in by_tors.items()}.items(), key=lambda x: x[1], reverse=True)[:8]),
}
Path("vault/lmfdb_bsd_audit_verdict.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

print(f"\n🔎 Auditoría LMFDB (fuera de muestra) — {len(curves)} curvas únicas | SHA-256: {snap_sha[:16]}...")
print(f"   Envolvente r ≤ {C_MAX:.4f}·ln(N) -> **{verdict}** (violaciones: {len(violations)}/{len(curves)})")
print(f"   κ máx por CM      : {summary['kappa_max_by_cm']}")
print(f"   κ máx por w(E)    : {summary['kappa_max_by_root_number']}")
if violations:
    print("   Primeros contraejemplos:", violations[:5])
