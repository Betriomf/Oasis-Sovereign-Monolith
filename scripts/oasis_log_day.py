#!/usr/bin/env python3
import datetime, subprocess, sys
from pathlib import Path

note = " ".join(sys.argv[1:]).strip() or "Sesión cerrada sin nota adicional."
sha = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
today = datetime.date.today().isoformat()
dest = Path("vault/viking_seed/bitacora_diaria.md")
dest.parent.mkdir(parents=True, exist_ok=True)
if not dest.exists():
    dest.write_text("# Bitácora Diaria — Oasis Sovereign Monolith\n\n", encoding="utf-8")
with dest.open("a", encoding="utf-8") as f:
    f.write(f"- **{today}** | `{sha}` | {note}\n")
print(f"✅ Registrado en {dest}: {today} | {sha} | {note}")
