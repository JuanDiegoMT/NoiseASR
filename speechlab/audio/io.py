import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf

from speechlab.errors import SpeechLabError
from speechlab.audio.paths import local_audio_path

FORMATS = {
    ".wav": {"wav"},
    ".flac": {"flac"},
    ".mp3": {"mp3"},
    ".m4a": {"mov", "mp4", "m4a", "3gp", "3g2", "mj2"},
    ".ogg": {"ogg"},
    ".webm": {"matroska", "webm"},
}
MAX_BYTES = 50 * 1024 * 1024


@dataclass
class AudioRecord:
    samples: np.ndarray
    sample_rate: int = 16000
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        self.samples = np.asarray(self.samples, dtype=np.float32)
        if self.samples.ndim != 1 or not len(self.samples) or not np.isfinite(self.samples).all():
            raise SpeechLabError("INVALID_AUDIO", "Expected a nonempty finite mono waveform")
        if self.sample_rate <= 0:
            raise ValueError("Sample rate must be positive")

    @property
    def duration_s(self):
        return len(self.samples) / self.sample_rate


def run_command(args, *, timeout=60, cwd=None, env=None, input=None):
    try:
        return subprocess.run(
            args, cwd=cwd, env=env, input=input, capture_output=True, timeout=timeout, check=True
        ).stdout
    except FileNotFoundError as exc:
        raise SpeechLabError(
            "DEPENDENCY_MISSING", f"Required executable unavailable: {args[0]}", 503
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise SpeechLabError("PROCESS_TIMEOUT", f"{Path(args[0]).name} exceeded its time limit", 503) from exc
    except subprocess.CalledProcessError as exc:
        # Never expose potentially private paths/transcripts in an API error.
        raise SpeechLabError(
            "PROCESS_FAILED", f"{Path(args[0]).name} failed (exit {exc.returncode})"
        ) from exc


def load_audio(path, target_sr=16000, *, min_duration=1.0, max_duration=300.0) -> AudioRecord:
    path = local_audio_path(path).resolve()
    if path.suffix.lower() not in FORMATS:
        raise SpeechLabError("UNSUPPORTED_FORMAT", "Use WAV, FLAC, MP3, M4A, OGG or WebM", 415)
    size = path.stat().st_size
    if size == 0:
        raise SpeechLabError("EMPTY_AUDIO", "Audio is empty")
    if size > MAX_BYTES:
        raise SpeechLabError("UPLOAD_TOO_LARGE", "Audio exceeds 50 MiB", 413)
    try:
        probe = json.loads(
            run_command(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-protocol_whitelist",
                    "file,pipe",
                    "-show_format",
                    "-show_streams",
                    "-of",
                    "json",
                    str(path),
                ],
                timeout=15,
            )
        )
        detected = set(probe["format"]["format_name"].split(","))
        streams = [s for s in probe["streams"] if s["codec_type"] == "audio"]
        if not detected & FORMATS[path.suffix.lower()] or len(streams) != 1:
            raise SpeechLabError(
                "INVALID_CONTAINER", "File extension and detected audio container disagree", 415
            )
        stream = streams[0]
        advertised = float(probe["format"].get("duration", 0))
        if advertised > max_duration + 0.02:
            raise SpeechLabError(
                "INVALID_DURATION", f"Audio must be {min_duration:g}–{max_duration:g} seconds"
            )
        # Decode one sample beyond the limit; -t bounds decoded allocation even if metadata lies.
        # Explicit equal-weight downmix; avoid implicit surround/downmix gain policies.
        channels = int(stream["channels"])
        pan = "pan=mono|c0=" + "+".join(f"{1 / channels:.12f}*c{i}" for i in range(channels))
        raw = run_command(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                str(path),
                "-map",
                "0:a:0",
                "-vn",
                "-af",
                pan,
                "-ar",
                str(target_sr),
                "-t",
                str(max_duration + 1 / target_sr),
                "-f",
                "f32le",
                "pipe:1",
            ],
            timeout=45,
        )
        samples = np.frombuffer(raw, dtype="<f4").copy()
        record = AudioRecord(
            samples,
            target_sr,
            {
                "source_sample_rate_hz": int(stream["sample_rate"]),
                "source_channels": channels,
                "codec": stream.get("codec_name"),
                "container": sorted(detected),
                "downmix": "equal channel average",
                "gain": 1.0,
            },
        )
        if not min_duration <= record.duration_s <= max_duration:
            raise SpeechLabError(
                "INVALID_DURATION", f"Audio must be {min_duration:g}–{max_duration:g} seconds"
            )
        return record
    except (KeyError, ValueError, json.JSONDecodeError) as exc:
        raise SpeechLabError("INVALID_AUDIO", "Cannot parse audio metadata") from exc


def save_audio(path, audio: AudioRecord):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    clipping = int(np.count_nonzero((audio.samples < -1) | (audio.samples >= 1)))
    sf.write(path, np.clip(audio.samples, -1, 1 - 1 / 32768), audio.sample_rate, subtype="PCM_16")
    return {"clipped_samples": clipping, "encoding": "PCM16"}


def read_wave(row):
    """Read corpus audio without importing the training stack."""
    samples, rate = sf.read(local_audio_path(row["audio_path"]), dtype="float32", always_2d=True)
    samples = samples.mean(1)
    if rate != 16000:
        from scipy.signal import resample_poly

        samples = resample_poly(samples, 16000, rate).astype(np.float32)
    return samples


def waveform_envelope(audio, buckets=2000):
    step = max(1, int(np.ceil(len(audio.samples) / buckets)))
    return {
        "duration_s": audio.duration_s,
        "bucket_s": step / audio.sample_rate,
        "min": [float(audio.samples[i : i + step].min()) for i in range(0, len(audio.samples), step)],
        "max": [float(audio.samples[i : i + step].max()) for i in range(0, len(audio.samples), step)],
    }
