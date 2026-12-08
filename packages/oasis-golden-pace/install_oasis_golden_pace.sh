#!/usr/bin/env bash
set -euo pipefail
PKG_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${1:-$PKG_DIR/.venv}"

echo "1. Verificando integridad SHA-256 OVRP de los artefactos..."
(cd "$PKG_DIR/dist" && shasum -a 256 -c SHA256SUMS.txt)

echo "2. Preparando entorno aislado PEP 668 en $VENV_DIR..."
python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install --quiet --upgrade pip

WHEEL_FILE="$(ls "$PKG_DIR"/dist/*.whl | head -n 1)"
"$VENV_DIR/bin/pip" install --quiet --force-reinstall "$WHEEL_FILE"

echo "3. Ejecutando autocomprobación ABI C99 (64 bytes)..."
"$VENV_DIR/bin/python" -c "from oasis_golden_pace import GoldenPacer; p = GoldenPacer(); r = p.pace(60.0); assert r['admitted']; print('OVRP INSTALL OK ->', r)"
