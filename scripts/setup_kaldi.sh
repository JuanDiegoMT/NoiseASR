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
# --clone-only stops after the pinned checkout; --configure-only stops after ./configure,
# a quick check of the math-library setup before the long build.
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
  include="$blas_root/include"
  [[ -L "$include" ]] && rm -- "$include" # earlier runs linked the whole multiarch directory
  mkdir -p "$include"
  for header in cblas.h openblas_config.h f77blas.h; do
    ln -sfn "/usr/include/$multiarch/$header" "$include/$header"
  done
  # LAPACK >= 3.9.1 headers (Ubuntu 24.04 ships 3.12) give every Fortran routine a hidden
  # string-length argument. Kaldi's matrix/cblas-wrappers.h calls those routines without it,
  # as it does with the OpenBLAS 0.3.13 headers that Kaldi's own installer pins, so the build
  # stopped with "too few arguments to function stptri_". Compile against a copy of lapack.h
  # with that switch off; Kaldi's source and the system headers stay untouched.
  cp /usr/include/lapacke.h "$include/lapacke.h"
  if [[ -f /usr/include/lapack.h ]]; then
    sed 's|^#define LAPACK_FORTRAN_STRLEN_END$|/* LAPACK_FORTRAN_STRLEN_END off for Kaldi */|' \
      /usr/include/lapack.h > "$include/lapack.h"
    if grep -q '^#define LAPACK_FORTRAN_STRLEN_END' "$include/lapack.h"; then
      echo "Could not turn off LAPACK_FORTRAN_STRLEN_END in $include/lapack.h" >&2
      exit 1
    fi
  fi
  [[ -e "$blas_root/lib" ]] || ln -s "/usr/lib/$multiarch" "$blas_root/lib"
fi
LDLIBS="${LDLIBS:-} -llapacke" ./configure --shared --use-cuda=no --mathlib=OPENBLAS --openblas-root="$blas_root"
if [[ ${1:-} == --configure-only ]]; then
  echo "Kaldi configured at $pin; build skipped (--configure-only)"
  exit 0
fi
make depend -j "$jobs"
# Only the traditional GMM-HMM dependency closure is needed for this project. lmbin holds
# arpa2fst, which scripts/train_asr.sh uses to turn the ARPA trigram into G.fst.
make -j "$jobs" base matrix util feat tree gmm hmm transform fstext lat decoder bin featbin gmmbin fstbin latbin lmbin
test -x gmmbin/gmm-latgen-faster
test -x featbin/compute-mfcc-feats
test -x latbin/lattice-best-path
test -x lmbin/arpa2fst
echo "Kaldi compilation verified at $pin"
