from dataclasses import dataclass

import numpy as np
import torch
from sklearn.cluster import AgglomerativeClustering

from speechlab.models.speaker import log_mel


@dataclass
class SpeakerTurn:
    speaker_id: str
    start_s: float
    end_s: float


def cluster_embeddings(embeddings, threshold=0.35, speaker_hint=None):
    if not len(embeddings):
        return np.array([], dtype=int)
    if len(embeddings) == 1:
        return np.zeros(1, dtype=int)
    e = np.asarray(embeddings, np.float64)
    e /= np.linalg.norm(e, axis=1, keepdims=True).clip(1e-8)
    distances = np.clip(1 - e @ e.T, 0, 2)
    np.fill_diagonal(distances, 0)
    model = AgglomerativeClustering(
        metric="precomputed",
        linkage="average",
        n_clusters=min(speaker_hint, len(e)) if speaker_hint else None,
        distance_threshold=None if speaker_hint else threshold,
    )
    return model.fit_predict(distances)


def diarize(audio, vad_intervals, speaker_model, config=None):
    if not vad_intervals:
        return []
    config = config or {}
    sr = audio.sample_rate
    width, hop = int(config.get("window_s", 1.5) * sr), int(config.get("hop_s", 0.5) * sr)
    windows, features, masks = [], [], []
    for interval_id, interval in enumerate(vad_intervals):
        a, b = round(interval.start_s * sr), min(len(audio.samples), round(interval.end_s * sr))
        starts = list(range(a, max(a + 1, b - width + 1), hop))
        if b - a > width and starts[-1] != b - width:
            starts.append(b - width)
        for start in starts:
            end = min(b, start + width)
            wave = np.pad(audio.samples[start:end], (0, max(0, width - (end - start))))
            f, mask = log_mel(wave, [end - start])
            windows.append((interval_id, start, end))
            features.append(f[0])
            masks.append(mask[0])
    device = next(speaker_model.parameters()).device
    speaker_model.eval()
    embeddings = []
    with torch.inference_mode():
        for i in range(0, len(features), 32):
            e = speaker_model(
                torch.stack(features[i : i + 32]).to(device), torch.stack(masks[i : i + 32]).to(device)
            )
            embeddings.extend(e.cpu().numpy())
    labels = cluster_embeddings(embeddings, config.get("threshold", 0.35), config.get("speaker_hint"))
    turns, local_ids = [], {}
    for interval_id, interval in enumerate(vad_intervals):
        a, b = round(interval.start_s * sr), min(len(audio.samples), round(interval.end_s * sr))
        relevant = [
            (window, int(label)) for window, label in zip(windows, labels) if window[0] == interval_id
        ]
        bins = []
        for start in range(a, b, 1600):
            end, votes = min(start + 1600, b), {}
            center = (start + end) / 2
            for (_, wa, wb), label in relevant:
                overlap = max(0, min(wb, end) - max(wa, start))
                centrality = max(0.01, 1 - abs(center - (wa + wb) / 2) / max(1, (wb - wa) / 2))
                votes[label] = votes.get(label, 0) + overlap * centrality
            winner = min(votes, key=lambda label: (-votes[label], label))
            bins.append([start, end, winner])
        original = [r[2] for r in bins]
        for i, row in enumerate(bins):
            neighbors = original[max(0, i - 1) : i + 2]
            row[2] = min(set(neighbors), key=lambda label: (-neighbors.count(label), label))
        for start, end, label in bins:
            if label not in local_ids:
                local_ids[label] = f"SPEAKER_{len(local_ids) + 1:02d}"
            speaker = local_ids[label]
            if turns and turns[-1].speaker_id == speaker and abs(turns[-1].end_s - start / sr) < 1 / sr:
                turns[-1].end_s = end / sr
            else:
                turns.append(SpeakerTurn(speaker, start / sr, end / sr))
    return turns
