#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="$ROOT/.venv/bin/python"

if [[ ! -x "$PYTHON_BIN" ]]; then
  PYTHON_BIN="${PYTHON:-python3}"
fi

echo "MarcaNotas build Linux"
"$PYTHON_BIN" "$ROOT/build/build_app.py" linux "$@"
echo "Build Linux finalizada em dist/linux"
