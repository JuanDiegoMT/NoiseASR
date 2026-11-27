import torch
import torch.nn.functional as F
from torch import nn


def log_mel(samples, valid_samples=None):
    x = torch.as_tensor(samples, dtype=torch.float32)
    if x.ndim == 1:
        x = x[None]
    window = torch.hann_window(400, device=x.device)
    spectrum = (
        torch.stft(
            x,
            n_fft=512,
            hop_length=160,
            win_length=400,
            window=window,
            center=True,
            pad_mode="constant",
            return_complex=True,
        )
        .abs()
        .square()
    )

    def to_mel(hz):
        return 2595 * torch.log10(1 + hz / 700)

    ends = to_mel(torch.tensor([20.0, 7600.0], device=x.device))
    hz = 700 * (10 ** (torch.linspace(ends[0], ends[1], 42, device=x.device) / 2595) - 1)
    frequencies = torch.linspace(0, 8000, 257, device=x.device)
    rising = (frequencies[None] - hz[:-2, None]) / (hz[1:-1, None] - hz[:-2, None])
    falling = (hz[2:, None] - frequencies[None]) / (hz[2:, None] - hz[1:-1, None])
    bank = torch.minimum(rising, falling).clamp_min(0)
    features = torch.log((bank @ spectrum).clamp_min(1e-6))
    lengths = torch.as_tensor(
        valid_samples if valid_samples is not None else [x.shape[-1]] * len(x), device=x.device
    ).reshape(-1)
    mask = torch.arange(features.shape[-1], device=x.device)[None] * 160 < lengths[:, None]
    weights = mask[:, None].float()
    count = weights.sum(-1, keepdim=True).clamp_min(1)
    mean = (features * weights).sum(-1, keepdim=True) / count
    std = (((features - mean).square() * weights).sum(-1, keepdim=True) / count).sqrt().clamp_min(1e-5)
    return ((features - mean) / std) * weights, mask


class SpeakerEncoder(nn.Module):
    def __init__(self, num_classes=None):
        super().__init__()
        self.blocks = nn.ModuleList(
            [
                nn.Sequential(nn.Conv1d(40, 128, 5, padding=2), nn.BatchNorm1d(128), nn.ReLU()),
                nn.Sequential(nn.Conv1d(128, 128, 3, dilation=2, padding=2), nn.BatchNorm1d(128), nn.ReLU()),
                nn.Sequential(nn.Conv1d(128, 256, 3, dilation=3, padding=3), nn.BatchNorm1d(256), nn.ReLU()),
            ]
        )
        self.projection = nn.Sequential(nn.Linear(512, 128), nn.ReLU())
        self.classifier = nn.Linear(128, num_classes) if num_classes else None

    def forward(self, log_mel, valid_mask):
        if valid_mask.shape != (log_mel.shape[0], log_mel.shape[-1]) or not valid_mask.any(dim=1).all():
            raise ValueError("Each speaker window needs valid frames")
        weights = valid_mask[:, None].to(log_mel.dtype)
        x = log_mel * weights
        for block in self.blocks:
            x = block(x) * weights
        count = weights.sum(-1).clamp_min(1)
        mean = (x * weights).sum(-1) / count
        variance = ((x - mean[..., None]).square() * weights).sum(-1) / count
        pooled = torch.cat([mean, variance.clamp_min(1e-8).sqrt()], dim=1)
        return F.normalize(self.projection(pooled), dim=1, eps=1e-8)

    def logits(self, features, mask):
        if self.classifier is None:
            raise ValueError("Inference encoder has no training head")
        return self.classifier(self(features, mask))
