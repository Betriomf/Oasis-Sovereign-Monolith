#!/usr/bin/env python3
"""
Demonio ligero y ejecutor bajo demanda para certificados OpenTimestamps en vault/.
Uso:
  python3 tools/ots_batch_upgrade.py            # Pasada única
  python3 tools/ots_batch_upgrade.py --daemon 300  # Bucle ligero cada 300s
"""
import subprocess
import sys
import time
from pathlib import Path

VAULT_DIR = Path("vault")

def run_once() -> int:
    ots_files = sorted(VAULT_DIR.glob("*.ots"))
    if not ots_files:
        print("ℹ️ No se encontraron archivos .ots en vault/.")
        return 0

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
        return 0

    subprocess.run(["git", "add", "vault/*.ots"], check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        return 0

    subprocess.run([
        sys.executable, "tools/oasis_crm.py", "incident", "v25",
        f"Actualizados {upgraded_count} certificados Bitcoin OTS en vault/ mediante ots_batch_upgrade.py",
        f"Consolidados en main {upgraded_count} certificados .ots tras confirmación de bloque en Bitcoin",
        "Certificados OTS actualizados y consolidados en main"
    ], check=True)
    subprocess.run([sys.executable, "tools/oasis_crm.py", "sync"], check=True)
    subprocess.run([
        "git", "add",
        "vault/crm_arquitectura_soberana.json",
        "vault/bitacora_arquitectura_crm.md",
        "vault/datasets/oasis_crm_sft_dataset.jsonl"
    ], check=True)
    subprocess.run(["git", "commit", "-m", f"chore(vault): upgrade {upgraded_count} Bitcoin OTS attestations"], check=True)
    subprocess.run(["git", "push", "origin", "main"], check=True)
    print(f"🚀 {upgraded_count} certificados .ots consolidados en origin/main.")
    return upgraded_count

def main() -> None:
    if len(sys.argv) >= 2 and sys.argv[1] == "--daemon":
        interval = int(sys.argv[2]) if len(sys.argv) >= 3 else 600
        print(f"🔄 Demonio OTS iniciado (intervalo={interval}s). Pulsa Ctrl+C para detener.")
        try:
            while True:
                run_once()
                time.sleep(interval)
        except KeyboardInterrupt:
            print("\n🛑 Demonio OTS detenido limpiamente.")
    else:
        run_once()

if __name__ == "__main__":
    main()
