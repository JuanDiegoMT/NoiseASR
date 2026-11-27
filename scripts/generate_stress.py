"""Explicit stress data, never included in training or threshold tuning."""

import argparse
from pathlib import Path

import numpy as np

from speechlab.audio.io import AudioRecord, save_audio
from speechlab.audio.noise import generate_noise
from speechlab.data.manifests import read_jsonl, write_jsonl
from speechlab.training.common import read_wave


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--profile", choices=["smoke", "final"], default="smoke")
    p.add_argument("--count", type=int, default=10)
    p.add_argument("--seed", type=int, default=9081)
    a = p.parse_args()
    rows = read_jsonl(f"data/manifests/{a.profile}/test.jsonl")
    out = Path(f"data/synthetic/{a.profile}/stress")
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(a.seed)
    results = []
    for index in range(a.count):
        first = rows[int(rng.integers(len(rows)))]
        alternatives = [r for r in rows if r["speaker_id"] != first["speaker_id"]]
        second = alternatives[int(rng.integers(len(alternatives)))]
        x, y = read_wave(first), read_wave(second)
        overlap = min(len(x), len(y)) // 4
        start = max(0, len(x) - overlap)
        signal = np.zeros(max(len(x), start + len(y)), np.float32)
        signal[: len(x)] += x
        signal[start : start + len(y)] += y
        gain = min(1.0, 0.99 / float(np.max(np.abs(signal))))
        signal *= gain
        key = f"stress_overlap_{index:04d}"
        path = out / f"{key}.wav"
        if path.exists():
            raise FileExistsError("Stress data exists; choose a new profile/output rather than overwrite")
        save_audio(path, AudioRecord(signal))
        results.append(
            {
                "recording_id": key,
                "audio_path": str(path.resolve()),
                "split": "test",
                "overlap": True,
                "overlap_samples": overlap,
                "gain": gain,
                "seed": a.seed,
                "segments": [
                    {
                        "speaker_id": first["speaker_id"],
                        "start_s": 0.0,
                        "end_s": len(x) / 16000,
                        "text": first["transcript"],
                        "source_utt_id": first["utt_id"],
                    },
                    {
                        "speaker_id": second["speaker_id"],
                        "start_s": start / 16000,
                        "end_s": (start + len(y)) / 16000,
                        "text": second["transcript"],
                        "source_utt_id": second["utt_id"],
                    },
                ],
            }
        )
    for kind in ["silence", "noisy_silence"]:
        path = out / f"{kind}.wav"
        if path.exists():
            raise FileExistsError(path)
        signal = (
            np.zeros(160000, np.float32)
            if kind == "silence"
            else 0.03 * generate_noise("pink", 160000, seed=a.seed)
        )
        save_audio(path, AudioRecord(signal))
        results.append(
            {
                "recording_id": kind,
                "audio_path": str(path.resolve()),
                "split": "test",
                "segments": [],
                "overlap": False,
                "seed": a.seed,
            }
        )
    write_jsonl(f"data/manifests/{a.profile}/stress_test.jsonl", results)
    print(f"Generated {len(results)} actual stress WAVs and references; no model evaluation claimed")


if __name__ == "__main__":
    main()
