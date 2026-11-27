import itertools

import numpy as np
import pytest
import torch
from scipy.signal import sosfreqz

from experiments.algorithms.gmm import diagonal_gmm_loglikelihood
from experiments.algorithms.viterbi import viterbi
from speechlab.audio.channel import simulate_channel
from speechlab.audio.filters import apply_classical, filter_sos
from speechlab.audio.information import capacity, entropy
from speechlab.audio.io import AudioRecord
from speechlab.audio.noise import generate_noise, mix_noise
from speechlab.audio.pcm import deserialize, quantize, serialize
from speechlab.audio.stft import istft, padded_magnitude, stft


@pytest.mark.parametrize("n", [1, 127, 511, 16000, 32768, 49153])
def test_stft_roundtrip(n):
    x = torch.randn(n)
    spectrum = stft(x)
    reconstructed = istft(spectrum, n)
    assert reconstructed.shape == x.shape
    torch.testing.assert_close(reconstructed, x, atol=1e-5, rtol=1e-5)
    if n == 32768:
        assert spectrum.shape == (257, 257)


def test_padding_mask():
    x, mask = padded_magnitude(np.ones(1000, np.float32))
    assert x.shape == (1, 264, 264)
    assert mask.shape == (1, 257, 257)
    assert mask.sum() == 257 * 8


@pytest.mark.parametrize("kind", ["white", "pink", "hum", "impulsive"])
def test_target_noise_snr(tone, kind):
    noise = generate_noise(kind, 17000, seed=12)
    result = mix_noise(tone, noise, -5, seed=7)
    assert abs(result.realized_snr_db + 5) < 0.1
    assert np.max(np.abs(result.mixture.samples)) <= 0.991
    np.testing.assert_array_equal(result.mixture.samples, mix_noise(tone, noise, -5, seed=7).mixture.samples)
    np.testing.assert_allclose(result.clean.samples + result.noise.samples, result.mixture.samples, atol=1e-7)


def test_zero_energy_rejected():
    with pytest.raises(ValueError, match="zero-power"):
        mix_noise(np.zeros(1000), np.ones(1000), 0)


def test_hum_seed_controls_waveform():
    first = generate_noise("hum", 16000, seed=42)
    np.testing.assert_array_equal(first, generate_noise("hum", 16000, seed=42))
    assert not np.array_equal(first, generate_noise("hum", 16000, seed=10042))


def test_filter_response_and_short(tone):
    hz, response = sosfreqz(filter_sos("bandpass"), worN=8192, fs=16000)
    assert abs(response[np.argmin(abs(hz - 20))]) < 0.01
    assert abs(response[np.argmin(abs(hz - 440))]) > 0.9
    assert len(apply_classical(tone).samples) == len(tone.samples)
    assert apply_classical(AudioRecord(np.ones(4))).metadata["causal_short_fallback"]
    with pytest.raises(ValueError):
        filter_sos("bandpass", cutoff=[100, 9000])


def test_pcm_exact():
    indices, reconstructed, clipped = quantize(np.array([-1, -0.875, 0, 0.999, 1]), 4)
    np.testing.assert_array_equal(indices, [0, 1, 8, 15, 15])
    np.testing.assert_allclose(reconstructed, [-0.9375, -0.8125, 0.0625, 0.9375, 0.9375])
    assert clipped == 1
    np.testing.assert_array_equal(deserialize(serialize(indices, 4), 4), indices)
    assert len(np.packbits(serialize(indices[:4], 4))) == 2


def test_information():
    assert entropy(np.zeros(30)) == 0
    assert entropy(np.arange(16)) == 4
    assert capacity(8000, 20) == pytest.approx(53265.69, rel=1e-5)
    assert capacity(8000, 20) > capacity(4000, 20) > capacity(4000, 0)


def test_channel_preserves_duration_and_anti_alias():
    t = np.arange(32003) / 16000
    x = AudioRecord(0.2 * np.sin(2 * np.pi * 6000 * t))
    result = simulate_channel(x, {"sampling_frequency": 4000, "bit_depth": 16})
    assert len(result.audio.samples) == len(x.samples)
    assert np.mean(result.audio.samples[1000:-1000] ** 2) < 1e-6
    assert result.metrics["pcm_bitrate_bps"] == 64000
    assert result.metrics["capacity_bps"] is None


def test_viterbi_matches_exhaustive():
    initial = np.log([0.6, 0.4])
    transition = np.log([[0.7, 0.3], [0.4, 0.6]])
    emission = np.log([[0.8, 0.2], [0.3, 0.7], [0.6, 0.4]])

    def score(p):
        return (
            initial[p[0]]
            + sum(emission[t, s] for t, s in enumerate(p))
            + sum(transition[a, b] for a, b in zip(p, p[1:]))
        )

    exhaustive = max(itertools.product(range(2), repeat=3), key=score)
    path, value = viterbi(initial, transition, emission)
    assert path == list(exhaustive)
    assert value == pytest.approx(score(exhaustive))


def test_gmm_likelihood():
    result = diagonal_gmm_loglikelihood([[0]], [1.0], [[0]], [[1]])
    assert result[0] == pytest.approx(-0.5 * np.log(2 * np.pi))
    with pytest.raises(ValueError):
        diagonal_gmm_loglikelihood([[0]], [0.9], [[0]], [[1]])
