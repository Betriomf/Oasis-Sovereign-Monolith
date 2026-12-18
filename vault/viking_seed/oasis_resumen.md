# Oasis Sovereign Monolith — Resumen de Arquitectura
- **Motor local:** Ollama en `127.0.0.1:11434` con `num_thread=4` y `repeat_penalty=1.1`.
- **Proxy RAG + Seguridad:** `127.0.0.1:11435` (`scripts/oasis_sovereign_proxy.py`) con filtro regex determinista **Shannon-Guard**.
- **CLI de consulta:** `/usr/local/bin/ask`.
- **Zenodo v2.5.0 DOI:** `10.5281/zenodo.25257186` (`https://zenodo.org/record/25257186`).
