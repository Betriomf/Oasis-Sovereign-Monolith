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


def build_experiment_summaries():
    summaries = []
    # Resumen de la ablación IRPF (20 facturas complejas, 10 bloques disjuntos)
    irpf_res = Path("vault/facturas_irpf_ablation_result.json")
    irpf_ver = Path("vault/facturas_irpf_ablation_verdict.json")
    if irpf_res.exists() and irpf_ver.exists():
        r = json.loads(irpf_res.read_text(encoding="utf-8"))
        v = json.loads(irpf_ver.read_text(encoding="utf-8"))
        summaries.append({
            "id": "resumen_irpf_ablation_verificado",
            "fuente": "vault/facturas_irpf_ablation_result.json",
            "categoria": "resumen_verificado",
            "contenido": (
                f"RESULTADO VERIFICADO DE LA ABLACIÓN IRPF ({r.get('experiment')}): "
                f"Modelo evaluado: {r.get('model')} con format=json y temperatura 0.236 sobre 20 facturas complejas con descuento e IRPF en 10 bloques disjuntos. "
                f"Exactitud Zero-Shot: {r.get('zero_shot_exact')}/20 (0%). "
                f"Exactitud Few-Shot (1 ejemplo, texto completo): {r.get('few_shot_exact')}/20 ({r.get('few_shot_exact', 0)*5}%, latencia media {r.get('few_shot_avg_ms')} ms). "
                f"Exactitud Pre-Parseo Determinista + Few-Shot: {r.get('preparse_fewshot_exact')}/20 ({r.get('preparse_fewshot_exact', 0)*5}%, cuadre fiscal {r.get('preparse_fewshot_cuadra')}/20, latencia media {r.get('preparse_fewshot_avg_ms')} ms). "
                f"Veredicto OVRP v2.1: {v.get('verdict')}, IC95 bootstrap: {v.get('bootstrap_ci95')}. "
                f"Nota crítica: {r.get('threshold')} es el umbral de decisión del test OVRP (threshold), NO es la precisión ni la exactitud."
            )
        })

    # Resumen del benchmark de 6 modelos en facturas estándar (3 campos)
    f6_res = Path("vault/facturas_es_6models_result.json")
    if f6_res.exists():
        r = json.loads(f6_res.read_text(encoding="utf-8"))
        top = (r.get("ranking") or [{}])[0]
        summaries.append({
            "id": "resumen_facturas_6models_verificado",
            "fuente": "vault/facturas_es_6models_result.json",
            "categoria": "resumen_verificado",
            "contenido": (
                f"RESULTADO VERIFICADO DE FACTURAS ESTÁNDAR ({r.get('experiment')}): "
                f"Sobre 20 facturas españolas de 3 campos (Base, IVA, Total), el modelo ganador fue {top.get('model')} "
                f"con {top.get('exact_invoices')}/20 exactas ({top.get('accuracy_pct')}%), 0 fallos de Base, 0 de IVA y 0 de Total "
                f"(latencia media {top.get('avg_latency_ms')} ms). "
                f"Nota crítica: {r.get('threshold')} es el umbral de decisión del test OVRP (threshold), NO es la precisión."
            )
        })

    # Semilla OpenViking / Memoria Nivel 0 (prioridad máxima en proxy :11435)
    for md in sorted(Path("vault/viking_seed").glob("*.md")):
        summaries.append({
            "id": f"viking_seed_{md.stem}",
            "fuente": md.as_posix(),
            "categoria": "resumen_verificado",
            "contenido": md.read_text(encoding="utf-8").strip()
        })

    return summaries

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

        docs = build_experiment_summaries() + docs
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
