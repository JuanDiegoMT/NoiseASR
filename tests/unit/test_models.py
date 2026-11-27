import numpy as np
import pytest
import torch

from speechlab.audio.io import AudioRecord
from speechlab.config import NeuralConfig
from speechlab.inference.diarization import cluster_embeddings, diarize
from speechlab.inference.enhancement import enhance_audio
from speechlab.models.dae import DenoisingAutoencoder, adam_for, masked_magnitude_loss
from speechlab.models.speaker import SpeakerEncoder, log_mel
from speechlab.models.vad import Interval, detect_speech


def test_dae_shape_gradients_adam_checkpoint(tmp_path):
    torch.manual_seed(1)
    model = DenoisingAutoencoder()
    optimizer = adam_for(model, NeuralConfig())
    assert type(optimizer) is torch.optim.Adam
    x = torch.rand(1, 1, 264, 264)
    target = torch.ones_like(x) * 0.1
    mask = torch.ones(1, 1, 257, 257)
    values = []
    for _ in range(8):
        optimizer.zero_grad()
        pred = model(x)
        assert pred.shape == (1, 1, 257, 257)
        loss = masked_magnitude_loss(pred, target, mask)
        values.append(loss.item())
        loss.backward()
        assert all(torch.isfinite(p.grad).all() for p in model.parameters() if p.grad is not None)
        optimizer.step()
    assert values[-1] < values[0]
    torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict()}, tmp_path / "checkpoint.pt")
    state = torch.load(tmp_path / "checkpoint.pt", weights_only=True)
    restored = DenoisingAutoencoder()
    restored.load_state_dict(state["model"])
    optimizer.load_state_dict(state["optimizer"])
    torch.testing.assert_close(restored(x), model(x))


@pytest.mark.parametrize("n", [1700, 32768, 65539])
def test_dae_exact_length_finite_no_grad(n):
    model = DenoisingAutoencoder()
    x = AudioRecord(np.random.default_rng(3).normal(0, 0.05, n))
    y = enhance_audio(x, model)
    assert len(y.samples) == n
    assert np.isfinite(y.samples).all()
    assert all(p.grad is None for p in model.parameters())


def test_speaker_features_norm_mask_and_overfit():
    torch.manual_seed(2)
    model = SpeakerEncoder(2)
    optimizer = adam_for(model, NeuralConfig(weight_decay=0.0001))
    assert type(optimizer) is torch.optim.Adam
    wave = torch.randn(4, 24000)
    features, mask = log_mel(wave, [24000, 12000, 24000, 12000])
    assert features.shape[1] == 40
    assert torch.all(features[1, :, ~mask[1]] == 0)
    targets = torch.tensor([0, 0, 1, 1])
    values = []
    for _ in range(8):
        optimizer.zero_grad()
        embedding = model(features, mask)
        torch.testing.assert_close(embedding.norm(dim=1), torch.ones(4))
        loss = torch.nn.functional.cross_entropy(model.classifier(embedding), targets)
        values.append(loss.item())
        loss.backward()
        optimizer.step()
    assert values[-1] < values[0]
    with pytest.raises(ValueError):
        model(features, torch.zeros_like(mask))


def test_clustering():
    assert cluster_embeddings([[1, 0]]).tolist() == [0]
    labels = cluster_embeddings([[1, 0], [0.99, 0.01], [0, 1], [0.01, 0.99]])
    assert labels[0] == labels[1] and labels[2] == labels[3] and labels[0] != labels[2]
    assert len(set(cluster_embeddings(np.eye(8), 0.35))) == 8


def test_silence_and_one_window():
    silent = AudioRecord(np.zeros(16000))
    assert detect_speech(silent) == []
    assert diarize(silent, [], None) == []
    model = SpeakerEncoder()
    wave = AudioRecord(np.random.default_rng(0).normal(0, 0.1, 16000))
    turns = diarize(wave, [Interval(0.1, 0.9)], model)
    assert len(turns) == 1
    assert turns[0].speaker_id == "SPEAKER_01"
    assert turns[0].start_s == 0.1 and turns[0].end_s == 0.9
