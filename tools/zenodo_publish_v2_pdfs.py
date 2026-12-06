import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, "tools")
import zenodo_api_uploader as zu

TARGETS = [
    {
        "v1_id": "24900964",
        "label": "Ruta A (Fisher-Rao + RG + OVRP)",
        "pdf_path": Path("papers/paper_fisher_rao_gravity_derivation.pdf"),
    },
    {
        "v1_id": "24903158",
        "label": "Ruta B (Low-Discrepancy Scheduling + UDP)",
        "pdf_path": Path("papers/paper_ruta_b_low_discrepancy_backoff.pdf"),
    },
]

def upgrade_to_v2(token: str, item: dict):
    v1_id = item["v1_id"]
    pdf_path: Path = item["pdf_path"]

    if not pdf_path.exists() or pdf_path.stat().st_size < 1024:
        raise FileNotFoundError(
            f"Falta el PDF compilado para {item['label']}: coloca el archivo en {pdf_path} antes de ejecutar."
        )

    # 1. Solicitar borrador de nueva versión a partir del registro publicado v1
    nv_resp = zu.api_json("POST", f"{zu.API_BASE}/deposit/depositions/{v1_id}/actions/newversion", token)
    latest_draft_url = nv_resp["links"]["latest_draft"]
    draft = zu.api_json("GET", latest_draft_url, token)
    new_id = draft["id"]
    bucket_url = draft["links"]["bucket"]
    print(f"🆕 Borrador v2 creado para {item['label']} | Nuevo ID: {new_id}")

    # 2. Subir el PDF compilado al bucket del borrador v2 (mantiene el .zip heredado de v1)
    print(f"📤 Subiendo {pdf_path.name} ({pdf_path.stat().st_size // 1024} KB)...")
    zu.upload_bucket_file(bucket_url, pdf_path, token)

    # 3. Actualizar metadatos con versión 2.0 y fecha actual
    meta = draft["metadata"]
    meta["version"] = "2.0"
    meta["publication_date"] = date.today().isoformat()
    # Eliminar campos de solo lectura si Zenodo los devuelve en GET
    for ro_key in ("doi", "prereserve_doi"):
        meta.pop(ro_key, None)

    zu.api_json("PUT", f"{zu.API_BASE}/deposit/depositions/{new_id}", token, payload={"metadata": meta})

    # 4. Publicar v2
    pub = zu.api_json("POST", f"{zu.API_BASE}/deposit/depositions/{new_id}/actions/publish", token)
    print(f"🚀 PUBLICADA v2 ({item['label']}) | DOI v2: {pub['doi']} | URL: {pub['links']['record_html']}\n")

def main():
    token = os.environ.get("ZENODO_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Falta ZENODO_TOKEN en el entorno.")

    for item in TARGETS:
        upgrade_to_v2(token, item)

if __name__ == "__main__":
    main()
