from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    enhancement_mode: Literal["raw", "classical", "dae", "compare"] = "raw"
    language: Literal["en"] = "en"
    simulator_enabled: bool = False
    sampling_frequency: Literal[4000, 8000, 16000] = 16000
    bit_depth: Literal[4, 8, 16] = 16
    noise_type: Literal["none", "white", "pink", "hum", "environment", "babble", "impulsive"] = "none"
    snr_db: float = Field(default=5, ge=-10, le=40)
    classical_profile: Literal["none", "highpass", "bandpass", "notch", "ideal"] = "bandpass"
    speaker_hint: int | None = Field(default=None, ge=1, le=6)
    channel_bandwidth_hz: float | None = Field(default=None, gt=0, le=1000000)
    link_snr_db: float = Field(default=20, ge=-40, le=80)
    seed: int = Field(default=42, ge=0, le=2147483647)
    llm_summary: bool = False
    capture_settings: dict | None = None


class ReferenceSegment(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    speaker_id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_:-]+$")
    start_s: float = Field(ge=0)
    end_s: float = Field(gt=0)
    text: str | None = Field(default=None, max_length=20000)
    overlap: bool = False
    background_noise: bool = False

    @model_validator(mode="after")
    def bounds(self):
        if self.start_s >= self.end_s:
            raise ValueError("Reference start must precede end")
        return self


class Reference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    segments: list[ReferenceSegment] | None = Field(default=None, max_length=3000)
    transcript: str | None = Field(default=None, max_length=200000)
    provenance: Literal["human_correction", "licensed_corpus"] = "human_correction"

    @model_validator(mode="after")
    def nonempty(self):
        if self.segments is None and self.transcript is None:
            raise ValueError("Provide timed segments or a transcript")
        return self


class ContributionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    consent: Literal[True]
    consent_version: Literal["1.0"]
    reference_revision: int = Field(ge=1)
