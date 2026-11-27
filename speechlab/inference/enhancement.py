import numpy as np
import torch
import torch.nn.functional as F

from speechlab.audio.io import AudioRecord
from speechlab.audio.stft import CROP, istft, stft


def enhance_audio(audio, model, config=None):
    device = next(model.parameters()).device
    model.eval()
    n = len(audio.samples)
    stride = CROP // 2
    starts = list(range(0, max(1, n - CROP + 1), stride))
    if n > CROP and starts[-1] != n - CROP:
        starts.append(n - CROP)
    total, denominator = np.zeros(n, np.float64), np.zeros(n, np.float64)
    # Half-sample sine squared has strictly positive boundary weights.
    weights = np.sin(np.pi * (np.arange(CROP) + 0.5) / CROP) ** 2
    with torch.inference_mode():
        for start in starts:
            valid = min(CROP, n - start)
            x = torch.as_tensor(audio.samples[start : start + valid], device=device)
            x = F.pad(x, (0, CROP - valid))
            spectrum = stft(x)
            log = torch.log1p(spectrum.abs())
            padded = F.pad(log[None, None], (0, 7, 0, 7))
            prediction = model(padded)[0, 0].clamp(0, 12)
            reconstructed = istft(torch.expm1(prediction) * torch.exp(1j * torch.angle(spectrum)), CROP)
            y = reconstructed.cpu().numpy()[:valid]
            total[start : start + valid] += y * weights[:valid]
            denominator[start : start + valid] += weights[:valid]
    return AudioRecord(
        (total / denominator).astype(np.float32),
        audio.sample_rate,
        {"phase": "noisy", "overlap": 0.5, "log_magnitude_clip": 12},
    )
