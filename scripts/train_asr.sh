#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
project="$PWD"
profile=smoke
stage=0
jobs=2
while (($#)); do
  case "$1" in
    --profile) profile=$2; shift 2;;
    --stage) stage=$2; shift 2;;
    --jobs) jobs=$2; shift 2;;
    *) echo "Unknown option: $1" >&2; exit 2;;
  esac
done
[[ $profile == smoke || $profile == final ]] || exit 2
[[ $jobs =~ ^[1-9][0-9]*$ ]] || exit 2
if [[ $profile == final && ! -f artifacts/smoke/validated.json ]]; then
  echo 'Final profile gated: first run scripts.validate_models --profile smoke --audio <held-out.wav>' >&2
  exit 1
fi
python_bin=${SPEECHLAB_PYTHON:-"$project/.venv/bin/python"}
export PATH="$(dirname "$python_bin"):$PATH"
kaldi=${SPEECHLAB_KALDI_ROOT:-"$project/kaldi"}
test -x "$kaldi/src/gmmbin/gmm-latgen-faster" || { echo 'Run bash scripts/setup_kaldi.sh first' >&2; exit 1; }
work="$project/runtime/kaldi/$profile"
mkdir -p "$work" "$project/logs"
recipe="$kaldi/egs/mini_librispeech/s5"
[[ $profile == smoke ]] || recipe="$kaldi/egs/librispeech/s5"
if [[ ! -d "$work/local" ]]; then cp -RL "$recipe/local" "$work/local"; fi
for part in steps utils; do
  [[ -e "$work/$part" ]] || ln -s "$kaldi/egs/wsj/s5/$part" "$work/$part"
done
mkdir -p "$work/conf" "$work/data/local/lm" "$work/exp"
# Same as the upstream egs/mini_librispeech/s5/path.sh. OpenFst's own tools (fstcompile,
# fstarcsort, ...) live in tools/openfst/bin, which common_path.sh does not add, and
# utils/prepare_lang.sh needs them.
cat > "$work/path.sh" <<EOF
export KALDI_ROOT="$kaldi"
[ -f "\$KALDI_ROOT/tools/env.sh" ] && . "\$KALDI_ROOT/tools/env.sh"
export PATH="$work/utils:\$KALDI_ROOT/tools/openfst/bin:$work:$(dirname "$python_bin"):\$PATH"
. "\$KALDI_ROOT/tools/config/common_path.sh"
export LC_ALL=C
export PYTHONUNBUFFERED=1
EOF
printf 'export train_cmd=run.pl\nexport decode_cmd=run.pl\n' > "$work/cmd.sh"
cat > "$work/conf/mfcc.conf" <<EOF
--sample-frequency=16000
--frame-length=25
--frame-shift=10
--num-ceps=13
--num-mel-bins=23
--dither=0.0
--use-energy=false
EOF
cd "$work"
. ./path.sh
. ./cmd.sh
exec > >(tee -a "$project/logs/asr_${profile}.log") 2>&1
if ((stage<=0)); then
  for split in train dev test; do
    test -s "$project/data/kaldi/$profile/$split/text" || { echo "Prepare missing $split data"; exit 1; }
    [[ -d data/$split ]] || cp -a "$project/data/kaldi/$profile/$split" "data/$split"
    utils/validate_data_dir.sh --no-feats data/$split
  done
  cp "$project/data/raw/lm/librispeech-vocab.txt" data/local/lm/
  cp "$project/data/raw/lm/librispeech-lexicon.txt" data/local/lm/
  cp "$project/data/raw/lm/3-gram.pruned.3e-7.arpa.gz" data/local/lm/lm_tgsmall.arpa.gz
  local/prepare_dict.sh --stage 3 --nj "$jobs" data/local/lm data/local/lm data/local/dict_nosp
  utils/prepare_lang.sh data/local/dict_nosp '<UNK>' data/local/lang_tmp_nosp data/lang_nosp
  # Upstream format_lms also requires tgmed. Build only the declared small trigram.
  [[ -d data/lang_nosp_test_tgsmall ]] || cp -a data/lang_nosp data/lang_nosp_test_tgsmall
  gunzip -c data/local/lm/lm_tgsmall.arpa.gz | arpa2fst --disambig-symbol='#0' --read-symbol-table=data/lang_nosp_test_tgsmall/words.txt - data/lang_nosp_test_tgsmall/G.fst
  utils/validate_lang.pl --skip-determinization-check data/lang_nosp_test_tgsmall
fi
nj=$jobs
cores=$(getconf _NPROCESSORS_ONLN)
((nj<=cores)) || nj=$cores
for split in train dev test; do
  count=$(wc -l < data/$split/spk2utt)
  ((nj<=count)) || nj=$count
done
if ((stage<=1)); then
  for split in train dev test; do
    if [[ ! -s data/$split/feats.scp ]]; then
      steps/make_mfcc.sh --mfcc-config conf/mfcc.conf --nj "$nj" --cmd run.pl data/$split exp/make_mfcc_$split mfcc
      steps/compute_cmvn_stats.sh data/$split exp/make_mfcc_$split mfcc
    fi
  done
  count=$(wc -l < data/train/text)
  ((count<=500)) || count=500
  utils/subset_data_dir.sh --shortest data/train "$count" data/train_short
fi
if ((stage<=2)); then
  [[ -s exp/mono/final.mdl ]] || steps/train_mono.sh --boost-silence 1.25 --nj "$nj" --cmd run.pl data/train_short data/lang_nosp exp/mono
  [[ -s exp/mono_ali/ali.1.gz ]] || steps/align_si.sh --boost-silence 1.25 --nj "$nj" --cmd run.pl data/train data/lang_nosp exp/mono exp/mono_ali
fi
if ((stage<=3)); then
  [[ -s exp/tri1/final.mdl ]] || steps/train_deltas.sh --boost-silence 1.25 --cmd run.pl 2000 10000 data/train data/lang_nosp exp/mono_ali exp/tri1
fi
if ((stage<=4)); then
  [[ -s exp/tri1/graph/HCLG.fst ]] || utils/mkgraph.sh data/lang_nosp_test_tgsmall exp/tri1 exp/tri1/graph
  steps/decode.sh --nj "$nj" --cmd run.pl exp/tri1/graph data/dev exp/tri1/decode_dev
fi
bundle="$project/artifacts/$profile/asr"
mkdir -p "$bundle"
for part in final.mdl tree; do cp exp/tri1/$part "$bundle/"; done
cp exp/tri1/graph/{HCLG.fst,words.txt} "$bundle/"
cp conf/mfcc.conf "$bundle/"
cp -a data/lang_nosp/phones "$bundle/"
cp data/local/dict_nosp/lexicon.txt "$bundle/"
python -m scripts.bundle_asr --profile "$profile" --work "$work" --bundle "$bundle"
echo 'GMM-HMM bundle created. Review dev scores and freeze decode settings before test evaluation.'
