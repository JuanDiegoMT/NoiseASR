import argparse
import json
import platform
import time
import uuid
from importlib.metadata import distributions
from pathlib import Path

import soundfile as sf
import yaml

from app.api.schemas import Settings
from app.services.model_registry import ModelRegistry
from app.services.pipeline import run_pipeline
from speechlab.audio.channel import simulate_channel
from speechlab.audio.information import capacity
from speechlab.audio.io import load_audio, save_audio
from speechlab.config import load_config
from speechlab.data.manifests import atomic_json, read_jsonl, sha256
from speechlab.evaluation.metrics import score_predictions, si_sdr, snr
from speechlab.evaluation.reports import make_report
from speechlab.inference.diarization import SpeakerTurn


def append_jsonl(path, records):
    """Append records and flush them, so a run stopped midway keeps every finished row.

    scripts/rebuild_report.py turns rows.jsonl and failures.jsonl back into the report files.
    """
    with Path(path).open("a", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, default=lambda v: v.item() if hasattr(v, "item") else str(v)))
            handle.write("\n")


def conditions(experiment):
    if experiment in ["E0", "E6"]:
        return [("clean", {})]
    if experiment in ["E1", "E2"]:
        return [
            (f"{noise}_{db}dB", {"noise_type": noise, "snr_db": db})
            for noise in (["environment"] if experiment == "E2" else ["white", "hum", "environment"])
            for db in [-10, -5, 0, 5, 10, 20, 30]
        ]
    if experiment == "E3":
        return [
            (
                f"{rate}Hz_{bits}bit_{db}",
                {
                    "sampling_frequency": rate,
                    "bit_depth": bits,
                    "noise_type": "white" if db == 5 else "none",
                    "snr_db": db or 0,
                },
            )
            for rate in [4000, 8000, 16000]
            for bits in [4, 8, 16]
            for db in [None, 5]
        ]
    if experiment == "E4":
        return [("echo", {"lti_taps": [1.0] + [0.0] * 159 + [0.25]})]
    if experiment == "E8":
        # Requires a separately generated annotated stress manifest, never pretends sequential audio overlaps.
        return [("stress_manifest", {})]
    raise ValueError(f"Unsupported experiment {experiment}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="configs/smoke.yaml")
    p.add_argument("--experiments", nargs="+")
    p.add_argument("--limit", type=int)
    p.add_argument("--turns", choices=["predicted", "oracle", "both"], default="both")
    a = p.parse_args()
    config = load_config(a.config)
    if config.profile == "final" and not Path("artifacts/smoke/validated.json").exists():
        raise SystemExit("Final experiments gated on actual smoke integration validation")
    output = Path("results") / (time.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6])
    output.mkdir(parents=True)
    (output / "config.yaml").write_text(yaml.safe_dump(config.model_dump()))
    registry = ModelRegistry(config)
    atomic_json(
        output / "versions.json",
        {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "packages": {d.metadata["Name"]: d.version for d in distributions()},
            "models": registry.versions(),
        },
    )
    base = Path(config.data_dir) / "manifests" / config.profile
    atomic_json(output / "dataset_hashes.json", {p.name: sha256(p) for p in base.glob("*.jsonl")})
    experiments = a.experiments or config.benchmark.experiments
    rows, failures = [], []
    saved = {"rows": 0, "failures": 0}

    def checkpoint():
        append_jsonl(output / "rows.jsonl", rows[saved["rows"] :])
        append_jsonl(output / "failures.jsonl", failures[saved["failures"] :])
        saved.update(rows=len(rows), failures=len(failures))

    # Columns stay explicit and null for unavailable measurements.
    columns = [
        "wer_S",
        "wer_D",
        "wer_I",
        "wer_N",
        "der_miss",
        "der_fa",
        "der_conf",
        "der_ref_seconds",
        "cpwer",
        "snr_input_db",
        "snr_output_db",
        "si_sdr_db",
        "wer",
        "der",
        "count_error",
        "count_exact",
        "rtf",
    ]
    try:
        for experiment in experiments:
            if experiment == "E5":
                import pandas as pd

                values = [
                    {
                        "bandwidth_hz": b,
                        "link_snr_db": s,
                        "capacity_bps": capacity(b, s),
                        "pcm_bitrate_bps": 256000,
                    }
                    for b in [2000, 4000, 8000]
                    for s in range(-10, 41, 2)
                ]
                pd.DataFrame(values).to_csv(output / "theoretical_capacity.csv", index=False)
                continue
            manifest = base / (
                "ami_test.jsonl"
                if experiment == "E6"
                else "stress_test.jsonl"
                if experiment == "E8"
                else "conversations_test.jsonl"
            )
            if not manifest.exists():
                failures.append(
                    {"experiment_id": experiment, "error": f"Required annotated manifest missing: {manifest}"}
                )
                continue
            recordings = read_jsonl(manifest)[: a.limit or config.benchmark.recordings]
            for condition, settings in conditions(experiment):
                for index, recording in enumerate(recordings):
                    rid = recording["recording_id"]
                    case = output / "audio" / experiment / condition / rid
                    case.mkdir(parents=True)
                    clean = load_audio(recording.get("clean_path", recording.get("audio_path")))
                    controlled = experiment not in ["E6", "E8"]
                    noise = None
                    if settings.get("noise_type") == "environment":
                        from speechlab.training.common import read_wave

                        noise_rows = read_jsonl(base / "noise_test.jsonl")
                        noise = read_wave(noise_rows[index % len(noise_rows)])
                    channel = (
                        simulate_channel(clean, settings | {"seed": config.seed + index}, noise)
                        if controlled
                        else None
                    )
                    signal = channel.audio if channel else clean
                    input_path = case / "condition.wav"
                    save_audio(input_path, signal)
                    save_audio(case / "clean_reference.wav", channel.clean_reference if channel else clean)
                    oracle_modes = [False, True] if a.turns == "both" else [a.turns == "oracle"]
                    for oracle in oracle_modes:
                        work = case / ("oracle" if oracle else "predicted")
                        work.mkdir()
                        decoded = load_audio(input_path)
                        save_audio(work / "input.wav", decoded)
                        atomic_json(work / "input_metadata.json", decoded.metadata)
                        job = {
                            "id": str(uuid.uuid4()),
                            "artifact_dir": str(work),
                            "config": Settings(enhancement_mode="compare").model_dump(),
                        }
                        try:
                            turns = (
                                [
                                    SpeakerTurn(s["speaker_id"], s["start_s"], s["end_s"])
                                    for s in recording["segments"]
                                ]
                                if oracle
                                else None
                            )
                            result = run_pipeline(job, registry, oracle_turns=turns)
                            for branch, b in result["branches"].items():
                                row = dict.fromkeys(columns)
                                row.update(
                                    experiment_id=experiment,
                                    condition=condition,
                                    recording_id=rid,
                                    split="test",
                                    branch=branch,
                                    noise_id=settings.get("noise_type", "none"),
                                    target_snr_db=settings.get("snr_db"),
                                    realized_snr_db=channel.metrics.get("realized_snr_db")
                                    if channel
                                    else None,
                                    fs=settings.get("sampling_frequency", 16000),
                                    bits=settings.get("bit_depth", 16),
                                    channel_B_hz=None,
                                    link_snr_db=None,
                                    oracle_turns=oracle,
                                    ref_speaker_count=len({s["speaker_id"] for s in recording["segments"]}),
                                    pred_speaker_count=b["speaker_count"],
                                    duration=decoded.duration_s,
                                    runtime=b["metrics"].get("processing_s"),
                                    model_versions=json.dumps(result["model_versions"], sort_keys=True),
                                    status=b["status"],
                                )
                                if b["status"] == "completed":
                                    row.update(
                                        score_predictions(
                                            recording,
                                            b["segments"],
                                            {
                                                "duration_s": decoded.duration_s,
                                                "collar": 0 if experiment == "E8" else 0.25,
                                                "skip_overlap": experiment != "E8",
                                            },
                                        )
                                    )
                                    row["rtf"] = b["metrics"]["rtf"]
                                    if controlled:
                                        reference = sf.read(case / "clean_reference.wav", dtype="float32")[0]
                                        enhanced = sf.read(work / f"{branch}.wav", dtype="float32")[0]
                                        row.update(
                                            snr_input_db=snr(reference, decoded.samples)["value_db"],
                                            snr_output_db=snr(reference, enhanced)["value_db"],
                                            si_sdr_db=si_sdr(reference, enhanced),
                                        )
                                else:
                                    failures.append(
                                        {
                                            "experiment_id": experiment,
                                            "recording_id": rid,
                                            "condition": condition,
                                            "branch": branch,
                                            "oracle_turns": oracle,
                                            "error": b["error"],
                                        }
                                    )
                                rows.append(row)
                        except Exception as exc:
                            failures.append(
                                {
                                    "experiment_id": experiment,
                                    "recording_id": rid,
                                    "condition": condition,
                                    "oracle_turns": oracle,
                                    "error": f"{type(exc).__name__}: {exc}",
                                }
                            )
                    checkpoint()
                    print(f"Executed {experiment}/{condition}/{rid}", flush=True)
    finally:
        checkpoint()
        make_report(output, rows, failures, config)
        print(f"Actual artifacts: {output}", flush=True)
    if failures:
        raise SystemExit(f"{len(failures)} failures; inspect failures.json. No full-success claim.")


if __name__ == "__main__":
    main()
