import numpy as np


def quantize(samples, bits):
    if bits not in (4, 8, 16):
        raise ValueError("Use 4, 8 or 16 bits")
    x = np.asarray(samples)
    if not np.isfinite(x).all():
        raise ValueError("PCM samples must be finite")
    levels = 2**bits
    delta = 2 / levels
    indices = np.clip(np.floor((x + 1) / delta), 0, levels - 1).astype(np.uint16)
    reconstructed = (-1 + (indices.astype(np.float64) + 0.5) * delta).astype(np.float32)
    return indices, reconstructed, int(np.count_nonzero((x < -1) | (x >= 1)))


def serialize(indices, bits):
    q = np.asarray(indices, np.uint16)
    return ((q[:, None] >> np.arange(bits - 1, -1, -1)) & 1).astype(np.uint8).ravel()


def deserialize(bitstream, bits):
    stream = np.asarray(bitstream, np.uint8)
    if len(stream) % bits or np.any(stream > 1):
        raise ValueError("Invalid MSB-first PCM bits")
    return (stream.reshape(-1, bits) @ (1 << np.arange(bits - 1, -1, -1))).astype(np.uint16)
