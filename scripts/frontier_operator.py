#!/usr/bin/env python3
"""Operador Frontera v1.1 (stdlib puro):
- Excluye ejes categóricos de las transiciones.
- Verifica adyacencia estricta (axis_order consecutivo).
- Guarda operator_sha256 completo (64 hex chars).
- Incluye 4 tests obligatorios con --test-seeded-error.
"""
import hashlib, json, sys
from pathlib import Path

REQUIRED = {
    "schema_version", "cell_id", "study_id", "env_level", "independence",
    "retrospective", "axis_name", "axis_type", "axis_value", "axis_order",
    "comparator", "metric_def", "delta_min", "estimate",
    "ci_low", "ci_high", "interval_type", "verdict", "ots_status"
}
VALID_ENV = {"1_sim", "2_local", "3_lan", "4_wan"}
VALID_IND = {"original", "reproduction", "independent_replication"}
VALID_AXT = {"ordered", "categorical"}
VALID_ITV = {"deterministic", "ci_95", "bonferroni_simultaneous"}
VALID_VER = {"CONFIRMADO", "REFUTADO", "NO_CONCLUYENTE", "EMPATE"}
VALID_OTS = {"pending", "anchored", "absent"}

def validate_cell(cell: dict, idx: int) -> list[str]:
    missing = REQUIRED - set(cell.keys())
    if missing:
        return [f"línea {idx}: faltan campos {sorted(missing)}"]
    errs = []
    if cell["env_level"] not in VALID_ENV:
        errs.append(f"línea {idx} ({cell['cell_id']}): env_level inválido")
    if cell["independence"] not in VALID_IND:
        errs.append(f"línea {idx} ({cell['cell_id']}): independence inválido")
    if cell["axis_type"] not in VALID_AXT:
        errs.append(f"línea {idx} ({cell['cell_id']}): axis_type inválido")
    if cell["interval_type"] not in VALID_ITV:
        errs.append(f"línea {idx} ({cell['cell_id']}): interval_type inválido")
    if cell["verdict"] not in VALID_VER:
        errs.append(f"línea {idx} ({cell['cell_id']}): verdict inválido")
    if cell["ots_status"] not in VALID_OTS:
        errs.append(f"línea {idx} ({cell['cell_id']}): ots_status inválido")
    lo, hi, delta = cell["ci_low"], cell["ci_high"], cell["delta_min"]
    if lo > hi:
        errs.append(f"línea {idx} ({cell['cell_id']}): ci_low ({lo}) > ci_high ({hi})")
    if cell["verdict"] == "CONFIRMADO" and not (lo > delta):
        errs.append(f"línea {idx} ({cell['cell_id']}): CONFIRMADO exige ci_low ({lo}) > delta_min ({delta})")
    if cell["verdict"] == "REFUTADO" and not (hi <= delta):
        errs.append(f"línea {idx} ({cell['cell_id']}): REFUTADO exige ci_high ({hi}) <= delta_min ({delta})")
    return errs

def compute_frontiers(cells: list[dict], op_sha: str) -> list[dict]:
    by_group = {}
    for c in cells:
        if c["axis_type"] != "ordered":
            continue
        key = (c["study_id"], c["env_level"], c["axis_name"])
        by_group.setdefault(key, []).append(c)
    transitions = []
    for (study_id, env, axis), grp in by_group.items():
        grp_sorted = sorted(grp, key=lambda x: x["axis_order"])
        for a, b in zip(grp_sorted, grp_sorted[1:]):
            if b["axis_order"] - a["axis_order"] != 1:
                continue  # solo pares estrictamente adyacentes
            va, vb = a["verdict"], b["verdict"]
            if {va, vb} == {"CONFIRMADO", "REFUTADO"}:
                status = "TRANSICION_RESUELTA"
            elif "NO_CONCLUYENTE" in (va, vb):
                status = "ZONA_PENDIENTE"
            else:
                continue
            transitions.append({
                "study_id": study_id, "env_level": env, "axis_name": axis,
                "cell_a": a["cell_id"], "cell_b": b["cell_id"],
                "pair": [a["axis_value"], b["axis_value"]],
                "verdicts": [va, vb], "status": status,
                "operator_sha256": op_sha,
            })
    return transitions

def run_self_tests(cells: list[dict], op_sha: str) -> None:
    # 1. CONFIRMADO -> REFUTADO en eje ordenado adyacente
    p65 = [c for c in cells if c["study_id"] == "PAPER65_FIBONACCI_COLLISION"]
    t1 = compute_frontiers(p65, op_sha)
    assert len(t1) == 1 and t1[0]["status"] == "TRANSICION_RESUELTA", "Fallo test 1 (C->R)"
    # 2. Categórico nunca genera transición
    cat = [c for c in cells if c["axis_type"] == "categorical"]
    assert compute_frontiers(cat, op_sha) == [], "Fallo test 2 (categórico)"
    # 3. CONFIRMADO -> NO_CONCLUYENTE genera ZONA_PENDIENTE
    c_ok = dict(p65[0])
    c_nc = dict(p65[1], verdict="NO_CONCLUYENTE", ci_low=0.95, ci_high=1.01)
    t3 = compute_frontiers([c_ok, c_nc], op_sha)
    assert len(t3) == 1 and t3[0]["status"] == "ZONA_PENDIENTE", "Fallo test 3 (NO_CONCLUYENTE)"
    # 4. Error sembrado detectado
    bad = dict(p65[0], cell_id="SEEDED_BAD", verdict="CONFIRMADO", ci_low=0.89)
    assert validate_cell(bad, 999), "Fallo test 4 (error sembrado)"
    print("✅ 4/4 tests SUPERADOS: (1) C->R, (2) categórico excluido, (3) ZONA_PENDIENTE, (4) error sembrado.")

def main():
    reg_path = Path("vault/frontier/frontier_registry.jsonl")
    op_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    cells, errors = [], []
    for i, line in enumerate(reg_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        c = json.loads(line)
        errors.extend(validate_cell(c, i))
        cells.append(c)

    if "--test-seeded-error" in sys.argv:
        run_self_tests(cells, op_sha)
        return

    if errors:
        raise SystemExit("❌ Errores de contrato:\n  - " + "\n  - ".join(errors))

    transitions = compute_frontiers(cells, op_sha)
    Path("vault/frontier/transitions_log.jsonl").write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in transitions) + ("\n" if transitions else ""),
        encoding="utf-8"
    )
    print(f"🗺️  Frontier Operator v1.1 — {len(cells)} celdas válidas | op_sha: {op_sha[:12]}… (64 chars en log)")
    print(f"   Transiciones resueltas (solo ejes ordered adyacentes): {len(transitions)}")
    for t in transitions:
        print(f"   - [{t['status']}] {t['study_id']} ({t['axis_name']} {t['pair'][0]} → {t['pair'][1]}): {t['verdicts'][0]} → {t['verdicts'][1]}")

if __name__ == "__main__":
    main()
