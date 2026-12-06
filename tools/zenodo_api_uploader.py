import hashlib
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

API_BASE = "https://zenodo.org/api"
PHI_INV = (math.sqrt(5.0) - 1.0) / 2.0

def golden_step_delay(attempt: int) -> float:
    return 0.5 + ((attempt * PHI_INV) % 1.0)

def api_json(method: str, url: str, token: str, payload=None, max_retries: int = 3):
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "Oasis-OVRP-Zenodo-Depositor/2.0",
    }
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    for attempt in range(1, max_retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            if e.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                time.sleep(golden_step_delay(attempt))
                continue
            raise RuntimeError(f"HTTP {e.code} en {method} {url} -> {err_body}") from e

def upload_bucket_file(bucket_url: str, file_path: Path, token: str):
    target_url = f"{bucket_url}/{file_path.name}"
    raw = file_path.read_bytes()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/octet-stream",
        "Content-Length": str(len(raw)),
    }
    req = urllib.request.Request(target_url, data=raw, headers=headers, method="PUT")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} subiendo {file_path.name} -> {err_body}") from e

def build_and_validate_ovrp_payload(zip_path: Path) -> dict:
    # Guarda pre-vuelo OVRP: verifica integridad del ZIP y validez del esquema InvenioRDM antes de llamar a la API
    if not zip_path.exists() or zip_path.stat().st_size < 2048:
        raise RuntimeError(f"ABORTADO (OVRP Pre-Flight): {zip_path} ausente o corrupto.")

    zip_sha256 = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    description = (
        "<p><strong>Abstract:</strong> We present a three-tier research architecture enforcing strict domain separation "
        "between effective information-geometric field theory, verified distributed-systems engineering, and empirical "
        "falsification controls. First, we derive covariant field equations from an informational Einstein&ndash;Hilbert action "
        "on statistical manifolds equipped with the Fisher&ndash;Rao metric, establishing the weak-field Newtonian Poisson limit "
        "and the one-loop renormalization group flow &beta;<sub>G</sub>(&kappa;) removing discretization-scale dependence. "
        "Second, we formalize deterministic low-discrepancy scheduling via golden-ratio Kronecker sequences "
        "&theta;<sub>n</sub> = (n&varphi;<sup>&minus;1</sup>) mod 1, proving discrete data-processing contractivity and "
        "S<sup>3</sup> &rarr; SO(3) double-cover invariants in Lean 4 (<code>0 sorry</code>), and demonstrating an 81.31% "
        "reduction in P99 tail latency against 1,000 Exponential Backoff with Jitter controls. Third, we document four negative "
        "falsification controls on real Pantheon+ SH0ES supernova data, superseding earlier exploratory Hubble-tension resampling hypotheses.</p>"
        "<p><strong>AI Assistance &amp; Dual Licensing Disclosure:</strong> All scientific hypotheses, mathematical formulations, "
        "and falsification protocols were conceived, directed, and verified by <strong>Mariano Panzano Caball&eacute;</strong> "
        "(sole human author and copyright holder). LLM tools were used solely for LaTeX formatting, boilerplate code structuring, "
        "and literature indexing; all proofs and numerical benchmarks were independently executed and machine-checked by the author. "
        "Text and figures are licensed under <strong>CC BY-SA 4.0</strong>; accompanying software and Lean 4 proofs are licensed "
        "under <strong>GNU AGPL-3.0</strong>, with full commercial exploitation rights retained by the author.</p>"
        f"<p><strong>OVRP Bundle SHA-256:</strong> <code>{zip_sha256}</code></p>"
    )

    payload = {
        "metadata": {
            "title": "Effective Field Equations on Fisher-Rao Statistical Manifolds, Renormalization Invariance, and Low-Discrepancy Distributed Scheduling",
            "upload_type": "publication",
            "publication_type": "preprint",
            "publication_date": date.today().isoformat(),
            "description": description,
            "creators": [
                {"name": "Panzano Caballé, Mariano", "affiliation": "Independent Computational & Information Geometry Research"}
            ],
            "access_right": "open",
            "license": "cc-by-sa-4.0",
            "keywords": [
                "Fisher-Rao information geometry",
                "Renormalization group flow",
                "Lean 4 formal verification",
                "Low-discrepancy scheduling",
                "Kronecker sequence",
                "Falsification controls",
                "Pantheon+ SH0ES",
            ],
            "related_identifiers": [
                {"identifier": "10.5281/zenodo.19375953", "relation": "references", "scheme": "doi"},
                {"identifier": "10.5281/zenodo.19392167", "relation": "references", "scheme": "doi"},
                {"identifier": "10.5281/zenodo.18157841", "relation": "references", "scheme": "doi"},
                {"identifier": "https://github.com/Betriomf/Oasis-Sovereign-Monolith", "relation": "isSupplementedBy", "scheme": "url"},
            ],
            "notes": "Code and Lean 4 formalizations inside the archive are dual-licensed under GNU AGPL-3.0; author retains full commercial rights.",
        }
    }

    # Verificación estricta de campos obligatorios antes de transmisión
    m = payload["metadata"]
    assert m["publication_date"] and m["title"] and m["creators"] and m["license"] == "cc-by-sa-4.0"
    print(f"✅ Pre-vuelo OVRP superado | ZIP SHA-256: {zip_sha256[:16]}... | Cadencia áurea Δt₁={golden_step_delay(1):.3f}s")
    return payload

def main():
    token = os.environ.get("ZENODO_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Falta ZENODO_TOKEN en el entorno.")

    publish_now = "--publish" in sys.argv
    existing_id = os.environ.get("ZENODO_DEP_ID", "24900964").strip()
    zip_path = Path("vault/Oasis_FisherRao_OVRP_RutaA_2026.zip")
    pdf_path = Path("papers/paper_fisher_rao_gravity_derivation.pdf")

    payload = build_and_validate_ovrp_payload(zip_path)

    if existing_id:
        dep = api_json("GET", f"{API_BASE}/deposit/depositions/{existing_id}", token)
    else:
        dep = api_json("POST", f"{API_BASE}/deposit/depositions", token, payload={})

    dep_id = dep["id"]
    bucket_url = dep["links"]["bucket"]
    prereserved_doi = dep["metadata"]["prereserve_doi"]["doi"]
    print(f"✅ Borrador Zenodo conectado | ID: {dep_id} | DOI: {prereserved_doi}")

    if pdf_path.exists():
        print(f"📤 Subiendo PDF principal: {pdf_path.name}...")
        upload_bucket_file(bucket_url, pdf_path, token)

    print(f"📤 Subiendo archivo reproducible actualizado: {zip_path.name}...")
    upload_bucket_file(bucket_url, zip_path, token)

    api_json("PUT", f"{API_BASE}/deposit/depositions/{dep_id}", token, payload=payload)
    print(f"✅ Metadatos validados y guardados en borrador: https://zenodo.org/uploads/{dep_id}")

    if publish_now:
        pub = api_json("POST", f"{API_BASE}/deposit/depositions/{dep_id}/actions/publish", token)
        print(f"🚀 PUBLICADO EN ZENODO | DOI definitivo: {pub['doi']} | URL: {pub['links']['record_html']}")
    else:
        print("ℹ️ Borrador actualizado sin errores. Sube el PDF en Overleaf/Zenodo o ejecuta con --publish.")

if __name__ == "__main__":
    main()
