from collections import defaultdict

import numpy as np
import torch
from sklearn.metrics import roc_curve

from speechlab.models.speaker import SpeakerEncoder, log_mel
from speechlab.training.common import crop_wave, train


def loss(model, batch):
    features, mask, labels = batch
    return torch.nn.functional.cross_entropy(model.logits(features, mask), labels)


def validation_eer(model, rows, device, seed):
    groups = defaultdict(list)
    for row in rows:
        groups[row["speaker_id"]].append(row)
    groups = {key: value for key, value in groups.items() if len(value) >= 2}
    if len(groups) < 2:
        raise ValueError("Need two unseen dev speakers with distinct utterances for trials")
    rng = np.random.default_rng(seed + 20000)
    speakers = sorted(groups)
    scores, labels = [], []
    for _ in range(64):
        a, b = rng.choice(speakers, 2, replace=False)
        first, second = rng.choice(len(groups[a]), 2, replace=False)
        trial = [groups[a][first], groups[a][second], groups[b][int(rng.integers(len(groups[b])))]]
        embeddings = []
        for row in trial:
            wave, valid = crop_wave(row, 24000, rng)
            features, mask = log_mel(torch.as_tensor(wave, device=device), [valid])
            embeddings.append(model(features, mask)[0])
        scores += [float(embeddings[0] @ embeddings[1]), float(embeddings[0] @ embeddings[2])]
        labels += [1, 0]
    fpr, tpr, _ = roc_curve(labels, scores)
    index = np.argmin(np.abs(fpr - (1 - tpr)))
    return float((fpr[index] + 1 - tpr[index]) / 2)


if __name__ == "__main__":
    train("speaker", lambda k: SpeakerEncoder(k), loss, validation_eer)
