import hashlib
import json
import math
import random
import statistics
import numpy as np
from pathlib import Path

DAT_PATH = Path("vault/data/Pantheon+SH0ES.dat")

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

def phase_power(t_arr: np.ndarray, res: np.ndarray, weights: np.ndarray, freq: float) -> float:
    w_norm = weights / np.sum(weights)
    r_centered = res - float(np.sum(w_norm * res))
    theta = 2.0 * math.pi * ((t_arr * freq) % 1.0)
    c = float(np.sum(weights * r_centered * np.cos(theta)))
    s = float(np.sum(weights * r_centered * np.sin(theta)))
    denom = float(np.sum(weights * (r_centered ** 2))) * float(np.sum(weights))
    return (c * c + s * s) / max(1e-12, denom)

def main():
    lines = DAT_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
    hdr = lines[0].split()
    icid = hdr.index("CID")
    izhd = hdr.index("zHD")
    izhel = hdr.index("zHEL")
    imu = hdr.index("MU_SH0ES")
    imu_err = hdr.index("MU_SH0ES_ERR_DIAG")
    imb = hdr.index("mB")
    imb_err = hdr.index("mBERR")
    ihf = hdr.index("USED_IN_SH0ES_HF")
    ipkmjd = hdr.index("PKMJD")

    # Filtrar estrictamente USED_IN_SH0ES_HF == 1 y agrupar por CID (deduplicación multi-survey)
    by_cid = {}
    raw_hf_rows = 0
    for ln in lines[1:]:
        p = ln.split()
        if len(p) <= max(icid, izhd, izhel, imu, imu_err, imb, imb_err, ihf, ipkmjd):
            continue
        if int(float(p[ihf])) != 1:
            continue
        raw_hf_rows += 1
        cid = p[icid]
        by_cid.setdefault(cid, []).append({
            "zhd": float(p[izhd]),
            "zhel": float(p[izhel]),
            "mu": float(p[imu]),
            "mu_err": float(p[imu_err]),
            "mb": float(p[imb]),
            "mb_err": float(p[imb_err]),
            "pkmjd": float(p[ipkmjd]),
        })

    dedup = []
    for cid, obs_list in by_cid.items():
        w_mu = [1.0 / (o["mu_err"] ** 2) for o in obs_list]
        w_mb = [1.0 / (o["mb_err"] ** 2) for o in obs_list]
        zhd = sum(w * o["zhd"] for w, o in zip(w_mu, obs_list)) / sum(w_mu)
        zhel = sum(w * o["zhel"] for w, o in zip(w_mu, obs_list)) / sum(w_mu)
        mu = sum(w * o["mu"] for w, o in zip(w_mu, obs_list)) / sum(w_mu)
        mu_var = 1.0 / sum(w_mu)
        mb = sum(w * o["mb"] for w, o in zip(w_mb, obs_list)) / sum(w_mb)
        mb_var = 1.0 / sum(w_mb)
        pkmjd = sum(w * o["pkmjd"] for w, o in zip(w_mu, obs_list)) / sum(w_mu)
        dedup.append({
            "cid": cid,
            "zhd": zhd,
            "zhel": zhel,
            "mu": mu,
            "w_mu": 1.0 / mu_var,
            "mb": mb,
            "w_mb": 1.0 / mb_var,
            "pkmjd_obs": pkmjd,
            "pkmjd_rest": pkmjd / (1.0 + zhel),
        })

    n_cid = len(dedup)
    zhd_arr = np.array([d["zhd"] for d in dedup])
    mu_arr = np.array([d["mu"] for d in dedup])
    w_mu_arr = np.array([d["w_mu"] for d in dedup])
    mb_arr = np.array([d["mb"] for d in dedup])
    w_mb_arr = np.array([d["w_mb"] for d in dedup])
    t_obs = np.array([d["pkmjd_obs"] for d in dedup])
    t_rest = np.array([d["pkmjd_rest"] for d in dedup])

    mu_th = np.array([mu_lcdm_planck(z) for z in zhd_arr])
    res_mu = mu_arr - mu_th
    res_mb_raw = mb_arr - mu_th  # Antes de biasCor_m_b

    phi = (1.0 + math.sqrt(5.0)) / 2.0
    rng = random.Random(20261206)
    null_freqs = [rng.uniform(0.1, 10.0) for _ in range(1000)]

    pow_obs_mu = phase_power(t_obs, res_mu, w_mu_arr, phi)
    p_obs_mu = sum(1 for f in null_freqs if phase_power(t_obs, res_mu, w_mu_arr, f) >= pow_obs_mu) / 1000.0

    pow_rest_mu = phase_power(t_rest, res_mu, w_mu_arr, phi)
    p_rest_mu = sum(1 for f in null_freqs if phase_power(t_rest, res_mu, w_mu_arr, f) >= pow_rest_mu) / 1000.0

    pow_rest_mb = phase_power(t_rest, res_mb_raw, w_mb_arr, phi)
    p_rest_mb = sum(1 for f in null_freqs if phase_power(t_rest, res_mb_raw, w_mb_arr, f) >= pow_rest_mb) / 1000.0

    theta_rest = (t_rest * phi) % 1.0
    lo = theta_rest < 0.5
    dmu_rest = float(np.average(res_mu[lo], weights=w_mu_arr[lo]) - np.average(res_mu[~lo], weights=w_mu_arr[~lo]))
    dh0_rest = -67.4 * (math.log(10.0) / 5.0) * dmu_rest

    confirmed = bool((p_obs_mu < 0.01 or p_rest_mu < 0.01 or p_rest_mb < 0.01) and abs(dh0_rest) > 2.0)

    report = {
        "protocol": "OVRP-Phase4-SH0ES-HF-CID-Deduplicated-RestFrame-Audit",
        "raw_hf_rows": raw_hf_rows,
        "unique_cids": n_cid,
        "obs_frame_mu_corr_phi_power": round(pow_obs_mu, 6),
        "obs_frame_mu_corr_p_value": round(p_obs_mu, 4),
        "rest_frame_mu_corr_phi_power": round(pow_rest_mu, 6),
        "rest_frame_mu_corr_p_value": round(p_rest_mu, 4),
        "rest_frame_raw_mB_phi_power": round(pow_rest_mb, 6),
        "rest_frame_raw_mB_p_value": round(p_rest_mb, 4),
        "rest_frame_implied_delta_H0_km_s_Mpc": round(dh0_rest, 4),
        "confirmed": confirmed,
    }

    Path("vault/hubble_sh0es_hf_dedup_ovrp_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print("=== AUDITORÍA ESTRATIFICADA SH0ES HF + DEDUPLICACIÓN CID ===")
    print(f"• Filas USED_IN_SH0ES_HF == 1    : {raw_hf_rows} filas -> {n_cid} supernovas únicas (CID)")
    print(f"• PKMJD observador (MU_SH0ES)    : potencia φ = {pow_obs_mu:.6f} (p = {p_obs_mu:.4f})")
    print(f"• Tiempo propio PKMJD/(1+zHEL)   : potencia φ = {pow_rest_mu:.6f} (p = {p_rest_mu:.4f})")
    print(f"• Magnitud bruta mB (sin biasCor): potencia φ = {pow_rest_mb:.6f} (p = {p_rest_mb:.4f})")
    print(f"• Desplazamiento ΔH0 marco propio: {dh0_rest:+.4f} km/s/Mpc (Δμ = {dmu_rest:+.5f} mag)")
    print(f"• Veredicto OVRP Final           : {'✅ SEÑAL CONFIRMADA' if confirmed else '❌ CIERRE NEGATIVO CONFIRMADO (sin aliasing en φ tras deduplicar CID y corregir tiempo propio)'}")

if __name__ == "__main__":
    main()
