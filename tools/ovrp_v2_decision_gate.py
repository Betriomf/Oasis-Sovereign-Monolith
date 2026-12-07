import hashlib
import json
from pathlib import Path

def main():
    prereg_path = Path("vault/preregistrations/PREREG_OVRP_v2_2026_12_07.json")
    prereg_bytes = prereg_path.read_bytes()
    prereg_sha256 = hashlib.sha256(prereg_bytes).hexdigest()
    prereg = json.loads(prereg_bytes.decode("utf-8"))

    meta_audit = json.loads(Path("vault/ovrp_v2_meta_audit.json").read_text(encoding="utf-8"))
    red_team = meta_audit["adversarial_red_team_audit"]
    lean_mods = meta_audit["repository_longitudinal_audit"]["lean_modules"]

    total_lean_files = len(lean_mods)
    total_theorems = sum(m["theorems_or_lemmas"] for m in lean_mods)
    total_exec_sorries = sum(m["sorry_count"] for m in lean_mods)
    total_custom_axioms = sum(m["custom_axiom_count"] for m in lean_mods)
    det_pct = red_team["detection_rate_on_syntactic_traps_pct"]

    # Evaluación mecánica sin intervención humana
    cond_traps = det_pct >= prereg["quantitative_prediction"]["adversarial_trap_detection_min_pct"]
    cond_lean = (total_exec_sorries == 0) and (total_custom_axioms == 0)
    cond_falsification = Path("vault/ruta_c_falsifiable_predictions.json").exists() and Path("vault/udp_stress_real_ovrp.json").exists()

    if cond_traps and cond_lean and cond_falsification:
        verdict = "CONFIRMADO"
    elif not cond_lean or det_pct < 50.0:
        verdict = "REFUTADO"
    else:
        verdict = "NO CONCLUYENTE"

    evidence_labels = []
    if cond_lean:
        evidence_labels.append("FORMALMENTE VERIFICADO")
    evidence_labels.append("SIMULADO")
    if cond_falsification:
        evidence_labels.append("MEDIDO EN REAL")

    gate_output = {
        "preregistration_id": prereg["preregistration_id"],
        "preregistration_sha256": prereg_sha256,
        "verdict": verdict,
        "evidence_labels": evidence_labels,
        "metrics": {
            "adversarial_detection_pct": det_pct,
            "known_blind_spots": red_team["false_negatives_blind_spots"],
            "lean_modules_audited": total_lean_files,
            "lean_theorems_verified": total_theorems,
            "lean_executable_sorries": total_exec_sorries,
            "lean_custom_axioms": total_custom_axioms,
            "zenodo_indexed_records": meta_audit["repository_longitudinal_audit"]["zenodo_indexed_records"],
        },
    }

    Path("vault/ovrp_v2_gate_verdict.json").write_text(
        json.dumps(gate_output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"🚦 PUERTA DE DECISIÓN OVRP v2 (Paso 4.5): {verdict}")
    print(f"🏷️  Etiquetas de evidencia: {' | '.join(evidence_labels)}")
    print(f"🔐 Preregistro SHA-256: {prereg_sha256}")
    print(f"📐 Lean 4 auditado: {total_lean_files} archivos, {total_theorems} teoremas, {total_exec_sorries} sorry, {total_custom_axioms} axiomas propios.")

if __name__ == "__main__":
    main()
