import torch
import torch.nn.functional as F

N_FFT, HOP, CROP = 512, 128, 32768


def stft(samples):
    x = torch.as_tensor(samples, dtype=torch.float32)
    return torch.stft(
        x,
        n_fft=N_FFT,
        hop_length=HOP,
        win_length=N_FFT,
        window=torch.hann_window(N_FFT, device=x.device),
        center=True,
        pad_mode="constant",
        return_complex=True,
    )


def istft(spectrum, length):
    return torch.istft(
        spectrum,
        n_fft=N_FFT,
        hop_length=HOP,
        win_length=N_FFT,
        window=torch.hann_window(N_FFT, device=spectrum.device),
        center=True,
        length=length,
    )


def log_magnitude(samples):
    return torch.log1p(stft(samples).abs())


def padded_magnitude(samples, valid_samples=None):
    x = torch.as_tensor(samples, dtype=torch.float32)
    n = len(x) if valid_samples is None else valid_samples
    x = F.pad(x[:CROP], (0, max(0, CROP - len(x))))
    mag = log_magnitude(x)
    # Frame center must lie in the original support. High-end frequency/time padding is excluded.
    valid = (torch.arange(mag.shape[-1]) * HOP < n).float()
    mask = valid[None, :].expand_as(mag)
    return F.pad(mag[None], (0, 7, 0, 7)), mask[None]
