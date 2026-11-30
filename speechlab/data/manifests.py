"""Hashes, atomic JSON/JSONL writing and split-leakage audits."""

import hashlib
import json
import os
import tempfile
from pathlib import Path

import numpy as np

from speechlab.audio.paths import local_audio_path

# Identities that must never be shared between train/dev/test partitions.
IDENTITY_KEYS = ("sha256", "utt_id", "speaker_id", "recording_id", "noise_id")


def sha256(path):
    with local_audio_path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _default(value):
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (set, frozenset)):
        return sorted(value)
    raise TypeError(f"Not JSON serializable: {type(value).__name__}")


def _dumps(value, **options):
    # Undefined or infinite measurements are stored as null, never as nonstandard NaN/Infinity.
    return json.dumps(value, ensure_ascii=False, allow_nan=False, default=_default, **options)


def atomic_text(path, text):
    """Write through a temporary file in the same directory, then rename over the target."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return path


def atomic_json(path, value):
    return atomic_text(path, _dumps(value, indent=2) + "\n")


def read_jsonl(path):
    text = local_audio_path(path).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def write_jsonl(path, rows, force=False):
    """Write one sorted-key JSON object per line. A different existing manifest needs ``force``."""
    path = Path(path)
    text = "".join(_dumps(row, sort_keys=True) + "\n" for row in rows)
    if path.exists() and not force:
        if path.read_text(encoding="utf-8") == text:
            return path
        raise FileExistsError(f"{path} exists with different content; rerun with --force to replace it")
    return atomic_text(path, text)


def audit_splits(splits):
    """Raise on any identity shared by two partitions; return actual per-partition counts."""
    owners = {}
    for split, rows in splits.items():
        for row in rows:
            for key in IDENTITY_KEYS:
                value = row.get(key)
                if value is None:
                    continue
                first = owners.setdefault((key, value), split)
                if first != split:
                    raise ValueError(f"Split leakage: {key} {value!r} appears in {first} and {split}")
    categories = {
        split: {row["category"] for row in rows if row.get("category") is not None}
        for split, rows in splits.items()
    }
    shared = categories.get("train", set()) & categories.get("test", set())
    if shared:
        raise ValueError(f"Split leakage: test noise categories {sorted(shared)} also occur in train")
    report = {}
    for split, rows in splits.items():
        hashes = [row["sha256"] for row in rows if row.get("sha256")]
        entry = {
            "items": len(rows),
            "hours": round(sum(float(row.get("duration_s") or 0) for row in rows) / 3600, 4),
            "duplicate_audio": len(hashes) - len(set(hashes)),
        }
        speakers = {row["speaker_id"] for row in rows if row.get("speaker_id") is not None}
        if speakers:
            entry["speakers"] = len(speakers)
        if categories[split]:
            entry["categories"] = sorted(categories[split])
        report[split] = entry
    report["checked_keys"] = [
        key for key in IDENTITY_KEYS if any(key in row for rows in splits.values() for row in rows)
    ]
    return report
