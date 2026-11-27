from pathlib import Path
import os
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field


class NeuralConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    optimizer: Literal["Adam"] = "Adam"
    seed: int | None = None
    learning_rate: float = Field(default=0.001, gt=0)
    weight_decay: float = Field(default=0, ge=0)
    epochs: int = Field(default=40, ge=1)
    patience: int = Field(default=7, ge=1)
    batch_size: int = Field(default=16, ge=1)
    max_hours: float = Field(default=1, gt=0)
    crop_samples: int = Field(default=32768, gt=0)
    clean_fraction: float = Field(default=0.1, ge=0, le=1)
    snr_range: tuple[float, float] = (-5, 25)
    window_s: float = Field(default=1.5, gt=0)
    hop_s: float = Field(default=0.5, gt=0)
    threshold: float = Field(default=0.35, gt=0, le=2)


class BenchmarkConfig(BaseModel):
    recordings: int = Field(default=10, ge=1)
    experiments: list[str] = ["E0", "E1", "E3", "E5"]
    bootstrap_replicates: int = Field(default=1000, ge=1)


class KaldiConfig(BaseModel):
    root: str = "kaldi"
    jobs: int = Field(default=2, ge=1)
    acoustic_scale: float = Field(default=0.1, gt=0)
    lm_weight: float = Field(default=10, gt=0)
    word_insertion_penalty: float = 0


class ProjectConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    profile: Literal["smoke", "final"] = "smoke"
    seed: int = 42
    data_dir: str = "data"
    artifact_dir: str = "artifacts/smoke"
    runtime_dir: str = "runtime"
    sample_rate: Literal[16000] = 16000
    retention_hours: float = Field(default=24, gt=0)
    max_pending_jobs: int = Field(default=5, ge=1)
    dae: NeuralConfig = NeuralConfig()
    speaker: NeuralConfig = NeuralConfig(crop_samples=24000, epochs=30, patience=5, batch_size=32)
    benchmark: BenchmarkConfig = BenchmarkConfig()
    kaldi: KaldiConfig = KaldiConfig()


def merge(base, override):
    result = dict(base)
    for key, value in override.items():
        result[key] = (
            merge(result[key], value)
            if isinstance(value, dict) and isinstance(result.get(key), dict)
            else value
        )
    return result


def load_config(path="configs/smoke.yaml") -> ProjectConfig:
    def read(p, seen):
        p = Path(p).resolve()
        if p in seen:
            raise ValueError("Cyclic config inheritance")
        raw = yaml.safe_load(p.read_text()) or {}
        parent = raw.pop("extends", None)
        return merge(read(p.parent / parent, seen | {p}), raw) if parent else raw

    config = ProjectConfig.model_validate(read(path, set()))
    if os.environ.get("SPEECHLAB_KALDI_ROOT"):
        config.kaldi.root = os.environ["SPEECHLAB_KALDI_ROOT"]
    return config
