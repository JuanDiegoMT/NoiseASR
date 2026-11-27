"""Select a clustering threshold on development conversations only."""

import argparse
from pathlib import Path

import numpy as np

from app.services.model_registry import ModelRegistry
from speechlab.audio.io import load_audio
from speechlab.config import load_config
from speechlab.data.manifests import atomic_json, read_jsonl, sha256
from speechlab.evaluation.metrics import diarization_counts
from speechlab.inference.diarization import diarize
from speechlab.models.vad import detect_speech


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/smoke.yaml")
    parser.add_argument("--thresholds", nargs="+", type=float, default=np.arange(0.15, 0.601, 0.05).tolist())
    args = parser.parse_args()
    config = load_config(args.config)
    manifest = Path(config.data_dir) / "manifests" / config.profile / "conversations_dev.jsonl"
    rows = read_jsonl(manifest)
    model = ModelRegistry(config).get("speaker")
    scores = []
    for threshold in args.thresholds:
        numerator = denominator = count_errors = 0.0
        for row in rows:
            audio = load_audio(row["noisy_path"])
            turns = diarize(
                audio, detect_speech(audio), model, config.speaker.model_dump() | {"threshold": threshold}
            )
            detail = diarization_counts(row["segments"], [vars(t) for t in turns], audio.duration_s)
            numerator += detail["der_miss"] + detail["der_fa"] + detail["der_conf"]
            denominator += detail["der_ref_seconds"]
            count_errors += abs(len({t.speaker_id for t in turns}) - row["speaker_count"])
        if not denominator:
            raise ValueError("No development reference speech time")
        scores.append(
            {"threshold": threshold, "der": numerator / denominator, "count_mae": count_errors / len(rows)}
        )
        print(scores[-1], flush=True)
    best = min(scores, key=lambda s: (s["der"], s["count_mae"], s["threshold"]))
    atomic_json(
        Path(config.artifact_dir) / "speaker/calibration.json",
        {
            "selection": "lowest dev corpus DER, then count MAE",
            "threshold": best["threshold"],
            "scores": scores,
            "dev_manifest_sha256": sha256(manifest),
            "test_tuned": False,
            "speaker_checkpoint_sha256": sha256(Path(config.artifact_dir) / "speaker/inference.pt"),
        },
    )


if __name__ == "__main__":
    main()
