"""MUSAN noise partitions (spec 4.2): one whole category held out for test, files never split."""

from pathlib import Path

import numpy as np
import soundfile as sf

from speechlab.data.manifests import sha256

AUDIO_SUFFIXES = {".wav", ".flac"}


def prepare_noise(directory, seed, held_out_category=None, dev_fraction=0.15):
    """Return {"train", "dev", "test"} rows. Exact duplicate files are kept once."""
    directory = Path(directory)
    bases = sorted(path for path in directory.rglob("noise") if path.is_dir())
    if not bases:
        raise FileNotFoundError(f"No MUSAN noise directory under {directory}; extract musan.tar.gz first")
    base = bases[0]
    categories = sorted(path.name for path in base.iterdir() if path.is_dir())
    if len(categories) < 2:
        raise ValueError("Holding out a noise category needs at least two MUSAN noise categories")
    held = held_out_category or categories[-1]
    if held not in categories:
        raise ValueError(f"Unknown held-out category {held!r}; available {categories}")
    by_category, hashes, duplicates = {category: [] for category in categories}, set(), 0
    for category in categories:
        files = sorted(p for p in (base / category).rglob("*") if p.suffix.lower() in AUDIO_SUFFIXES)
        for path in files:
            digest = sha256(path)
            if digest in hashes:
                duplicates += 1
                continue
            hashes.add(digest)
            info = sf.info(str(path))
            relative = "-".join(path.relative_to(base / category).with_suffix("").parts)
            by_category[category].append(
                {
                    "noise_id": f"musan-{category}-{relative}",
                    "audio_path": str(path.resolve()),
                    "source": "musan",
                    "category": category,
                    "duration_s": info.frames / info.samplerate,
                    "sample_rate_hz": int(info.samplerate),
                    "sha256": digest,
                }
            )
    result = {"train": [], "dev": [], "test": [dict(row, split="test") for row in by_category[held]]}
    pool = [row for category in categories if category != held for row in by_category[category]]
    n_dev = max(1, round(dev_fraction * len(pool)))
    for rank, index in enumerate(np.random.default_rng(seed).permutation(len(pool))):
        split = "dev" if rank < n_dev else "train"
        result[split].append(dict(pool[index], split=split))
    if not result["train"] or not result["test"]:
        raise ValueError("Noise partition left train or test empty")
    for rows in result.values():
        rows.sort(key=lambda row: row["noise_id"])
    print(f"MUSAN noise: held-out test category {held!r}; {duplicates} exact duplicate files excluded")
    return result
