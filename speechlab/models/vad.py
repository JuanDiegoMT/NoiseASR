from dataclasses import dataclass

import numpy as np
from scipy.ndimage import median_filter


@dataclass(frozen=True)
class Interval:
    start_s: float
    end_s: float


def detect_speech(audio, config=None):
    if audio.sample_rate != 16000:
        raise ValueError("WebRTC baseline expects 16 kHz")
    if not np.any(audio.samples):
        return []
    import webrtcvad

    vad = webrtcvad.Vad((config or {}).get("mode", 2))
    frame = 480
    pcm = (np.clip(audio.samples, -1, 1 - 1 / 32768) * 32768).astype("<i2")
    flags = []
    for start in range(0, len(pcm), frame):
        chunk = np.pad(pcm[start : start + frame], (0, max(0, start + frame - len(pcm))))
        flags.append(vad.is_speech(chunk.tobytes(), 16000))
    flags = median_filter(np.asarray(flags, np.uint8), size=5, mode="constant")
    edges = np.diff(np.r_[0, flags, 0].astype(int))
    intervals = list(zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)))
    merged = []
    for start, end in intervals:
        if merged and start - merged[-1][1] <= 5:
            merged[-1] = (merged[-1][0], end)
        else:
            merged.append((start, end))
    padded = []
    for start, end in merged:
        if end - start < 5:
            continue
        a, b = max(0, start * 0.03 - 0.06), min(audio.duration_s, end * 0.03 + 0.06)
        if padded and a <= padded[-1].end_s:
            padded[-1] = Interval(padded[-1].start_s, b)
        else:
            padded.append(Interval(a, b))
    return padded
