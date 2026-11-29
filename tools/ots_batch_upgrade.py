#!/usr/bin/env python3
"""
Revisa todos los certificados .ots en vault/, ejecuta `ots upgrade` sobre ellos
y consolida en git (commit + push) únicamente si algún certificado recibió
atestación de bloque en Bitcoin.
"""
import subprocess
import sys
from pathlib import Path

VAULT_DIR = Path("vault")

def main() -> None:
    ots_files = sorted(VAULT_DIR.glob("*.ots"))
    if not ots_files:
        print("ℹ️ No se encontraron archivos .ots en vault/.")
        return

    print(f"⛓️  Auditando {len(ots_files)} certificados OpenTimestamps en {VAULT_DIR}/...")
    upgraded_count = 0
    for ots_path in ots_files:
        before = ots_path.read_bytes()
        subprocess.run(["ots", "upgrade", str(ots_path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        after = ots_path.read_bytes()
        if after != before:
            upgraded_count += 1
            print(f"  ✅ Actualizado con bloque Bitcoin: {ots_path.name}")

    if upgraded_count == 0:
        print("⏳ Ningún certificado .ots nuevo recibió confirmación de bloque en esta pasada.")
        return

    subprocess.run(["git", "add", "vault/*.ots"], check=True)
    diff_check = subprocess.run(["git", "diff", "--cached", "--quiet"])
    if diff_check.returncode == 0:
        return

    subprocess.run([
        sys.executable, "tools/oasis_crm.py", "incident", "v25",
        f"Actualizados {upgraded_count} certificados Bitcoin OTS en vault/ mediante ots_batch_upgrade.py",
        f"Consolidados en main {upgraded_count} certificados .ots tras confirmación de bloque en Bitcoin",
        "Certificados OTS actualizados en batch y consolidados en main"
    ], check=True)
    subprocess.run([sys.executable, "tools/oasis_crm.py", "sync"], check=True)
    subprocess.run([
        "git", "add",
        "vault/crm_arquitectura_soberana.json",
        "vault/bitacora_arquitectura_crm.md",
        "vault/datasets/oasis_crm_sft_dataset.jsonl"
    ], check=True)
    subprocess.run(["git", "commit", "-m", f"chore(vault): batch upgrade {upgraded_count} Bitcoin OTS attestations"], check=True)
    subprocess.run(["git", "push", "origin", "main"], check=True)
    print(f"🚀 {upgraded_count} certificados .ots consolidados en origin/main.")

if __name__ == "__main__":
    main()
