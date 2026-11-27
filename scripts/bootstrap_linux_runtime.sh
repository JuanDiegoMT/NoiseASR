#!/usr/bin/env bash
set -euo pipefail
project=$(cd "$(dirname "$0")/.." && pwd)
runtime=${SPEECHLAB_LINUX_RUNTIME:-"$HOME/.cache/speechlab-runtime"}
mkdir -p "$runtime"
export UV_PYTHON_INSTALL_DIR="$runtime/python"
export UV_CACHE_DIR="${UV_CACHE_DIR:-$runtime/uv-cache}"
uv="$project/.tools/uv"
"$uv" python install 3.11
[[ -x "$runtime/.venv/bin/python" ]] || "$uv" venv --python 3.11 "$runtime/.venv"
"$uv" pip install --python "$runtime/.venv/bin/python" -r "$project/requirements.lock" --extra-index-url https://download.pytorch.org/whl/cpu
"$uv" pip install --python "$runtime/.venv/bin/python" --no-deps -e "$project"
echo "Linux runtime: $runtime/.venv/bin/python"
