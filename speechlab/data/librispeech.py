"""LibriSpeech parsing (spec 4.2) and Kaldi data-directory export."""

import shlex
from pathlib import Path

import soundfile as sf

from speechlab.audio.paths import linux_audio_path
from speechlab.data.manifests import atomic_text, sha256


def parse_librispeech(directory, split):
    """Pair every speaker/chapter/utterance FLAC with its *.trans.txt line. Text is never inferred."""
    directory = Path(directory)
    if not directory.is_dir():
        raise FileNotFoundError(f"LibriSpeech partition not found: {directory}")
    rows, seen = [], set()
    for transcripts in sorted(directory.glob("*/*/*.trans.txt")):
        speaker, chapter = transcripts.parent.parent.name, transcripts.parent.name
        for line in transcripts.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            utt_id, _, text = line.strip().partition(" ")
            text = " ".join(text.split())
            if not utt_id.startswith(f"{speaker}-{chapter}-"):
                raise ValueError(f"Utterance {utt_id} listed outside {speaker}/{chapter}")
            if not text:
                raise ValueError(f"Empty transcript for {utt_id}")
            if utt_id in seen:
                raise ValueError(f"Duplicate utterance {utt_id}")
            audio = (transcripts.parent / f"{utt_id}.flac").resolve()
            if not audio.is_file():
                raise FileNotFoundError(f"Transcript without audio: {audio}")
            info = sf.info(str(audio))
            seen.add(utt_id)
            rows.append(
                {
                    "utt_id": utt_id,
                    "audio_path": str(audio),
                    "speaker_id": f"librispeech:{speaker}",
                    "chapter_id": chapter,
                    "recording_id": f"{speaker}-{chapter}",
                    "transcript": text,
                    "duration_s": info.frames / info.samplerate,
                    "num_samples": int(info.frames),
                    "sample_rate_hz": int(info.samplerate),
                    "channels": int(info.channels),
                    "split": split,
                    "source": "librispeech",
                    "sha256": sha256(audio),
                }
            )
    orphans = sorted(path.stem for path in directory.glob("*/*/*.flac") if path.stem not in seen)
    if orphans:
        raise ValueError(f"{len(orphans)} audio files have no transcript, e.g. {orphans[:3]}")
    if not rows:
        raise ValueError(f"No LibriSpeech utterances under {directory}")
    return rows


def kaldi_speaker(row):
    # Kaldi wants speaker IDs to prefix utterance IDs, so sorting by either gives the same order.
    return row["utt_id"].split("-", 1)[0]


def write_kaldi(rows, directory):
    """Write sorted wav.scp, text, utt2spk and spk2utt; FLAC is decoded through sox."""
    directory = Path(directory)
    wav, text, utt2spk, spk2utt, seen = [], [], [], {}, set()
    for row in sorted(rows, key=lambda r: r["utt_id"]):
        utt, speaker = row["utt_id"], kaldi_speaker(row)
        if utt in seen or any(c.isspace() for c in utt) or not utt.startswith(speaker + "-"):
            raise ValueError(f"Unsafe or duplicate Kaldi utterance ID: {utt!r}")
        seen.add(utt)
        source = shlex.quote(linux_audio_path(row["audio_path"]))
        wav.append(f"{utt} sox {source} -t wav -r 16000 -c 1 -b 16 - |")
        text.append(f"{utt} {' '.join(row['transcript'].split())}")
        utt2spk.append(f"{utt} {speaker}")
        spk2utt.setdefault(speaker, []).append(utt)  # first-appearance order, as utt2spk_to_spk2utt.pl
    files = {
        "wav.scp": wav,
        "text": text,
        "utt2spk": utt2spk,
        "spk2utt": [f"{speaker} {' '.join(utts)}" for speaker, utts in spk2utt.items()],
    }
    for name, lines in files.items():
        atomic_text(directory / name, "".join(line + "\n" for line in lines))
    return directory
