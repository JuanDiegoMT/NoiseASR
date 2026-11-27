#!/usr/bin/env bash
set -euo pipefail
if [[ -z ${SPEECHLAB_SETUP_SNAPSHOT:-} ]]; then
  project=$(cd "$(dirname "$0")/.." && pwd)
  snapshot=$(mktemp /tmp/speechlab-kaldi-setup.XXXXXX)
  trap 'rm -f "$snapshot"' EXIT
  cp "$0" "$snapshot"
  # Execute an immutable copy: editing a running Bash file changes its read offsets.
  if SPEECHLAB_SETUP_SNAPSHOT=1 SPEECHLAB_PROJECT_ROOT="$project" bash "$snapshot" "$@"; then
    exit 0
  else
    exit $?
  fi
fi
cd "$SPEECHLAB_PROJECT_ROOT"
root="$PWD"
kaldi_root=${SPEECHLAB_KALDI_ROOT:-"$root/kaldi"}
pin=$(tr -d '\r\n' < artifacts/kaldi_version.txt)
jobs=${KALDI_BUILD_JOBS:-2}
mkdir -p logs
if [[ ! -d "$kaldi_root/.git" ]]; then
  git clone --depth 1 https://github.com/kaldi-asr/kaldi.git "$kaldi_root"
fi
if [[ $(git -C "$kaldi_root" rev-parse HEAD) != "$pin" ]]; then
  git -C "$kaldi_root" fetch --depth 1 origin "$pin"
  git -C "$kaldi_root" checkout --detach "$pin"
fi
if [[ ${1:-} == --clone-only ]]; then exit 0; fi
python_bin=${SPEECHLAB_PYTHON:-"$root/.venv/bin/python"}
export PATH="$(dirname "$python_bin"):$PATH"
cd "$kaldi_root/tools"
mkdir -p python
extras/check_dependencies.sh
# sph2pipe 2.5 uses pre-C23 function declarations; GCC 15 defaults to C23.
make -j "$jobs" CC="gcc -std=gnu11" openfst sph2pipe
cd ../src
multiarch=$(gcc -print-multiarch)
blas_root=/usr
if [[ -f /usr/lib/$multiarch/libopenblas.so ]]; then
  # Kaldi expects include/ and lib/ beneath one prefix; Debian uses multiarch directories.
  blas_root="$kaldi_root/tools/openblas-system"
  mkdir -p "$blas_root"
  [[ -e "$blas_root/include" ]] || ln -s "/usr/include/$multiarch" "$blas_root/include"
  [[ -e "$blas_root/lib" ]] || ln -s "/usr/lib/$multiarch" "$blas_root/lib"
fi
LDLIBS="${LDLIBS:-} -llapacke" ./configure --shared --use-cuda=no --mathlib=OPENBLAS --openblas-root="$blas_root"
make depend -j "$jobs"
# Only the traditional GMM-HMM dependency closure is needed for this project.
make -j "$jobs" base matrix util feat tree gmm hmm transform fstext lat decoder bin featbin gmmbin fstbin latbin
test -x gmmbin/gmm-latgen-faster
test -x featbin/compute-mfcc-feats
echo "Kaldi compilation verified at $pin"
