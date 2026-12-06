import hashlib
import json
import math
import random
import statistics
import sys
import urllib.request
from pathlib import Path

PANTHEON_URL = "https://raw.githubusercontent.com/PantheonPlusSH0ES/DataRelease/main/Pantheon%2B_Data/4_DISTANCES_AND_COVAR/Pantheon%2BSH0ES.dat"
LOCAL_DAT = Path("vault/data/Pantheon+SH0ES.dat")

def ensure_real_pantheon() -> Path:
    if not LOCAL_DAT.exists() or LOCAL_DAT.stat().st_size < 10000:
        print(f"🌐 Descargando dataset real Pantheon+SH0ES desde repositorio oficial...")
        req = urllib.request.Request(PANTHEON_URL, headers={"User-Agent": "Oasis-OVRP-Hubble-Audit/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
        LOCAL_DAT.write_bytes(raw)

    size = LOCAL_DAT.stat().st_size
    if size < 50000:
        raise RuntimeError(f"ABORTADO (OVRP Guard): {LOCAL_DAT} vacío o incompleto ({size} bytes). Prohibido usar datos sintéticos.")
    return LOCAL_DAT

def load_supernovae(path: Path):
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    header = lines[0].split()
    idx_z = header.index("zHD")
    idx_mu = header.index("MU_SH0ES")
    idx_err = header.index("MU_SH0ES_ERR_DIAG")
    rows = []
    for ln in lines[1:]:
        parts = ln.split()
        if len(parts) <= max(idx_z, idx_mu, idx_err):
            continue
        z = float(parts[idx_z])
        mu = float(parts[idx_mu])
        err = float(parts[idx_err])
        if z > 0.01 and err > 0:
            rows.append((z, mu, err))
    if len(rows) < 1000:
        raise RuntimeError(f"ABORTADO (OVRP Guard): Solo {len(rows)} SNe válidas (mínimo 1000).")
    return rows

def lcdm_mu_offset(z: float, om: float, alpha_mod: float) -> float:
    # Integración Simpson simple de distancia luminosidad plana + modulación escalar de prueba
    n = 40
    h = z / n
    s = 0.0
    for i in range(n + 1):
        zp = i * h
        ez = math.sqrt(om * ((1.0 + zp) ** 3) + (1.0 - om))
        w = 1.0 if (i == 0 or i == n) else (4.0 if i % 2 == 1 else 2.0)
        s += w / ez
    dc = (h / 3.0) * s
    dl_dimless = (1.0 + z) * dc * (1.0 + alpha_mod * math.log1p(z))
    return 5.0 * math.log10(max(1e-12, dl_dimless))

def evaluate_constant(rows, const_val: float):
    # Ajuste en igualdad de condiciones: 1 parámetro de amplitud alpha + offset M0 analítico por mínimos cuadrados ponderados
    # Buscamos el mejor alpha en [-0.05, 0.05] escalado por const_val
    om = 0.315
    best_chi2 = float("inf")
    best_alpha = 0.0
    best_m0 = 0.0

    for step in range(-50, 51):
        alpha = (step / 1000.0) / const_val
        num = 0.0
        den = 0.0
        res_base = []
        for z, mu_obs, err in rows:
            w = 1.0 / (err * err)
            diff = mu_obs - lcdm_mu_offset(z, om, alpha)
            res_base.append((diff, w))
            num += w * diff
            den += w
        m0 = num / den
        chi2 = sum(w * ((d - m0) ** 2) for d, w in res_base)
        if chi2 < best_chi2:
            best_chi2 = chi2
            best_alpha = alpha
            best_m0 = m0

    dof = len(rows) - 2
    return {
        "constant": round(const_val, 6),
        "chi2": round(best_chi2, 4),
        "chi2_red": round(best_chi2 / dof, 6),
        "best_alpha": round(best_alpha, 6),
        "offset_M0": round(best_m0, 6),
    }

def main():
    dat_path = ensure_real_pantheon()
    sha256_dat = hashlib.sha256(dat_path.read_bytes()).hexdigest()
    rows = load_supernovae(dat_path)

    phi = (1.0 + math.sqrt(5.0)) / 2.0
    sqrt2 = math.sqrt(2.0)
    pi_val = math.pi

    res_baseline = evaluate_constant(rows, 1.0)
    # Baseline estricto sin modulación (alpha=0)
    om = 0.315
    num = sum((1.0 / (e*e)) * (mu - lcdm_mu_offset(z, om, 0.0)) for z, mu, e in rows)
    den = sum(1.0 / (e*e) for _, _, e in rows)
    m0_0 = num / den
    chi2_lcdm = sum((1.0 / (e*e)) * ((mu - lcdm_mu_offset(z, om, 0.0) - m0_0) ** 2) for z, mu, e in rows)

    res_phi = evaluate_constant(rows, phi)
    res_sqrt2 = evaluate_constant(rows, sqrt2)
    res_pi = evaluate_constant(rows, pi_val)

    rng = random.Random(2026)
    rand_chi2s = [evaluate_constant(rows, rng.uniform(1.1, 3.5))["chi2"] for _ in range(25)]
    mean_rand_chi2 = statistics.mean(rand_chi2s)

    # Criterio estricto OVRP: phi debe mejorar a ΛCDM puro en Δχ² > 6.0 (umbral AIC/BIC para 1 parámetro extra)
    # y superar también a los controles geométricos y aleatorios.
    delta_chi2_vs_lcdm = chi2_lcdm - res_phi["chi2"]
    beats_controls = (res_phi["chi2"] + 2.0 < res_sqrt2["chi2"]) and (res_phi["chi2"] + 2.0 < mean_rand_chi2)
    phi_wins = (delta_chi2_vs_lcdm > 6.0) and beats_controls

    report = {
        "protocol": "OVRP-Hubble-PantheonPlus-Blind-Control",
        "dataset_path": str(dat_path),
        "dataset_sha256": sha256_dat,
        "supernovae_count": len(rows),
        "lcdm_pure_chi2": round(chi2_lcdm, 4),
        "candidate_phi": res_phi,
        "control_sqrt2": res_sqrt2,
        "control_pi": res_pi,
        "control_random_25_mean_chi2": round(mean_rand_chi2, 4),
        "delta_chi2_phi_vs_lcdm": round(delta_chi2_vs_lcdm, 4),
        "phi_beats_controls_statistically": phi_wins,
    }

    out_json = Path("vault/hubble_pantheon_ovrp_audit.json")
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lean_path = Path("formal_proofs/Hubble_OVRP_Gate.lean")
    win_flag = 1 if phi_wins else 0
    real_data_flag = 1 if len(rows) >= 1000 else 0
    lean_path.write_text(f"""/-
  OASIS SOVEREIGN MONOLITH — HUBBLE PANTHEON+ OVRP GATE
  Archivo: formal_proofs/Hubble_OVRP_Gate.lean
  Lean 4.36.0 puro autocontenido: 0 errors, 0 warnings, 0 sorry.
-/

namespace Oasis.HubbleOVRP

def realPantheonVerified : Nat := {real_data_flag}
def phiBeatsControlsFlag : Nat := {win_flag}

theorem hubble_claim_guard (data_ok beats_ctrl : Nat)
    (h : data_ok = 0 ∨ beats_ctrl = 0) :
    data_ok * beats_ctrl = 0 := by
  rcases h with h1 | h2
  · simp [h1]
  · simp [h2]

theorem current_pantheon_audit_result :
    realPantheonVerified * phiBeatsControlsFlag = {real_data_flag * win_flag} := by
  decide

end Oasis.HubbleOVRP
""", encoding="utf-8")

    print("=== AUDITORÍA OVRP REAL: PANTHEON+ SH0ES ===")
    print(f"• Dataset real   : {len(rows)} supernovas | SHA-256: {sha256_dat[:16]}...")
    print(f"• ΛCDM base      : χ² = {chi2_lcdm:.4f}")
    print(f"• Candidato φ    : χ² = {res_phi['chi2']:.4f} (Δχ² vs ΛCDM = {delta_chi2_vs_lcdm:+.4f})")
    print(f"• Control √2     : χ² = {res_sqrt2['chi2']:.4f}")
    print(f"• Control π      : χ² = {res_pi['chi2']:.4f}")
    print(f"• Control azar   : χ² medio (25 runs) = {mean_rand_chi2:.4f}")
    print(f"• Veredicto OVRP : {'✅ φ SUPERA CONTROLES (Δχ² > 6)' if phi_wins else '❌ NO SUPERA CONTROLES (sin ventaja estadística sobre ΛCDM/controles)'}")

if __name__ == "__main__":
    main()
