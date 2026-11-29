#!/usr/bin/env python3
"""
Genera un índice temático por áreas a partir de vault/zenodo_classified_catalog.json
y lo inserta o actualiza de forma idempotente en README.md.
"""
import json
from collections import defaultdict
from pathlib import Path

CAT_PATH = Path("vault/zenodo_classified_catalog.json")
README_PATH = Path("README.md")

MARKER_START = "<!-- OASIS_THEMATIC_INDEX_START -->"
MARKER_END = "<!-- OASIS_THEMATIC_INDEX_END -->"

AREA_MAP = {
    "Teoría de Números, Primos y Hipótesis de Riemann": "Teoría de Números, Primos e Hipótesis de Riemann",
    "Biofísica, Plegamiento Proteico y Proteostasis (p53)": "Biofísica, Plegamiento Proteico y Proteostasis (p53)",
}

def classify_area(raw_cat: str, title: str) -> str:
    t_low = title.lower()
    if any(k in t_low for k in ("protein", "folding", "p53", "amyloid", "chaperone", "pdb", "proteosta")):
        return "Biofísica, Plegamiento Proteico y Proteostasis (p53)"
    if any(k in t_low for k in ("riemann", "prime", "zeta", "weil", "hilbert", "gue", "ln(10) informational entropy ceiling")):
        return "Teoría de Números, Primos e Hipótesis de Riemann"
    if any(k in t_low for k in ("yang-mills", "poincar", "massgap", "ricci", "gravity", "string", "regge", "thermodynamics", "entanglement")):
        return "Física Teórica, Gravedad Entrópica y Yang–Mills"
    return AREA_MAP.get(raw_cat, "Arquitectura Soberana, OVRP y Verificación Formal")

def main() -> None:
    if not CAT_PATH.exists():
        raise SystemExit(f"No se encuentra {CAT_PATH}")

    data = json.loads(CAT_PATH.read_text(encoding="utf-8"))
    records = [r for r in data.get("records", []) if r.get("doi")]

    grouped: dict[str, list[dict]] = defaultdict(list)
    seen_dois: set[str] = set()
    for r in records:
        doi = r["doi"].strip()
        if doi in seen_dois:
            continue
        seen_dois.add(doi)
        area = classify_area(r.get("category", ""), r.get("title", ""))
        grouped[area].append(r)

    order = [
        "Teoría de Números, Primos e Hipótesis de Riemann",
        "Biofísica, Plegamiento Proteico y Proteostasis (p53)",
        "Física Teórica, Gravedad Entrópica y Yang–Mills",
        "Arquitectura Soberana, OVRP y Verificación Formal",
    ]

    lines = [
        MARKER_START,
        "## Índice Temático por Áreas de Investigación (Catálogo Zenodo)",
        "",
        f"Navegación estructurada de los **{len(seen_dois)} DOIs** publicados bajo licencias abiertas (`CC-BY-4.0` / `CC-BY-SA-4.0` / `Apache-2.0`), verificados en `Lean 4` y `C99`.",
        "",
    ]

    for area in order:
        items = grouped.get(area, [])
        if not items:
            continue
        lines.append(f"### {area} ({len(items)} publicaciones)")
        lines.append("")
        for item in sorted(items, key=lambda x: (x.get("date", ""), x.get("id", "")), reverse=True):
            title = item.get("title", "Sin título").strip()
            doi = item.get("doi", "").strip()
            date = item.get("date", "")
            lic = item.get("license", "CC-BY-SA-4.0")
            lines.append(f"- **[{date}]** {title} (`{lic}`) — https://doi.org/{doi}")
        lines.append("")

    lines.append(MARKER_END)
    block = "\n".join(lines)

    readme = README_PATH.read_text(encoding="utf-8") if README_PATH.exists() else "# Oasis Sovereign Monolith\n"
    if MARKER_START in readme and MARKER_END in readme:
        pre = readme.split(MARKER_START)[0].rstrip()
        post = readme.split(MARKER_END)[1].lstrip()
        new_readme = f"{pre}\n\n{block}\n\n{post}".rstrip() + "\n"
    else:
        new_readme = f"{readme.rstrip()}\n\n{block}\n"

    README_PATH.write_text(new_readme, encoding="utf-8")
    print(f"✅ Índice temático actualizado en {README_PATH} ({len(seen_dois)} DOIs clasificados en {len(order)} áreas).")

if __name__ == "__main__":
    main()
