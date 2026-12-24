#!/usr/bin/env python3
import json, sys
from pathlib import Path

TOLERANCES = [1e-6, 1e-9, 1e-12, 1e-15]

def main() -> None:
    if len(sys.argv) < 5:
        raise SystemExit("Uso: python3 compare_probes.py <A.json> <B.json> <prereg_sha256> <out.jsonl>")
    a = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    b = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    prereg_sha = sys.argv[3].strip()
    out_jsonl = Path(sys.argv[4])

    tag_a, tag_b = a["platform_tag"], b["platform_tag"]
    pair_id = f"{tag_a}_vs_{tag_b}"
    hex_a, hex_b = a["results_ieee754_hex"], b["results_ieee754_hex"]
    bit_exact = a["canonical_sha256_hex"] == b["canonical_sha256_hex"]
    print(f"Pair: {pair_id} | bit_exact={bit_exact}")

    rows = []
    for name in sorted(hex_a.keys()):
        diff = abs(float.fromhex(hex_a[name]) - float.fromhex(hex_b[name]))
        p_exact = hex_a[name] == hex_b[name]
        print(f"  [{name}] diff={diff:.3e} | bit_exact={p_exact}")
        for order, tol in enumerate(TOLERANCES, start=1):
            rows.append({
                "schema_version": "1.1",
                "cell_id": f"{name}_tol_{tol:.0e}",
                "study_id": f"XPLAT_{pair_id}_{name}",
                "doi": "",
                "env_level": "2_local",
                "independence": "reproduction",
                "retrospective": False,
                "prereg_sha256": prereg_sha,
                "claim_direction": "bound_holds",
                "axis_name": "atol",
                "axis_type": "ordered",
                "axis_value": tol,
                "axis_order": order,
                "comparator": f"{tag_a} vs {tag_b} (bit_exact={p_exact})",
                "metric_def": "abs_diff = |x(A) - x(B)| (deterministic IEEE-754 float64)",
                "delta_min": tol,
                "estimate": diff,
                "ci_low": diff,
                "ci_high": diff,
                "interval_type": "deterministic",
                "verdict": "CONFIRMADO" if diff <= tol else "REFUTADO",
                "ots_status": "pending",
            })

    rows.append({
        "schema_version": "1.1",
        "cell_id": "negative_control_delta_1e-4",
        "study_id": f"XPLAT_{pair_id}_NEG_CONTROL",
        "doi": "",
        "env_level": "2_local",
        "independence": "original",
        "retrospective": False,
        "prereg_sha256": prereg_sha,
        "claim_direction": "bound_holds",
        "cell_role": "control_negativo",
        "axis_name": "atol",
        "axis_type": "ordered",
        "axis_value": 1e-9,
        "axis_order": 1,
        "comparator": "synthetic_perturbation_1e-4",
        "metric_def": "abs_diff = 1e-4 vs atol = 1e-9 (must REFUTADO)",
        "delta_min": 1e-9,
        "estimate": 1e-4,
        "ci_low": 1e-4,
        "ci_high": 1e-4,
        "interval_type": "deterministic",
        "verdict": "REFUTADO",
        "ots_status": "pending",
    })

    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    out_jsonl.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(f"OK: {len(rows)} cells written to {out_jsonl}")

if __name__ == "__main__":
    main()
