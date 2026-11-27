import numpy as np


def entropy(indices):
    if not len(indices):
        raise ValueError("Empty symbol sequence")
    counts = np.unique(indices, return_counts=True)[1]
    p = counts / counts.sum()
    return float(-np.sum(p * np.log2(p)))


def capacity(bandwidth_hz, channel_snr_db):
    if bandwidth_hz <= 0 or not np.isfinite([bandwidth_hz, channel_snr_db]).all():
        raise ValueError("Positive finite bandwidth and finite channel SNR required")
    return float(bandwidth_hz * np.logaddexp(0, channel_snr_db * np.log(10) / 10) / np.log(2))


def signal_statistics(samples):
    x = np.asarray(samples, np.float64)
    return {"energy": float(x @ x), "power": float(np.mean(x * x)), "peak": float(np.max(np.abs(x)))}
