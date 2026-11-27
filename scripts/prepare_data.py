import argparse
from pathlib import Path

import numpy as np

from speechlab.data.librispeech import parse_librispeech, write_kaldi
from speechlab.data.manifests import atomic_json, audit_splits, write_jsonl
from speechlab.data.musan import prepare_noise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=["smoke", "final"], default="smoke")
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--force", action="store_true", help="Replace generated manifests, preserving raw audio"
    )
    parser.add_argument(
        "--noise-source",
        choices=["musan", "generated"],
        default="musan",
        help="Generated is a disclosed DSP-only smoke variant, never environmental MUSAN",
    )
    args = parser.parse_args()
    root = Path(args.data_dir)
    corpus = root / "raw/librispeech/LibriSpeech"
    if args.profile == "smoke":
        train = parse_librispeech(corpus / "train-clean-5", "train")
        speakers = sorted({r["speaker_id"] for r in train})
        held = set(np.random.default_rng(args.seed).permutation(speakers)[: max(2, len(speakers) // 10)])
        splits = {
            "train": [r for r in train if r["speaker_id"] not in held],
            "test": [dict(r, split="test") for r in train if r["speaker_id"] in held],
            "dev": parse_librispeech(corpus / "dev-clean-2", "dev"),
        }
    else:
        splits = {
            s: parse_librispeech(corpus / part, s)
            for s, part in [("train", "train-clean-100"), ("dev", "dev-clean"), ("test", "test-clean")]
        }
    audit = audit_splits(splits)
    for split, rows in splits.items():
        write_jsonl(root / "manifests" / args.profile / f"{split}.jsonl", rows, force=args.force)
        write_kaldi(rows, root / "kaldi" / args.profile / split)
    if args.noise_source == "generated":
        if args.profile != "smoke":
            raise ValueError("Generated-noise shortcut is only for initial smoke validation")
        noise = generated_noise(root, args.seed)
    else:
        noise = prepare_noise(root / "raw/musan", args.seed)
    audit["noise"] = audit_splits(noise)
    for split, rows in noise.items():
        write_jsonl(root / "manifests" / args.profile / f"noise_{split}.jsonl", rows, force=args.force)
    audit.update(
        noise_source=args.noise_source,
        profile=args.profile,
        seed=args.seed,
        smoke_test_provenance="speaker-disjoint holdout of mini train" if args.profile == "smoke" else None,
    )
    atomic_json(root / "manifests" / args.profile / "audit.json", audit)
    print(audit)


def generated_noise(root, seed):
    import soundfile as sf
    from speechlab.audio.noise import generate_noise
    from speechlab.data.manifests import sha256

    result = {split: [] for split in ["train", "dev", "test"]}
    for si, split in enumerate(result):
        # Entire impulsive generator family held out. These are generated recordings, not MUSAN.
        kinds = ["impulsive"] if split == "test" else ["white", "pink", "hum"]
        for ki, kind in enumerate(kinds):
            for index in range(2):
                noise_seed = seed + si * 10000 + ki * 100 + index
                # Versioned output prevents reusing the previous seed-independent hum files.
                path = root / "raw/generated_noise_v2" / split / f"{kind}_{noise_seed}.wav"
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists():
                    sf.write(
                        path, 0.1 * generate_noise(kind, 160000, seed=noise_seed), 16000, subtype="PCM_16"
                    )
                result[split].append(
                    {
                        "noise_id": path.stem,
                        "audio_path": str(path.resolve()),
                        "split": split,
                        "source": "generated_dsp_smoke_variant",
                        "category": kind,
                        "duration_s": 10.0,
                        "sample_rate_hz": 16000,
                        "sha256": sha256(path),
                        "seed": noise_seed,
                    }
                )
    return result


if __name__ == "__main__":
    main()
