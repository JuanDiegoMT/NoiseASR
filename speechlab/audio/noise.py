from dataclasses import dataclass

import numpy as np

from speechlab.audio.io import AudioRecord


@dataclass
class MixtureRecord:
    mixture: AudioRecord
    clean: AudioRecord
    noise: AudioRecord
    gain: float
    realized_snr_db: float


def generate_noise(kind, length, sample_rate=16000, seed=42, hum_hz=60):
    rng = np.random.default_rng(seed)
    if kind == "white":
        noise = rng.normal(size=length)
    elif kind == "pink":
        spectrum = np.fft.rfft(rng.normal(size=length))
        frequencies = np.fft.rfftfreq(length, 1 / sample_rate)
        spectrum[0] = 0
        spectrum[1:] /= np.sqrt(frequencies[1:])
        noise = np.fft.irfft(spectrum, n=length)
    elif kind == "hum":
        t = np.arange(length) / sample_rate
        phases = rng.uniform(0, 2 * np.pi, 5)
        noise = sum(np.sin(2 * np.pi * hum_hz * h * t + phases[h-1]) / h for h in range(1, 6))
    elif kind == "impulsive":
        noise = rng.normal(size=length) * (rng.random(length) < 0.005)
    else:
        raise ValueError("Environmental/babble noise requires a licensed audio source")
    return np.asarray(noise, np.float32)


def mix_noise(clean, noise, snr_db, seed=42, active_mask=None) -> MixtureRecord:
    samples = clean.samples if isinstance(clean, AudioRecord) else np.asarray(clean, np.float32)
    sr = clean.sample_rate if isinstance(clean, AudioRecord) else 16000
    noise = noise.samples if isinstance(noise, AudioRecord) else np.asarray(noise, np.float32)
    if not len(noise) or not np.isfinite(noise).all() or not np.isfinite(snr_db):
        raise ValueError("Noise and SNR must be finite and nonempty")
    rng = np.random.default_rng(seed)
    tiled = np.tile(noise, int(np.ceil(len(samples) / len(noise))) + 1)
    offset = int(rng.integers(0, len(noise)))
    v = tiled[offset : offset + len(samples)].astype(np.float64)
    v -= v.mean()
    mask = np.ones(len(samples), bool) if active_mask is None else np.asarray(active_mask, bool)
    ps, pv = np.mean(samples[mask].astype(np.float64) ** 2), np.mean(v[mask] ** 2)
    if not ps > 0 or not pv > 0:
        raise ValueError("Cannot mix zero-power speech/noise")
    v *= np.sqrt(ps / (pv * 10 ** (snr_db / 10)))
    mixture = samples + v
    gain = min(1.0, 0.99 / max(float(np.max(np.abs(mixture))), float(np.max(np.abs(samples)))))
    s, v, x = samples * gain, v * gain, mixture * gain
    measured = float(10 * np.log10(np.mean(s[mask] ** 2) / np.mean(v[mask] ** 2)))
    return MixtureRecord(AudioRecord(x, sr), AudioRecord(s, sr), AudioRecord(v, sr), gain, measured)
