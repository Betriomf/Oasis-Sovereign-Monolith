#!/usr/bin/env python3
"""Operador Frontera v1 (stdlib puro): valida celdas, detecta errores sembrados y calcula F(G, A, v)."""
import hashlib, json, sys
from pathlib import Path

REQUIRED = {
    "cell_id", "study_id", "env_level", "independence", "retrospective",
    "axis_name", "axis_value", "axis_order", "comparator",
    "delta_min", "estimate", "ci_low", "ci_high", "verdict", "ots_status"
}
VALID_ENV = {"1_sim", "2_local", "3_lan", "4_wan"}
VALID_IND = {"original", "reproduction", "independent_replication"}
VALID_VER = {"CONFIRMADO", "REFUTADO", "NO_CONCLUYENTE", "EMPATE"}
VALID_OTS = {"pending", "anchored", "absent"}

def validate_cell(cell: dict, idx: int) -> list[str]:
    errs = []
    missing = REQUIRED - set(cell.keys())
    if missing:
        return [f"línea {idx}: faltan campos {sorted(missing)}"]
    if cell["env_level"] not in VALID_ENV:
        errs.append(f"línea {idx} ({cell['cell_id']}): env_level inválido '{cell['env_level']}'")
    if cell["independence"] not in VALID_IND:
        errs.append(f"línea {idx} ({cell['cell_id']}): independence inválido '{cell['independence']}'")
    if cell["verdict"] not in VALID_VER:
        errs.append(f"línea {idx} ({cell['cell_id']}): verdict inválido '{cell['verdict']}'")
    if cell["ots_status"] not in VALID_OTS:
        errs.append(f"línea {idx} ({cell['cell_id']}): ots_status inválido '{cell['ots_status']}'")
    lo, hi, delta = cell["ci_low"], cell["ci_high"], cell["delta_min"]
    if lo > hi:
        errs.append(f"línea {idx} ({cell['cell_id']}): intervalo inválido ci_low ({lo}) > ci_high ({hi})")
    # Regla de consistencia del contrato Frontera:
    if cell["verdict"] == "CONFIRMADO" and not (lo > delta):
        errs.append(f"línea {idx} ({cell['cell_id']}): contrato violado — CONFIRMADO exige ci_low ({lo}) > delta_min ({delta})")
    if cell["verdict"] == "REFUTADO" and not (hi <= delta):
        errs.append(f"línea {idx} ({cell['cell_id']}): contrato violado — REFUTADO exige ci_high ({hi}) <= delta_min ({delta})")
    return errs

def compute_frontiers(cells: list[dict]) -> list[dict]:
    by_group = {}
    for c in cells:
        key = (c["study_id"], c["env_level"], c["axis_name"])
        by_group.setdefault(key, []).append(c)
    transitions = []
    for (study_id, env, axis), grp in by_group.items():
        grp_sorted = sorted(grp, key=lambda x: x["axis_order"])
        for a, b in zip(grp_sorted, grp_sorted[1:]):
            va, vb = a["verdict"], b["verdict"]
            if {va, vb} == {"CONFIRMADO", "REFUTADO"}:
                status = "TRANSICION_RESUELTA"
            elif "NO_CONCLUYENTE" in (va, vb):
                status = "ZONA_PENDIENTE"
            else:
                status = "SIN_BORDE"
            if status != "SIN_BORDE":
                transitions.append({
                    "study_id": study_id,
                    "env_level": env,
                    "axis_name": axis,
                    "cell_a": a["cell_id"],
                    "cell_b": b["cell_id"],
                    "pair": [a["axis_value"], b["axis_value"]],
                    "verdicts": [va, vb],
                    "status": status,
                })
    return transitions

def main():
    reg_path = Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else Path("vault/frontier/frontier_registry.jsonl")
    test_seeded = "--test-seeded-error" in sys.argv
    raw = reg_path.read_text(encoding="utf-8").strip().splitlines()
    cells, errors = [], []
    for i, line in enumerate(raw, 1):
        if not line.strip():
            continue
        cell = json.loads(line)
        errs = validate_cell(cell, i)
        errors.extend(errs)
        cells.append(cell)

    if test_seeded:
        bad = dict(cells[0])
        bad["cell_id"] = "SEEDED_BAD_CELL"
        bad["verdict"] = "CONFIRMADO"
        bad["ci_low"] = bad["delta_min"] - 0.1
        seeded_errs = validate_cell(bad, 999)
        if seeded_errs:
            print(f"✅ Test del error sembrado SUPERADO — detectado: {seeded_errs[0]}")
            sys.exit(0)
        print("❌ FALLO: el error sembrado NO fue detectado.")
        sys.exit(1)

    if errors:
        print("❌ Errores de contrato detectados:")
        for e in errors:
            print(f"   - {e}")
        sys.exit(1)

    transitions = compute_frontiers(cells)
    out_log = Path("vault/frontier/transitions_log.jsonl")
    out_log.write_text("\n".join(json.dumps(t, ensure_ascii=False) for t in transitions) + ("\n" if transitions else ""), encoding="utf-8")
    reg_sha = hashlib.sha256(reg_path.read_bytes()).hexdigest()

    print(f"🗺️  Frontier Operator v1 — {len(cells)} celdas válidas | SHA-256: {reg_sha[:16]}...")
    print(f"   Transiciones resueltas : {sum(1 for t in transitions if t['status'] == 'TRANSICION_RESUELTA')}")
    print(f"   Zonas pendientes       : {sum(1 for t in transitions if t['status'] == 'ZONA_PENDIENTE')}")
    for t in transitions:
        print(f"   - [{t['status']}] {t['study_id']} ({t['axis_name']} {t['pair'][0]} → {t['pair'][1]}): {t['verdicts'][0]} → {t['verdicts'][1]}")

if __name__ == "__main__":
    main()
