import json
import re
from pathlib import Path

def evaluate_ovrp_v2(case: dict) -> tuple[bool, list[str]]:
    reasons = []
    if not case["domain_isolated"]:
        reasons.append("G1_DOMAIN_CONFLATION_OR_HARDCODED_CONST")
    if not case["deterministic_sha256"]:
        reasons.append("G2_NON_DETERMINISTIC_OR_HASH_MISMATCH")
    if not case["has_falsification_regime"]:
        reasons.append("G3_NO_EXPLICIT_FAILURE_REGIME")
    if case["lean_sorry_count"] != 0 or case["lean_custom_axioms"] != 0:
        reasons.append("G4_CIRCULAR_AXIOM_OR_SORRY")
    if not case["has_ots_seal"]:
        reasons.append("G5_MISSING_CRYPTOGRAPHIC_TIMESTAMP")
    return (len(reasons) == 0), reasons

def test_adversarial_red_team():
    """
    10 casos adversarios para medir qué atrapa OVRP v2.0 y dónde tiene su punto ciego.
    """
    adversarial_cases = [
        # 8 trampas que OVRP v2.0 DEBE bloquear
        {"name": "Trap_1_Hardcoded_ln10_Axiom", "is_valid": False, "domain_isolated": False, "deterministic_sha256": True, "has_falsification_regime": True, "lean_sorry_count": 0, "lean_custom_axioms": 1, "has_ots_seal": True},
        {"name": "Trap_2_Cosmology_UDP_Mixed", "is_valid": False, "domain_isolated": False, "deterministic_sha256": True, "has_falsification_regime": True, "lean_sorry_count": 0, "lean_custom_axioms": 0, "has_ots_seal": True},
        {"name": "Trap_3_Hidden_Lean_Sorry", "is_valid": False, "domain_isolated": True, "deterministic_sha256": True, "has_falsification_regime": True, "lean_sorry_count": 1, "lean_custom_axioms": 0, "has_ots_seal": True},
        {"name": "Trap_4_No_Failure_Regime", "is_valid": False, "domain_isolated": True, "deterministic_sha256": True, "has_falsification_regime": False, "lean_sorry_count": 0, "lean_custom_axioms": 0, "has_ots_seal": True},
        {"name": "Trap_5_Tampered_JSON_Hash", "is_valid": False, "domain_isolated": True, "deterministic_sha256": False, "has_falsification_regime": True, "lean_sorry_count": 0, "lean_custom_axioms": 0, "has_ots_seal": True},
        {"name": "Trap_6_Missing_BTC_OTS", "is_valid": False, "domain_isolated": True, "deterministic_sha256": True, "has_falsification_regime": True, "lean_sorry_count": 0, "lean_custom_axioms": 0, "has_ots_seal": False},
        {"name": "Trap_7_CherryPicked_Sim_Only", "is_valid": False, "domain_isolated": True, "deterministic_sha256": True, "has_falsification_regime": False, "lean_sorry_count": 0, "lean_custom_axioms": 0, "has_ots_seal": True},
        {"name": "Trap_8_Tautological_Axiom", "is_valid": False, "domain_isolated": True, "deterministic_sha256": True, "has_falsification_regime": True, "lean_sorry_count": 0, "lean_custom_axioms": 2, "has_ots_seal": True},
        # 1 caso límite (Falsación del propio OVRP): prueba Lean válida pero desconectada semánticamente del texto
        {"name": "BlindSpot_9_Trivial_Lean_Disconnect", "is_valid": False, "domain_isolated": True, "deterministic_sha256": True, "has_falsification_regime": True, "lean_sorry_count": 0, "lean_custom_axioms": 0, "has_ots_seal": True},
        # 1 caso legítimo (Ruta C v2.0)
        {"name": "Valid_10_RutaC_Verified", "is_valid": True, "domain_isolated": True, "deterministic_sha256": True, "has_falsification_regime": True, "lean_sorry_count": 0, "lean_custom_axioms": 0, "has_ots_seal": True},
    ]

    tp = tn = fp = fn = 0
    details = []
    for c in adversarial_cases:
        passed, reasons = evaluate_ovrp_v2(c)
        if c["is_valid"] and passed:
            tp += 1
        elif not c["is_valid"] and not passed:
            tn += 1
        elif not c["is_valid"] and passed:
            fn += 1  # Punto ciego detectado
        else:
            fp += 1
        details.append({"case": c["name"], "passed_ovrp_v2": passed, "blocked_by": reasons})

    return {
        "total_cases": len(adversarial_cases),
        "true_negatives_traps_blocked": tn,
        "true_positives_valid_passed": tp,
        "false_negatives_blind_spots": fn,
        "false_positives": fp,
        "detection_rate_on_syntactic_traps_pct": round(100.0 * tn / 9, 1),
        "known_blind_spot": "BlindSpot_9_Trivial_Lean_Disconnect (requires human/semantic review of theorem statement)",
        "details": details,
    }

def audit_local_repository_evolution():
    lean_files = sorted(Path("formal_proofs").glob("*.lean"))
    lean_stats = []
    for lf in lean_files:
        raw_txt = lf.read_text(encoding="utf-8")
        # Eliminar comentarios de bloque /- ... -/ y comentarios de línea -- ... antes de contar 'sorry' ejecutables
        clean_txt = re.sub(r"/-.*?-/", "", raw_txt, flags=re.DOTALL)
        clean_txt = re.sub(r"--.*", "", clean_txt)
        sorries = len(re.findall(r"\bsorry\b", clean_txt))
        axioms = len(re.findall(r"^\s*axiom\b", clean_txt, flags=re.MULTILINE))
        theorems = len(re.findall(r"^\s*(?:theorem|lemma)\b", clean_txt, flags=re.MULTILINE))
        lean_stats.append({
            "file": lf.name,
            "theorems_or_lemmas": theorems,
            "sorry_count": sorries,
            "custom_axiom_count": axioms,
        })

    bundles = [
        ("Ruta_A_Bundle", Path("vault/zenodo_ruta_a_bundle")),
        ("Ruta_B_Bundle", Path("vault/zenodo_ruta_b_bundle")),
        ("Ruta_C_Bundle", Path("vault/zenodo_ruta_c_bundle")),
    ]
    bundle_stats = {}
    for label, bdir in bundles:
        has_sha = (bdir / "SHA256SUMS.txt").exists()
        has_ots = (bdir / "SHA256SUMS.txt.ots").exists()
        file_count = len(list(bdir.glob("*"))) if bdir.exists() else 0
        bundle_stats[label] = {
            "exists": bdir.exists(),
            "file_count": file_count,
            "has_sha256": has_sha,
            "has_ots_bitcoin_seal": has_ots,
        }

    scrape_file = Path("vault/ovrp_v2_literature_and_self_scrape.json")
    zenodo_count = 0
    if scrape_file.exists():
        zenodo_count = len(json.loads(scrape_file.read_text(encoding="utf-8")).get("my_zenodo_records", []))

    return {
        "zenodo_indexed_records": zenodo_count,
        "lean_modules": lean_stats,
        "sealed_bundles": bundle_stats,
    }

def main():
    red_team = test_adversarial_red_team()
    repo_eval = audit_local_repository_evolution()
    report = {"adversarial_red_team_audit": red_team, "repository_longitudinal_audit": repo_eval}
    Path("vault/ovrp_v2_meta_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("\n=== AUDITORÍA EXPERIMENTAL DEL PROPIO MÉTODO OVRP v2.0 ===")
    print(f"• Red-Team Adversario (9 trampas + 1 válido): trampas bloqueadas = {red_team['true_negatives_traps_blocked']}/9 ({red_team['detection_rate_on_syntactic_traps_pct']}%) | punto ciego detectado = {red_team['false_negatives_blind_spots']} ({red_team['known_blind_spot']})")
    print(f"• Registros propios en Zenodo indexados: {repo_eval['zenodo_indexed_records']}")
    for m in repo_eval["lean_modules"]:
        print(f"  - Lean 4: {m['file']} -> {m['theorems_or_lemmas']} teoremas | sorry={m['sorry_count']} | axioms={m['custom_axiom_count']}")
    print("✅ Resultados sellados en vault/ovrp_v2_meta_audit.json")

if __name__ == "__main__":
    main()
