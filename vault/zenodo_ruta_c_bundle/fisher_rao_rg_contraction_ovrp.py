import json
import math
import random
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

def search_my_zenodo_records():
    url = "https://zenodo.org/api/records?" + urllib.parse.urlencode({
        "q": 'creators.name:"Panzano" OR title:"Fisher-Rao" OR title:"Oasis Sovereign"',
        "sort": "mostrecent",
        "size": 8,
    })
    req = urllib.request.Request(url, headers={"User-Agent": "Oasis-OVRP-RutaC/1.1"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        hits = []
        print("=== ZENODO: TUS PUBLICACIONES PREVIAS PARA CONTINUIDAD ===")
        for h in data.get("hits", {}).get("hits", []):
            doi = h.get("doi", "")
            meta = h.get("metadata", {})
            title = meta.get("title", "")
            pub_date = meta.get("publication_date", "")
            print(f"• [{pub_date}] DOI: {doi} | {title}")
            hits.append({"doi": doi, "publication_date": pub_date, "title": title})
        return hits
    except Exception as ex:
        print(f"⚠️ Consulta Zenodo no disponible: {ex}")
        return []

def search_atlas_vacuum_entanglement():
    q = 'all:ATLAS AND (abs:entanglement OR abs:"spin correlation") AND (abs:Lambda OR abs:vacuum)'
    url = "http://export.arxiv.org/api/query?" + urllib.parse.urlencode({
        "search_query": q, "start": 0, "max_results": 5,
        "sortBy": "submittedDate", "sortOrder": "descending"
    })
    req = urllib.request.Request(url, headers={"User-Agent": "Oasis-OVRP-RutaC/1.1"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            root = ET.fromstring(resp.read().decode("utf-8"))
        ns = {"a": "http://www.w3.org/2005/Atom"}
        hits = []
        print("\n=== ARXIV: ATLAS VACUUM / SPIN CORRELATION ENTANGLEMENT ===")
        for e in root.findall("a:entry", ns):
            aid = (e.findtext("a:id", "", ns) or "").split("/abs/")[-1]
            title = " ".join((e.findtext("a:title", "", ns) or "").split())
            pub = (e.findtext("a:published", "", ns) or "")[:10]
            summary = " ".join((e.findtext("a:summary", "", ns) or "").split())[:240]
            print(f"• [{pub}] arXiv:{aid} | {title}\n  {summary}...")
            hits.append({"arxiv_id": aid, "published": pub, "title": title})
        return hits
    except Exception as ex:
        print(f"⚠️ Consulta arXiv no disponible: {ex}")
        return []

def fisher_rao_distance(p, q) -> float:
    bc = sum(math.sqrt(max(0.0, pi) * max(0.0, qi)) for pi, qi in zip(p, q))
    bc = min(1.0, max(-1.0, bc))
    return 2.0 * math.acos(bc)

def kl_divergence(p, q) -> float:
    total = 0.0
    for pi, qi in zip(p, q):
        if pi > 1e-15:
            total += pi * math.log(pi / max(qi, 1e-15))
    return total

def apply_markov(K, p):
    d = len(p)
    return [sum(K[i][j] * p[j] for j in range(d)) for i in range(d)]

def audit_dpi_contraction(n_trials: int = 1000, dim: int = 4, seed: int = 2026):
    rng = random.Random(seed)
    fr_violations = 0
    kl_violations = 0
    fr_ratios = []
    kl_ratios = []

    for _ in range(n_trials):
        raw_p = [rng.random() + 1e-3 for _ in range(dim)]
        raw_q = [rng.random() + 1e-3 for _ in range(dim)]
        p = [x / sum(raw_p) for x in raw_p]
        q = [x / sum(raw_q) for x in raw_q]

        cols = []
        for _ in range(dim):
            c = [rng.random() + 1e-3 for _ in range(dim)]
            s = sum(c)
            cols.append([x / s for x in c])
        K = [[cols[j][i] for j in range(dim)] for i in range(dim)]

        kp = apply_markov(K, p)
        kq = apply_markov(K, q)

        d_fr_in = fisher_rao_distance(p, q)
        d_fr_out = fisher_rao_distance(kp, kq)
        d_kl_in = kl_divergence(p, q)
        d_kl_out = kl_divergence(kp, kq)

        if d_fr_out > d_fr_in + 1e-12:
            fr_violations += 1
        if d_kl_out > d_kl_in + 1e-12:
            kl_violations += 1
        if d_fr_in > 1e-9:
            fr_ratios.append(d_fr_out / d_fr_in)
        if d_kl_in > 1e-9:
            kl_ratios.append(d_kl_out / d_kl_in)

    return {
        "trials": n_trials,
        "dimension": dim,
        "fisher_rao_dpi_violations": fr_violations,
        "kl_dpi_violations": kl_violations,
        "mean_fisher_rao_contraction_ratio": round(sum(fr_ratios) / len(fr_ratios), 4),
        "mean_kl_contraction_ratio": round(sum(kl_ratios) / len(kl_ratios), 4),
    }

def audit_rg_flow_rk4(eta_fr: float = 0.35, gamma_0: float = 1.25, kappa_0: float = 2.0):
    g_star_analytic = (2.0 - eta_fr) * kappa_0 / gamma_0
    beta = lambda g: (2.0 - eta_fr) * g - (gamma_0 / kappa_0) * (g ** 2)

    trajectories = {}
    for g0 in (0.15, 1.0, 2.64, 5.5):
        g = g0
        dk = 0.01
        for _ in range(2500):
            k1 = beta(g)
            k2 = beta(g + 0.5 * dk * k1)
            k3 = beta(g + 0.5 * dk * k2)
            k4 = beta(g + dk * k3)
            g += (dk / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)
        trajectories[f"g0_{g0}"] = {
            "g_final_rk4": round(g, 12),
            "abs_error_vs_analytic_fixed_point": float(f"{abs(g - g_star_analytic):.3e}"),
        }

    return {
        "eta_fr": eta_fr,
        "gamma_0": gamma_0,
        "kappa_0": kappa_0,
        "g_star_analytic": round(g_star_analytic, 12),
        "trajectories": trajectories,
    }

def main():
    zenodo_hits = search_my_zenodo_records()
    atlas_hits = search_atlas_vacuum_entanglement()
    dpi_res = audit_dpi_contraction()
    rg_res = audit_rg_flow_rk4()

    report = {
        "zenodo_continuation_records": zenodo_hits,
        "atlas_arxiv_references": atlas_hits,
        "dpi_numerical_audit": dpi_res,
        "rg_flow_rk4_audit": rg_res,
    }
    Path("vault/ruta_c_fisher_rao_rg_ovrp.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("\n=== AUDITORÍA NUMÉRICA OVRP RUTA C ===")
    print(f"• DPI Fisher-Rao (1.000 canales 4x4): violaciones = {dpi_res['fisher_rao_dpi_violations']} | ratio medio contracción = {dpi_res['mean_fisher_rao_contraction_ratio']}")
    print(f"• DPI Divergencia KL (1.000 canales): violaciones = {dpi_res['kl_dpi_violations']} | ratio medio contracción = {dpi_res['mean_kl_contraction_ratio']}")
    print(f"• Punto fijo RG analítico G* = {rg_res['g_star_analytic']} | error máximo RK4 = {max(v['abs_error_vs_analytic_fixed_point'] for v in rg_res['trajectories'].values()):.2e}")
    print("✅ Resultados sellados en vault/ruta_c_fisher_rao_rg_ovrp.json")

if __name__ == "__main__":
    main()
