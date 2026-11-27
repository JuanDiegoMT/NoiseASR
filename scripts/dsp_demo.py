"""Measured synthetic signal demonstrations, not model-quality results."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.signal import sosfreqz

from speechlab.audio.filters import apply_classical, filter_sos
from speechlab.audio.information import capacity, entropy
from speechlab.audio.io import AudioRecord, save_audio
from speechlab.audio.noise import generate_noise, mix_noise
from speechlab.audio.pcm import quantize
from speechlab.evaluation.metrics import snr


def main():
    out = Path("results/dsp_demo")
    out.mkdir(parents=True, exist_ok=True)
    t = np.arange(32000) / 16000
    source = AudioRecord(0.2 * np.sin(2 * np.pi * 440 * t) + 0.1 * np.sin(2 * np.pi * 1100 * t))
    mixture = mix_noise(source, generate_noise("hum", len(t)), 0, 42)
    filtered = apply_classical(mixture.mixture, "notch")
    fig, axes = plt.subplots(3, 1, figsize=(10, 6), sharex=True)
    for ax, (name, audio) in zip(
        axes,
        [("Clean synthetic tones", mixture.clean), ("0 dB hum", mixture.mixture), ("60 Hz notch", filtered)],
    ):
        ax.plot(t[:3200], audio.samples[:3200])
        ax.set_ylabel(name)
        save_audio(out / f"{name.split()[0].lower()}.wav", audio)
    axes[-1].set_xlabel("Time (s)")
    fig.tight_layout()
    fig.savefig(out / "waveforms.png")
    plt.close(fig)
    f, h = sosfreqz(filter_sos("bandpass"), worN=4096, fs=16000)
    fig, axes = plt.subplots(3, 1, figsize=(8, 7))
    axes[0].plot(f, 20 * np.log10(abs(h).clip(1e-8)))
    axes[0].set(ylabel="Magnitude (dB)", ylim=(-100, 5))
    axes[1].plot(f, np.unwrap(np.angle(h)))
    axes[1].set(ylabel="Phase (rad)", xlabel="Frequency (Hz)")
    impulse = np.zeros(1600)
    impulse[0] = 1
    response = apply_classical(AudioRecord(impulse)).samples
    axes[2].plot(np.arange(len(response)) / 16000, response)
    axes[2].set(xlabel="Time (s)", ylabel="Offline impulse")
    fig.tight_layout()
    fig.savefig(out / "filter_response.png")
    plt.close(fig)
    values = []
    for bits in [4, 8, 16]:
        indices, reconstructed, clipping = quantize(mixture.clean.samples, bits)
        values.append(
            {
                "bits": bits,
                "entropy_bits_per_sample": entropy(indices),
                "snr_db": snr(mixture.clean.samples, reconstructed)["value_db"],
                "clipped_samples": clipping,
            }
        )
    pd.DataFrame(values).to_csv(out / "pcm_tones.csv", index=False)
    fig, ax = plt.subplots()
    for bandwidth in [2000, 4000, 8000]:
        x = np.arange(-10, 41)
        ax.plot(x, [capacity(bandwidth, s) / 1000 for s in x], label=f"{bandwidth} Hz")
    ax.axhline(256, color="gray", linestyle="--", label="16 kHz PCM16 · 256 kbit/s")
    ax.set(
        xlabel="Receiver link SNR (dB; independent of acoustic SNR)", ylabel="Ideal AWGN capacity (kbit/s)"
    )
    ax.legend()
    fig.savefig(out / "capacity.png")
    plt.close(fig)
    (out / "README.md").write_text(
        "These are actual DSP calculations on generated sinusoids, not speech recognition or trained-model experiments. No WER/DER is asserted.\n"
    )
    print(out)


if __name__ == "__main__":
    main()
