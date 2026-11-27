#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
project="$PWD"
runtime="$HOME/.cache/speechlab-runtime"
site="$runtime/.venv/lib/python3.11/site-packages"
mkdir -p "$site"
tar -xf .tools/site-runtime.tar -C "$site"
export PYTHONPATH="$site:$project"
interpreters=("$runtime"/python/cpython-3.11*/bin/python3.11)
test -x "${interpreters[0]}"
"${interpreters[0]}" -m pytest -q
