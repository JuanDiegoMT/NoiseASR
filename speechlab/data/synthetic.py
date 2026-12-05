"""Synthetic multi-speaker conversations from complete corpus utterances (spec 4.3, DATA.md)."""

from pathlib import Path

import numpy as np

from speechlab.audio.io import AudioRecord, read_wave, save_audio
from speechlab.audio.noise import mix_noise
from speechlab.data.manifests import atomic_json, atomic_text

SAMPLE_RATE = 16000
MAX_SPEAKERS = 6
MAX_TURNS = 20
GAP_RANGE_S = (0.15, 0.9)
LENGTH_RANGE_S = (15.0, 120.0)
# Inside the accepted 15-120 s, aim for 20-60 s so the CPU benchmark stays affordable.
TARGET_RANGE_S = (20.0, 60.0)
SNR_RANGE_DB = (0.0, 20.0)


def _gap(rng):
    return int(round(rng.uniform(*GAP_RANGE_S) * SAMPLE_RATE))


def _choose_turns(by_speaker, speakers, rng):
    available = sorted(by_speaker)
    if not 1 <= speakers <= min(MAX_SPEAKERS, len(available)):
        raise ValueError(f"Cannot draw {speakers} speakers from {len(available)} available")
    chosen = [available[i] for i in rng.choice(len(available), speakers, replace=False)]
    order = [chosen[i] for i in rng.permutation(speakers)]  # every chosen speaker appears once first
    min_turns = max(3, speakers)
    target = rng.uniform(*TARGET_RANGE_S)
    turns, used, estimate = [], set(), 0.0
    while len(turns) < MAX_TURNS:
        if len(turns) < len(order):
            speaker = order[len(turns)]
        elif len(turns) >= min_turns and estimate >= target:
            break
        else:
            others = [s for s in chosen if s != turns[-1][0]] or chosen
            speaker = others[int(rng.integers(len(others)))]
        unused = [row for row in by_speaker[speaker] if row["utt_id"] not in used]
        if not unused:
            if len(turns) >= max(min_turns, len(order)):
                break
            raise ValueError(f"Speaker {speaker} has no unused utterance left")
        row = unused[int(rng.integers(len(unused)))]
        used.add(row["utt_id"])
        turns.append((speaker, row))
        estimate += row["duration_s"] + sum(GAP_RANGE_S) / 2
    if len(turns) < min_turns:
        raise ValueError(f"Only {len(turns)} turns; at least {min_turns} required")
    return turns


def generate_conversation(rows, noise, out_dir, key, split, speakers, seed):
    """Write one sequential conversation, its noisy copy, RTTM and JSON reference.

    A draw that breaks a rule (speakers, turns, 15-120 s) raises ValueError before anything is
    written; generate_conversations retries with another seed.
    """
    rng = np.random.default_rng(seed)
    if any(row.get("split", split) != split for row in [*rows, *noise]):
        raise ValueError(f"Rows from another split were passed for {split}")
    if not noise:
        raise ValueError(f"No {split} noise recordings available")
    by_speaker = {}
    for row in rows:
        by_speaker.setdefault(row["speaker_id"], []).append(row)
    turns = _choose_turns(by_speaker, speakers, rng)

    pieces, segments = [], []
    cursor = _gap(rng)
    pieces.append(np.zeros(cursor, np.float32))
    for index, (speaker, row) in enumerate(turns):
        if index:
            gap = _gap(rng)
            pieces.append(np.zeros(gap, np.float32))
            cursor += gap
        wave = read_wave(row)
        segments.append(
            {
                "speaker_id": speaker,
                "start_sample": cursor,
                "end_sample": cursor + len(wave),
                "start_s": cursor / SAMPLE_RATE,
                "end_s": (cursor + len(wave)) / SAMPLE_RATE,
                "text": row["transcript"],
                "source_utt_id": row["utt_id"],
            }
        )
        pieces.append(wave)
        cursor += len(wave)
    pieces.append(np.zeros(_gap(rng), np.float32))
    clean = np.concatenate(pieces)
    length_s = len(clean) / SAMPLE_RATE
    if not LENGTH_RANGE_S[0] <= length_s <= LENGTH_RANGE_S[1]:
        raise ValueError(f"Conversation length {length_s:.1f} s outside {LENGTH_RANGE_S} s")

    # One continuous noise track; SNR measured on the speech turns, one common headroom gain.
    noise_row = noise[int(rng.integers(len(noise)))]
    snr_db = float(rng.uniform(*SNR_RANGE_DB))
    active = np.zeros(len(clean), bool)
    for segment in segments:
        active[segment["start_sample"] : segment["end_sample"]] = True
    mixture = mix_noise(
        AudioRecord(clean, SAMPLE_RATE), read_wave(noise_row), snr_db, int(rng.integers(2**31)), active
    )

    out_dir = Path(out_dir)
    clean_path, noisy_path = out_dir / f"{key}_clean.wav", out_dir / f"{key}_noisy.wav"
    save_audio(clean_path, mixture.clean)
    save_audio(noisy_path, mixture.mixture)
    rttm = "".join(
        f"SPEAKER {key} 1 {s['start_s']:.3f} {s['end_s'] - s['start_s']:.3f} "
        f"<NA> <NA> {s['speaker_id']} <NA> <NA>\n"
        for s in segments
    )
    rttm_path = atomic_text(out_dir / f"{key}.rttm", rttm)
    result = {
        "recording_id": key,
        "split": split,
        "speaker_count": len({s["speaker_id"] for s in segments}),
        "segments": segments,
        "duration_s": length_s,
        "num_samples": int(len(clean)),
        "sample_rate_hz": SAMPLE_RATE,
        "clean_path": str(clean_path.resolve()),
        "noisy_path": str(noisy_path.resolve()),
        "rttm_path": str(rttm_path.resolve()),
        "noise_id": noise_row["noise_id"],
        "noise_category": noise_row.get("category"),
        "snr_db": snr_db,
        "realized_snr_db": mixture.realized_snr_db,
        "snr_basis": "speech turns only",
        "gain": mixture.gain,
        "overlap": False,
        "seed": seed,
        "source": "synthetic conversation of complete corpus utterances",
    }
    atomic_json(out_dir / f"{key}.json", result)
    return result
