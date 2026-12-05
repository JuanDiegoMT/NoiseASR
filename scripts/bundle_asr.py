import argparse
import subprocess
from pathlib import Path

from speechlab.data.manifests import atomic_json, sha256

# scripts/train_asr.sh runs this from the Kaldi work directory, so resolve repository paths from here.
ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--profile", required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--bundle", type=Path, required=True)
    a = p.parse_args()
    commit = (ROOT / "artifacts/kaldi_version.txt").read_text().strip()
    versions = {path.name: sha256(path) for path in a.bundle.iterdir() if path.is_file()}
    data = ROOT / "data/manifests" / a.profile
    metadata = {
        "profile": a.profile,
        "kaldi_commit": commit,
        "bundle_hashes": versions,
        "training_hashes": {p.name: sha256(p) for p in data.glob("*.jsonl")},
        "feature_pipeline": "13 MFCC, speaker mean CMVN (variance false), order-2 deltas =39 dimensions",
        "optimizer": "Kaldi maximum-likelihood re-estimation and forced/Viterbi alignment; no Adam",
        "decode": {"acoustic_scale": 0.1, "lm_weight": 10.0, "word_insertion_penalty": 0.0},
        "decode_selection": "Defaults only; review actual dev scoring before freezing final evaluation",
        "external_lm": "OpenSLR SLR11 small pruned trigram; not trained on test references",
        "feature_dimension": subprocess.check_output(
            ["feat-to-dim", f"scp:{a.work / 'data/dev/feats.scp'}", "-"], text=True
        ).strip(),
    }
    atomic_json(a.bundle / "metadata.json", metadata)


if __name__ == "__main__":
    main()
