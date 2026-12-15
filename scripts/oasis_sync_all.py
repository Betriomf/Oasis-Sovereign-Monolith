import base64, json, subprocess, sys, time, urllib.request
from pathlib import Path

INDEX_PATH = Path("vault/oasis_knowledge_index.json")
DEFAULT_REPOS = [
    "Betriomf/Oasis-Sovereign-Monolith",
    "cyclotruc/gitingest",
    "yamadashy/repomix",
    "ollama/ollama"
]

def fetch_github_repo(repo: str):
    api_url = f"https://api.github.com/repos/{repo}"
    req = urllib.request.Request(api_url, headers={"User-Agent": "OasisSovereignScraper/1.0", "Accept": "application/vnd.github+json"})
    chunks = []
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            meta = json.loads(r.read().decode("utf-8"))
        desc = meta.get("description") or ""
        stars = meta.get("stargazers_count", 0)
        chunks.append({
            "id": f"gh_meta_{repo.replace('/', '_')}",
            "fuente": f"github:{repo} (★ {stars})",
            "categoria": "github_top_repo",
            "contenido": f"Repositorio {repo} ({stars} estrellas): {desc}"
        })
        readme_req = urllib.request.Request(f"{api_url}/readme", headers={"User-Agent": "OasisSovereignScraper/1.0", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(readme_req, timeout=15) as r:
            rdata = json.loads(r.read().decode("utf-8"))
        raw_md = base64.b64decode(rdata.get("content", "")).decode("utf-8", errors="ignore")
        for i, sec in enumerate([s.strip() for s in raw_md.split("\n## ") if len(s.strip()) > 60][:6]):
            chunks.append({
                "id": f"gh_doc_{repo.replace('/', '_')}_{i}",
                "fuente": f"github:{repo}#sec{i}",
                "categoria": "github_top_repo",
                "contenido": sec[:600]
            })
    except Exception as e:
        print(f"  ⚠️ Aviso scraping {repo}: {e}")
    return chunks

def sync_all(extra_repos=None):
    # 1. Reconstruir índice base local (vault + pilares .md)
    subprocess.run([sys.executable, "scripts/oasis_knowledge_sync.py", "sync"], check=True)
    prev_gh = [d for d in (json.loads(INDEX_PATH.read_text(encoding="utf-8")) if INDEX_PATH.exists() else []) if d.get("categoria") == "github_top_repo"]
    docs = json.loads(INDEX_PATH.read_text(encoding="utf-8")) if INDEX_PATH.exists() else []

    # 2. Scraping de repositorios de GitHub
    repos = DEFAULT_REPOS + (extra_repos or [])
    gh_chunks = []
    for repo in repos:
        print(f"🔎 Scrapeando GitHub: {repo}...")
        gh_chunks.extend(fetch_github_repo(repo))

    docs.extend(gh_chunks if gh_chunks else prev_gh)
    INDEX_PATH.write_text(json.dumps(docs, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"✅ Memoria unificada lista: {len(docs)} fragmentos totales ({len(gh_chunks)} de GitHub) en {INDEX_PATH}")

    # 3. Asegurar proxy :11435 levantado
    try:
        with urllib.request.urlopen("http://127.0.0.1:11435/health", timeout=2) as r:
            print("🛡️ Proxy :11435 activo:", r.read().decode("utf-8"))
    except Exception:
        subprocess.Popen([sys.executable, "scripts/oasis_sovereign_proxy.py"], stdout=open("/tmp/oasis_proxy.log", "w"), stderr=subprocess.STDOUT)
        time.sleep(1)
        print("🚀 Proxy :11435 arrancado en segundo plano.")

if __name__ == "__main__":
    extra = [r for r in sys.argv[1:] if "/" in r]
    sync_all(extra)
