import json
import math
import random
from pathlib import Path

def fisher_rao_distance(p, q) -> float:
    bc = sum(math.sqrt(max(0.0, pi) * max(0.0, qi)) for pi, qi in zip(p, q))
    return 2.0 * math.acos(min(1.0, max(-1.0, bc)))

def test_1_ergodic_vs_reducible_coarse_graining():
    """
    Predicción Falsable 1:
    - En un canal ergódico (mezcla global), d_FR(K^n p, K^n q) -> 0 exponencialmente.
    - FALSACIÓN: Si el coarse-graining conserva sectores disjuntos (reducible, |λ_2|=1),
      d_FR queda atrapada en una meseta residual > 0 (no hay termalización informacional).
    """
    p = [0.85, 0.05, 0.05, 0.05]
    q = [0.05, 0.05, 0.05, 0.85]

    # Canal A: Ergódico (acopla todos los estados)
    K_erg = [
        [0.70, 0.10, 0.10, 0.10],
        [0.10, 0.70, 0.10, 0.10],
        [0.10, 0.10, 0.70, 0.10],
        [0.10, 0.10, 0.10, 0.70],
    ]
    # Canal B: Reducible (dos bloques 2x2 incomunicados -> rompe el colapso asintótico)
    K_red = [
        [0.75, 0.25, 0.00, 0.00],
        [0.25, 0.75, 0.00, 0.00],
        [0.00, 0.00, 0.75, 0.25],
        [0.00, 0.00, 0.25, 0.75],
    ]

    def iterate_channel(K, steps=40):
        cur_p, cur_q = list(p), list(q)
        for _ in range(steps):
            cur_p = [sum(K[i][j] * cur_p[j] for j in range(4)) for i in range(4)]
            cur_q = [sum(K[i][j] * cur_q[j] for j in range(4)) for i in range(4)]
        return fisher_rao_distance(cur_p, cur_q)

    d_init = fisher_rao_distance(p, q)
    d_erg_40 = iterate_channel(K_erg, 40)
    d_red_40 = iterate_channel(K_red, 40)

    return {
        "d_fr_initial": round(d_init, 6),
        "d_fr_ergodic_step40": float(f"{d_erg_40:.3e}"),
        "d_fr_reducible_step40_plateau": round(d_red_40, 6),
        "falsification_triggered_on_reducible": d_red_40 > 1.0,
    }

def test_2_stochastic_rg_noise_threshold(seed: int = 42):
    """
    Predicción Falsable 2:
    Flujo RG estocástico dG = [(2 - η)G - (γ0/κ0)G^2] dκ + σ G dW_κ.
    - Para ruido subcrítico (σ = 0.25), G(κ) oscila alrededor del atractor G* = 2.64.
    - FALSACIÓN: Para ruido supercrítico (σ = 2.10 > sqrt(2*(2-η))), la inestabilidad
      inducida por ruido colapsa el acoplamiento efectivo hacia G -> 0.
    """
    eta_fr, gamma_0, kappa_0 = 0.35, 1.25, 2.0
    g_star = (2.0 - eta_fr) * kappa_0 / gamma_0
    dt = 0.005
    steps = 4000

    results = {}
    for label, sigma in (("subcritical_noise_sigma_0.25", 0.25), ("supercritical_noise_sigma_2.10", 2.10)):
        rng = random.Random(seed)
        finals = []
        collapsed = 0
        for _ in range(50):
            g = 1.0
            for _ in range(steps):
                dw = rng.gauss(0.0, math.sqrt(dt))
                drift = ((2.0 - eta_fr) * g - (gamma_0 / kappa_0) * (g ** 2)) * dt
                diff = sigma * g * dw
                g = max(0.0, g + drift + diff)
            finals.append(g)
            if g < 1e-3:
                collapsed += 1
        results[label] = {
            "g_star_deterministic": round(g_star, 4),
            "mean_g_final": round(sum(finals) / len(finals), 4),
            "collapse_rate_pct": round(100.0 * collapsed / len(finals), 1),
        }
    return results

def main():
    t1 = test_1_ergodic_vs_reducible_coarse_graining()
    t2 = test_2_stochastic_rg_noise_threshold()
    out = {"prediction_1_ergodicity_breaking": t1, "prediction_2_rg_noise_phase_transition": t2}
    Path("vault/ruta_c_falsifiable_predictions.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("=== AUDITORÍA DE PREDICCIONES FALSABLES (RUTA C) ===")
    print(f"• Predicción 1 (Ergódico vs Reducible): d_FR inicial = {t1['d_fr_initial']} -> ergódico (n=40) = {t1['d_fr_ergodic_step40']} | reducible (meseta) = {t1['d_fr_reducible_step40_plateau']} (Falsado={t1['falsification_triggered_on_reducible']})")
    print(f"• Predicción 2 (Ruido subcrítico σ=0.25): G_final medio = {t2['subcritical_noise_sigma_0.25']['mean_g_final']} (G*={t2['subcritical_noise_sigma_0.25']['g_star_deterministic']}) | Colapsos = {t2['subcritical_noise_sigma_0.25']['collapse_rate_pct']}%")
    print(f"• Predicción 2 (Ruido supercrítico σ=2.10): G_final medio = {t2['supercritical_noise_sigma_2.10']['mean_g_final']} | Colapsos hacia G=0 = {t2['supercritical_noise_sigma_2.10']['collapse_rate_pct']}%")
    print("✅ Resultados falsables guardados en vault/ruta_c_falsifiable_predictions.json")

if __name__ == "__main__":
    main()
