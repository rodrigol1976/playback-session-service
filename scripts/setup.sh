#!/usr/bin/env bash
# Creates .venv with the pinned dependencies. Uses uv when available.
set -euo pipefail
cd "$(dirname "$0")/.."
if command -v uv >/dev/null 2>&1; then
  uv venv --python 3.13 .venv
  uv pip install --python .venv/bin/python -r requirements-dev.txt
else
  python3 -m venv .venv
  .venv/bin/pip install -r requirements-dev.txt
fi
.venv/bin/python -c "import pydantic; print('pydantic', pydantic.VERSION)"
