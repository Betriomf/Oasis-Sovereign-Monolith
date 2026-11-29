#!/usr/bin/env python3
"""
Genera outreach/sitemap.xml con las páginas del portal y los DOIs del catálogo Zenodo,
y opcionalmente purga la caché de Cloudflare Pages si CF_ZONE_ID y CF_API_TOKEN están definidos.
"""
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

CAT_PATH = Path("vault/zenodo_classified_catalog.json")
SITEMAP_PATH = Path("outreach/sitemap.xml")

def build_sitemap(base_url: str) -> int:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    urls: list[tuple[str, str, str]] = [
        (f"{base_url}/", now_iso, "1.0"),
        (f"{base_url}/outreach/index.html", now_iso, "0.9"),
        (f"{base_url}/outreach/feed.xml", now_iso, "0.9"),
        (f"{base_url}/outreach/sitemap.xml", now_iso, "0.7"),
    ]

    seen_dois: set[str] = set()
    if CAT_PATH.exists():
        data = json.loads(CAT_PATH.read_text(encoding="utf-8"))
        for rec in data.get("records", []):
            doi = (rec.get("doi") or "").strip()
            if not doi or doi in seen_dois:
                continue
            seen_dois.add(doi)
            lastmod = (rec.get("date") or now_iso).strip()
            urls.append((f"https://doi.org/{doi}", lastmod, "0.8"))

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for loc, lastmod, prio in urls:
        lines.extend([
            "  <url>",
            f"    <loc>{escape(loc)}</loc>",
            f"    <lastmod>{escape(lastmod)}</lastmod>",
            f"    <priority>{prio}</priority>",
            "  </url>",
        ])
    lines.append("</urlset>")

    SITEMAP_PATH.parent.mkdir(parents=True, exist_ok=True)
    SITEMAP_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"🗺️  Sitemap generado en {SITEMAP_PATH} ({len(urls)} URLs, {len(seen_dois)} DOIs).")
    return len(urls)

def purge_cloudflare_if_configured(base_url: str) -> None:
    zone_id = os.environ.get("CF_ZONE_ID", "").strip()
    api_token = os.environ.get("CF_API_TOKEN", "").strip()
    if not zone_id or not api_token:
        print("ℹ️ CF_ZONE_ID / CF_API_TOKEN no definidos en el entorno; purga remota omitida (modo local limpio).")
        return

    endpoint = f"https://api.cloudflare.com/client/v4/zones/{zone_id}/purge_cache"
    payload = json.dumps({
        "files": [
            f"{base_url}/",
            f"{base_url}/index.html",
            f"{base_url}/outreach/index.html",
            f"{base_url}/outreach/feed.xml",
            f"{base_url}/outreach/sitemap.xml",
        ]
    }).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
            "User-Agent": "Oasis-Cloudflare-Purge/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        if body.get("success"):
            print("☁️  Caché de Cloudflare purgada correctamente para portal, RSS y sitemap.")
        else:
            print(f"⚠️ Respuesta inesperada de Cloudflare: {body}")
    except urllib.error.HTTPError as e:
        print(f"⚠️ Error HTTP {e.code} al purgar caché en Cloudflare: {e.read().decode('utf-8', errors='ignore')}")

def main() -> None:
    base_url = os.environ.get("OASIS_SITE_URL", "https://betriomf.github.io/Oasis-Sovereign-Monolith").rstrip("/")
    build_sitemap(base_url)
    purge_cloudflare_if_configured(base_url)

if __name__ == "__main__":
    main()
