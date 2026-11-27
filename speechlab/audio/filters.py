import numpy as np
from scipy import signal

from speechlab.audio.io import AudioRecord


def filter_sos(profile="bandpass", sample_rate=16000, cutoff=None):
    if profile == "highpass":
        return signal.butter(4, cutoff or 80, "highpass", fs=sample_rate, output="sos")
    if profile == "bandpass":
        return signal.butter(4, cutoff or [100, 3800], "bandpass", fs=sample_rate, output="sos")
    if profile == "notch":
        b, a = signal.iirnotch(cutoff or 60, 30, fs=sample_rate)
        return signal.tf2sos(b, a)
    raise ValueError("Unknown classical profile")


def apply_classical(audio, profile="bandpass", cutoff=None):
    if profile == "none":
        return AudioRecord(audio.samples.copy(), audio.sample_rate, {"filter": "identity"})
    if profile == "ideal":
        lo, hi = cutoff or (100, 3800)
        if not 0 <= lo < hi < audio.sample_rate / 2:
            raise ValueError("Invalid ideal cutoff")
        frequencies = np.fft.rfftfreq(len(audio.samples), 1 / audio.sample_rate)
        spectrum = np.fft.rfft(audio.samples)
        spectrum[(frequencies < lo) | (frequencies > hi)] = 0
        y = np.fft.irfft(spectrum, n=len(audio.samples))
        return AudioRecord(y, audio.sample_rate, {"filter": "ideal noncausal FFT mask"})
    sos = filter_sos(profile, audio.sample_rate, cutoff)
    # filtfilt default padding fails for very short signals. Causal fallback is explicit.
    short = len(audio.samples) <= 3 * (2 * len(sos) + 1)
    y = signal.sosfilt(sos, audio.samples) if short else signal.sosfiltfilt(sos, audio.samples)
    return AudioRecord(y, audio.sample_rate, {"filter": profile, "causal_short_fallback": short})
