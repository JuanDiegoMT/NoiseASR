from dataclasses import dataclass

import numpy as np
from scipy.signal import fftconvolve, resample_poly

from speechlab.audio.io import AudioRecord
from speechlab.audio.information import capacity, entropy
from speechlab.audio.noise import generate_noise, mix_noise
from speechlab.audio.pcm import quantize


@dataclass
class ChannelResult:
    audio: AudioRecord
    metrics: dict
    clean_reference: AudioRecord


def simulate_channel(audio, settings, noise=None):
    get = settings.get if isinstance(settings, dict) else lambda k, d=None: getattr(settings, k, d)
    rate, bits = get("sampling_frequency", 16000), get("bit_depth", 16)
    if rate not in (4000, 8000, 16000) or audio.sample_rate != 16000:
        raise ValueError("Channel requires 16 kHz input and 4/8/16 kHz PCM")
    x = audio.samples
    taps = get("lti_taps")
    if taps is not None:
        if not len(taps) or len(taps) > 4096 or not np.isfinite(taps).all():
            raise ValueError("Invalid LTI impulse response")
        x = fftconvolve(x, taps)[: len(x)].astype(np.float32)
    clean = AudioRecord(x.copy(), 16000)
    kind = get("noise_type", "none")
    metrics = {
        "acoustic_snr_basis": "uploaded signal (not necessarily clean speech)",
        "gain": 1.0,
        "realized_snr_db": None,
    }
    if kind != "none":
        if noise is None:
            noise = generate_noise(kind, len(x), seed=get("seed", 42))
        mixed = mix_noise(clean, noise, get("snr_db", 5), get("seed", 42))
        x, clean = mixed.mixture.samples, mixed.clean
        metrics.update(gain=mixed.gain, realized_snr_db=mixed.realized_snr_db)
    low = resample_poly(x, rate, 16000) if rate != 16000 else x.copy()
    indices, pcm, clipped = quantize(low, bits)
    restored = resample_poly(pcm, 16000, rate) if rate != 16000 else pcm
    restored = np.pad(restored, (0, max(0, len(x) - len(restored))))[: len(x)]
    bitrate = rate * bits
    metrics.update(
        pcm_bitrate_bps=bitrate,
        symbol_entropy_bits_per_sample=entropy(indices),
        clipped_samples=clipped,
        sampling_frequency_hz=rate,
        bit_depth=bits,
        capacity_bps=None,
        pcm_to_capacity_ratio=None,
        feasible_in_principle=None,
    )
    if get("channel_bandwidth_hz") is not None:
        cap = capacity(get("channel_bandwidth_hz"), get("link_snr_db", 20))
        metrics.update(
            capacity_bps=cap,
            pcm_to_capacity_ratio=bitrate / cap,
            feasible_in_principle=bitrate <= cap,
            capacity_assumptions="Ideal AWGN link; link SNR independent of acoustic SNR",
        )
    return ChannelResult(AudioRecord(restored, 16000), metrics, clean)
