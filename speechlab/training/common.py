import argparse
import csv
import hashlib
import json
import random
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from scipy.signal import resample_poly
from torch.utils.data import Dataset

from speechlab.audio.noise import mix_noise
from speechlab.audio.paths import local_audio_path
from speechlab.audio.stft import padded_magnitude
from speechlab.config import load_config
from speechlab.data.manifests import atomic_json, audit_splits, read_jsonl, sha256
from speechlab.models.dae import adam_for
from speechlab.models.speaker import log_mel


def seed_all(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def choose_device(name):
    return torch.device(
        "cuda" if name == "auto" and torch.cuda.is_available() else "cpu" if name == "auto" else name
    )


def read_wave(row):
    x, sr = sf.read(local_audio_path(row["audio_path"]), dtype="float32", always_2d=True)
    x = x.mean(1)
    if sr != 16000:
        x = resample_poly(x, 16000, sr).astype(np.float32)
    return x


def crop_wave(row, length, rng):
    x = read_wave(row)
    start = int(rng.integers(0, max(1, len(x) - length + 1)))
    x = x[start : start + length]
    valid = len(x)
    x = np.pad(x, (0, length - valid))
    if np.mean(x * x) < 1e-10:
        raise ValueError(f"Silence-only training crop: {row['audio_path']}")
    return x, valid


class Crops(Dataset):
    def __init__(self, rows, noise, config, seed, kind="dae", fixed=False):
        self.rows, self.noise, self.config, self.seed, self.kind, self.fixed = (
            rows,
            noise,
            config,
            seed,
            kind,
            fixed,
        )
        self.epoch = 0
        self.speakers = sorted({r["speaker_id"] for r in rows})
        self.groups = {speaker: [r for r in rows if r["speaker_id"] == speaker] for speaker in self.speakers}
        self.count = max(
            2,
            int(
                min(sum(r["duration_s"] for r in rows), config.max_hours * 3600) * 16000 / config.crop_samples
            ),
        )
        if fixed:
            self.count = min(64, self.count)

    def __len__(self):
        return self.count

    def __getitem__(self, index):
        rng = np.random.default_rng(self.seed + (0 if self.fixed else self.epoch * 1_000_003) + index)
        if self.kind == "speaker":
            # Two independent crops per speaker; speaker order shuffled once each epoch.
            order = np.random.default_rng(self.seed + self.epoch).permutation(len(self.speakers))
            label = int(order[(index // 2) % len(order)])
            candidates = self.groups[self.speakers[label]]
            row = candidates[int(rng.integers(len(candidates)))]
        else:
            label, row = 0, self.rows[int(rng.integers(len(self.rows)))]
        clean, valid = crop_wave(row, self.config.crop_samples, rng)
        noisy = clean.copy()
        fraction = self.config.clean_fraction if self.kind == "dae" else 0.1
        if rng.random() >= fraction:
            noise = read_wave(self.noise[int(rng.integers(len(self.noise)))])
            mixture = mix_noise(
                clean,
                noise,
                rng.uniform(*self.config.snr_range),
                int(rng.integers(2**31)),
                active_mask=np.arange(len(clean)) < valid,
            )
            clean, noisy = mixture.clean.samples, mixture.mixture.samples
        if self.kind == "dae":
            features, mask = padded_magnitude(noisy, valid)
            target, _ = padded_magnitude(clean, valid)
            return features, target, mask
        features, mask = log_mel(noisy, [valid])
        return features[0], mask[0], torch.tensor(label)


def checkpoint(path, model, optimizer, scheduler, epoch, best, config, dataset_hash, stale):
    value = {
        "model": model.state_dict(),
        "optimizer": optimizer.state_dict(),
        "scheduler": scheduler.state_dict(),
        "epoch": epoch,
        "best": best,
        "stale": stale,
        "config": config.model_dump(),
        "dataset_hash": dataset_hash,
        "torch_rng": torch.get_rng_state(),
        "numpy_rng": np.random.get_state(),
        "python_rng": random.getstate(),
        "cuda_rng": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None,
    }
    path = Path(path)
    temp = path.with_suffix(".tmp")
    torch.save(value, temp)
    temp.replace(path)


def train(kind, make_model, loss_function, validation=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/smoke.yaml")
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    parser.add_argument("--seed", type=int)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--max-steps", type=int, help="Explicit sanity-run step cap; recorded in metadata")
    args = parser.parse_args()
    config = load_config(args.config)
    hp = getattr(config, kind)
    seed = args.seed if args.seed is not None else hp.seed if hp.seed is not None else config.seed
    seed_all(seed)
    torch.set_num_threads(min(4, torch.get_num_threads()))
    device = choose_device(args.device)
    base = Path(config.data_dir) / "manifests" / config.profile
    rows = {split: read_jsonl(base / f"{split}.jsonl") for split in ["train", "dev", "test"]}
    audit_splits(rows)
    noise = {split: read_jsonl(base / f"noise_{split}.jsonl") for split in rows}
    audit_splits(noise)
    data_hash = hashlib.sha256(
        json.dumps({p.name: sha256(p) for p in sorted(base.glob("*.jsonl"))}, sort_keys=True).encode()
    ).hexdigest()
    train_data = Crops(rows["train"], noise["train"], hp, seed, kind)
    if kind == "dae":
        # A fixed, seeded source subset, rather than a new one-hour sample of the full corpus each epoch.
        selected, duration = [], 0.0
        for index in np.random.default_rng(seed).permutation(len(rows["train"])):
            row = rows["train"][index]
            if duration + row["duration_s"] <= hp.max_hours * 3600 or not selected:
                selected.append(row)
                duration += row["duration_s"]
        train_data = Crops(selected, noise["train"], hp, seed, kind)
    dev_data = Crops(rows["dev"], noise["dev"], hp, seed + 9999, kind, fixed=True)
    model = make_model(len(train_data.speakers)).to(device)
    optimizer = adam_for(model, hp)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, factor=0.5, patience=3)
    output = args.output or Path(config.artifact_dir) / kind
    output.mkdir(parents=True, exist_ok=True)
    if (output / "inference.pt").exists() and not args.resume:
        raise FileExistsError(
            "Model already exists. Choose a new --output or --resume the trusted local last.pt"
        )
    start, best, stale = 0, float("inf"), 0
    if args.resume:
        # Trusted LOCAL training checkpoint only, never anything supplied through HTTP.
        state = torch.load(args.resume, map_location=device, weights_only=False)
        if state["dataset_hash"] != data_hash or state["config"] != config.model_dump():
            raise ValueError("Resume dataset/config differs")
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        torch.set_rng_state(state["torch_rng"].cpu())
        np.random.set_state(state["numpy_rng"])
        random.setstate(state["python_rng"])
        if state["cuda_rng"] is not None and device.type == "cuda":
            torch.cuda.set_rng_state_all(state["cuda_rng"])
        start, best, stale = state["epoch"] + 1, state["best"], state["stale"]
    atomic_json(
        output / "training_manifest.json",
        {
            "kind": kind,
            "seed": seed,
            "device": str(device),
            "dataset_hash": data_hash,
            "classes": train_data.speakers if kind == "speaker" else None,
            "max_steps": args.max_steps,
            "training_source_ids": [r["utt_id"] for r in train_data.rows],
            "config": config.model_dump(),
            "started_at_unix": time.time(),
        },
    )
    loader = torch.utils.data.DataLoader(train_data, batch_size=hp.batch_size, shuffle=False, num_workers=0)
    dev_loader = torch.utils.data.DataLoader(dev_data, batch_size=hp.batch_size, shuffle=False, num_workers=0)
    log_path = output / "history.csv"
    with log_path.open("a" if args.resume else "w", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "epoch",
                "train_loss",
                "val_loss",
                "selection_score",
                "lr",
                "wall_s",
                "validation_snr_input_db",
                "validation_snr_output_db",
                "peak_rss_bytes",
            ],
        )
        if not args.resume:
            writer.writeheader()
        for epoch in range(start, hp.epochs):
            began = time.perf_counter()
            train_data.epoch = epoch
            model.train()
            losses = []
            for step, batch in enumerate(loader):
                if args.max_steps and step >= args.max_steps:
                    break
                batch = [x.to(device) for x in batch]
                optimizer.zero_grad(set_to_none=True)
                loss = loss_function(model, batch)
                if not torch.isfinite(loss):
                    raise FloatingPointError("Nonfinite training loss")
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
                optimizer.step()
                losses.append(loss.item())
            model.eval()
            with torch.inference_mode():
                if validation:
                    # Unseen dev speaker IDs are never training-class targets.
                    selection = validation(model, rows["dev"], device, seed)
                    val_loss = selection
                else:
                    dev_losses = [
                        loss_function(model, [x.to(device) for x in batch]).item() for batch in dev_loader
                    ]
                    val_loss = float(np.mean(dev_losses))
                    selection = val_loss
            scheduler.step(selection)
            diagnostics = {"validation_snr_input_db": None, "validation_snr_output_db": None}
            if kind == "dae":
                diagnostics = dae_diagnostics(
                    model, rows["dev"], noise["dev"], seed, output if selection < best else None
                )
            if selection < best:
                best, stale = selection, 0
                weights = {
                    k: v.cpu() for k, v in model.state_dict().items() if not k.startswith("classifier.")
                }
                torch.save(
                    {
                        "model": weights,
                        "kind": kind,
                        "epoch": epoch,
                        "dataset_hash": data_hash,
                        "config": config.model_dump(),
                        "selection_score": best,
                    },
                    output / "inference.pt",
                )
            else:
                stale += 1
            checkpoint(output / "last.pt", model, optimizer, scheduler, epoch, best, config, data_hash, stale)
            record = dict(
                epoch=epoch,
                train_loss=float(np.mean(losses)),
                val_loss=val_loss,
                selection_score=float(selection),
                lr=optimizer.param_groups[0]["lr"],
                wall_s=time.perf_counter() - began,
                **diagnostics,
            )
            try:
                import resource

                record["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
            except ImportError:
                record["peak_rss_bytes"] = None
            writer.writerow(record)
            handle.flush()
            print(json.dumps(record), flush=True)
            if stale >= hp.patience:
                break
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    history = pd.read_csv(log_path)
    history.plot(x="epoch", y=["train_loss", "val_loss"])
    plt.ylabel("L1 log-magnitude" if kind == "dae" else "Train cross entropy / dev EER (different units)")
    plt.savefig(output / "learning_curve.png")
    plt.close()


def dae_diagnostics(model, rows, noise_rows, seed, output=None):
    """Fixed real dev mixtures, full inference path, references used only for scoring."""
    from speechlab.audio.io import AudioRecord, save_audio
    from speechlab.evaluation.metrics import snr
    from speechlab.inference.enhancement import enhance_audio

    values_in, values_out = [], []
    for index, row in enumerate(rows[:3]):
        rng = np.random.default_rng(seed + 30000 + index)
        clean, valid = crop_wave(row, 32768, rng)
        paired = mix_noise(clean[:valid], read_wave(noise_rows[index % len(noise_rows)]), 5.0, seed + index)
        enhanced = enhance_audio(paired.mixture, model)
        input_score = snr(paired.clean.samples, paired.mixture.samples)["value_db"]
        output_score = snr(paired.clean.samples, enhanced.samples)["value_db"]
        if input_score is not None:
            values_in.append(input_score)
        if output_score is not None:
            values_out.append(output_score)
        if output is not None and index == 0:
            save_audio(output / "validation_clean.wav", paired.clean)
            save_audio(output / "validation_noisy.wav", paired.mixture)
            save_audio(output / "validation_enhanced.wav", AudioRecord(enhanced.samples))
            atomic_json(
                output / "validation_example.json",
                {
                    "source_utt_id": row["utt_id"],
                    "seed": seed,
                    "target_snr_db": 5.0,
                    "common_gain": paired.gain,
                    "valid_samples": valid,
                    "snr_input_db": input_score,
                    "snr_output_db": output_score,
                },
            )
    return {
        "validation_snr_input_db": float(np.mean(values_in)) if values_in else None,
        "validation_snr_output_db": float(np.mean(values_out)) if values_out else None,
    }
