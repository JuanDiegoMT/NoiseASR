#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .tools logs
if [[ ! -x .tools/uv ]]; then
  curl --fail --location --retry 2 --connect-timeout 15 --max-time 180 \
    https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-unknown-linux-gnu.tar.gz -o .tools/uv.tar.gz
  tar -xzf .tools/uv.tar.gz --strip-components=1 -C .tools uv-x86_64-unknown-linux-gnu/uv
fi
export UV_PYTHON_INSTALL_DIR="$PWD/.tools/python"
export UV_CACHE_DIR="$PWD/.tools/cache"
.tools/uv python install 3.11
.tools/uv venv --python 3.11 .venv
.tools/uv pip install --python .venv/bin/python -e '.[dev]' --index https://pypi.org/simple --index https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match
.venv/bin/python -m pip --version || true
.tools/uv pip freeze --python .venv/bin/python > requirements.lock
