#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
project="$PWD"
runtime="$HOME/.cache/speechlab-runtime"
export SPEECHLAB_KALDI_ROOT="$runtime/kaldi"
export PYTHONPATH="$runtime/.venv/lib/python3.11/site-packages:$project"
interpreters=("$runtime"/python/cpython-3.11*/bin/python3.11)
export SPEECHLAB_PYTHON="${interpreters[0]}"
export PATH="$(dirname "$SPEECHLAB_PYTHON"):$PATH"
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
test -f data/manifests/smoke/audit.json
test -f data/manifests/smoke/conversations_test.jsonl
bash scripts/setup_kaldi.sh
bash scripts/train_asr.sh --profile smoke --jobs 2
"$SPEECHLAB_PYTHON" -m speechlab.training.train_dae --config configs/smoke.yaml --device cpu
"$SPEECHLAB_PYTHON" -m speechlab.training.train_speaker --config configs/smoke.yaml --device cpu
"$SPEECHLAB_PYTHON" -m scripts.tune_diarization --config configs/smoke.yaml
"$SPEECHLAB_PYTHON" -m scripts.validate_models --profile smoke
