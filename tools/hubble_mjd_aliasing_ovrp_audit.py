import hashlib
import json
import math
import random
import statistics
import numpy as np
from pathlib import Path

DAT_PATH = Path("vault/data/Pantheon+SH0ES.dat")
COV_PATH = Path("vault/data/Pantheon+SH0ES_STAT+SYS.cov")

def mu_lcdm_planck(z: float, om: float = 0.315, h0: float = 67.4) -> float:
    c_km_s = 299792.458
    n = 48
    h = z / n
    s = 0.0
    for i in range(n + 1):
        zp = i * h
        ez = math.sqrt(om * ((1.0 + zp) ** 3) + (1.0 - om))
        w = 1.0 if (i == 0 or i == n) else (4.0 if i % 2 == 1 else 2.0)
        s += w / ez
    dl_mpc = (c_km_s / h0) * (1.0 + z) * (h / 3.0) * s
    return 5.0 * math.log10(max(1e-12, dl_mpc)) + 25.0

def phase_power(mjd: np.ndarray, whitened_res: np.ndarray, freq: float) -> float:
    # Potencia armónica normalizada (estilo periodograma clásico) en fase (mjd * freq) mod 1
    theta = 2.0 * math.pi * ((mjd * freq) % 1.0)
    c = float(np.dot(whitened_res, np.cos(theta)))
    s = float(np.dot(whitened_res, np.sin(theta)))
    norm = float(np.dot(whitened_res, whitened_res))
    return (c * c + s * s) / max(1e-12, norm)

def main():
    if not DAT_PATH.exists() or not COV_PATH.exists():
        raise RuntimeError("Faltan archivos Pantheon+ en vault/data/. Ejecuta primero hubble_covariant_ovrp_audit.py.")

    lines = DAT_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
    hdr = lines[0].split()
    iz = hdr.index("zHD")
    imu = hdr.index("MU_SH0ES")
    ical = hdr.index("IS_CALIBRATOR")
    iceph = hdr.index("CEPH_DIST")
    mjd_col = next((c for c in ("PKMJD", "MJD", "TMAX", "MJD_MAX") if c in hdr), None)
    if not mjd_col:
        raise RuntimeError(f"Sin columna MJD en cabecera: {hdr}")
    imjd = hdr.index(mjd_col)

    records = []
    for idx, ln in enumerate(lines[1:]):
        p = ln.split()
        if len(p) <= max(iz, imu, ical, iceph, imjd):
            continue
        records.append({
            "z": float(p[iz]),
            "mu": float(p[imu]),
            "is_cal": int(float(p[ical])),
            "ceph_dist": float(p[iceph]),
            "mjd": float(p[imjd]),
        })

    cov_tokens = COV_PATH.read_text(encoding="utf-8", errors="replace").split()
    n_cov = int(cov_tokens[0])
    cov_full = np.array([float(x) for x in cov_tokens[1:]], dtype=np.float64).reshape((n_cov, n_cov))

    keep = [i for i, r in enumerate(records) if r["is_cal"] == 1 or r["z"] > 0.023]
    sub = [records[i] for i in keep]
    cov = cov_full[np.ix_(keep, keep)]
    n = len(sub)

    L = np.linalg.cholesky(cov)
    ones = np.ones(n, dtype=np.float64)
    y_ones = np.linalg.solve(L, ones)
    denom_m0 = float(np.dot(y_ones, y_ones))

    z_arr = np.array([r["z"] for r in sub], dtype=np.float64)
    mu_obs = np.array([r["mu"] for r in sub], dtype=np.float64)
    is_cal = np.array([r["is_cal"] for r in sub], dtype=np.int64)
    ceph_dist = np.array([r["ceph_dist"] for r in sub], dtype=np.float64)
    mjd = np.array([r["mjd"] for r in sub], dtype=np.float64)

    mu_base = np.array([
        ceph_dist[i] if is_cal[i] == 1 else mu_lcdm_planck(z_arr[i], om=0.315, h0=67.4)
        for i in range(n)
    ], dtype=np.float64)

    # Residuos blanqueados por covarianza completa STAT+SYS
    y_r = np.linalg.solve(L, mu_obs - mu_base)
    m0_hat = float(np.dot(y_ones, y_r)) / denom_m0
    w_res = y_r - m0_hat * y_ones

    phi = (1.0 + math.sqrt(5.0)) / 2.0
    freq_year = 1.0 / 365.25

    pow_phi = phase_power(mjd, w_res, phi)
    pow_year = phase_power(mjd, w_res, freq_year)
    pow_sqrt2 = phase_power(mjd, w_res, math.sqrt(2.0))

    rng = random.Random(20261206)
    null_powers = [phase_power(mjd, w_res, rng.uniform(0.1, 10.0)) for _ in range(1000)]
    p_val_phi = sum(1 for pw in null_powers if pw >= pow_phi) / 1000.0
    p_val_year = sum(1 for pw in null_powers if pw >= pow_year) / 1000.0

    # Comprobar también si filtrar por quintil de fase áurea desplaza H0 efectivo (ΔM0)
    theta_phi = (mjd * phi) % 1.0
    low_phase = theta_phi < 0.5
    high_phase = ~low_phase
    delta_mu_split = float(np.mean((mu_obs - mu_base)[low_phase]) - np.mean((mu_obs - mu_base)[high_phase]))
    # Equivalencia ΔH0 / H0 ≈ -(ln(10)/5) * Δμ
    implied_dh0_kms = -67.4 * (math.log(10.0) / 5.0) * delta_mu_split

    aliasing_confirmed = bool(p_val_phi < 0.01 and abs(implied_dh0_kms) > 2.0)

    report = {
        "protocol": "OVRP-Phase3-MJD-Temporal-Aliasing-Audit",
        "n_supernovae": n,
        "harmonic_power_phi": round(pow_phi, 6),
        "harmonic_power_annual_365_25d": round(pow_year, 6),
        "harmonic_power_sqrt2": round(pow_sqrt2, 6),
        "null_1000_mean_power": round(statistics.mean(null_powers), 6),
        "null_1000_max_power": round(max(null_powers), 6),
        "p_value_phi_aliasing": round(p_val_phi, 4),
        "p_value_annual_aliasing": round(p_val_year, 4),
        "phase_split_delta_mu_mag": round(delta_mu_split, 5),
        "implied_delta_H0_km_s_Mpc": round(implied_dh0_kms, 4),
        "temporal_aliasing_hypothesis_confirmed": aliasing_confirmed,
    }

    Path("vault/hubble_mjd_aliasing_ovrp_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print("=== AUDITORÍA DE ALIASING TEMPORAL MJD REAL (PANTHEON+ STAT+SYS) ===")
    print(f"• Potencia espectral en φ        : {pow_phi:.6f} (p-valor vs 1.000 freqs = {p_val_phi:.4f})")
    print(f"• Potencia espectral en 1 año    : {pow_year:.6f} (p-valor = {p_val_year:.4f})")
    print(f"• Potencia espectral en √2       : {pow_sqrt2:.6f}")
    print(f"• Media / Máx en 1.000 controles : {statistics.mean(null_powers):.6f} / {max(null_powers):.6f}")
    print(f"• Desplazamiento ΔH0 por fase φ  : {implied_dh0_kms:+.4f} km/s/Mpc (Δμ = {delta_mu_split:+.5f} mag)")
    print(f"• Veredicto OVRP Aliasing MJD    : {'✅ SEÑAL DETECTADA (p < 0.01)' if aliasing_confirmed else '❌ DESCARTADO EN MJD REALES (sin señal periódica en φ ni desplazamiento ΔH0 ≈ 5 km/s/Mpc)'}")

if __name__ == "__main__":
    main()
