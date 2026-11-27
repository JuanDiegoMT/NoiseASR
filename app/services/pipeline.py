import csv
import json
import time
from pathlib import Path

from app.api.schemas import Settings
from speechlab.audio.channel import simulate_channel
from speechlab.audio.filters import apply_classical
from speechlab.audio.information import signal_statistics
from speechlab.audio.information import capacity
from speechlab.audio.io import load_audio, save_audio, waveform_envelope
from speechlab.data.manifests import atomic_json
from speechlab.errors import SpeechLabError
from speechlab.evaluation.metrics import score_predictions
from speechlab.inference.postprocess import rttm, transcript_text, validate_segments
from speechlab.models.vad import detect_speech


def run_pipeline(job, registry, progress_callback=lambda stage, fraction: None, *, oracle_turns=None):
    directory, key = Path(job["artifact_dir"]), job["id"]
    settings = Settings.model_validate(job["config"])
    if (directory / "result.json").exists():
        raise FileExistsError("Raw analysis results are immutable")
    progress_callback("decode", 0.05)
    audio = load_audio(directory / "input.wav")
    source_metadata = (
        json.loads((directory / "input_metadata.json").read_text())
        if (directory / "input_metadata.json").exists()
        else audio.metadata
    )
    channel_metrics = None
    if settings.simulator_enabled:
        progress_callback("simulate", 0.1)
        if settings.noise_type in ["environment", "babble"]:
            raise SpeechLabError(
                "NOISE_NOT_CONFIGURED",
                "Select a licensed local environmental/babble source in offline experiments",
            )
        channel = simulate_channel(audio, settings)
        audio, channel_metrics = channel.audio, channel.metrics
        save_audio(directory / "simulated.wav", audio)
    elif settings.channel_bandwidth_hz is not None:
        cap = capacity(settings.channel_bandwidth_hz, settings.link_snr_db)
        channel_metrics = {
            "capacity_bps": cap,
            "pcm_bitrate_bps": 256000,
            "pcm_to_capacity_ratio": 256000 / cap,
            "feasible_in_principle": 256000 <= cap,
            "capacity_assumptions": "Ideal independent AWGN link; not acoustic SNR or recognition quality",
        }
    modes = (
        ["raw", "classical", "dae"] if settings.enhancement_mode == "compare" else [settings.enhancement_mode]
    )
    branches = {}
    warnings = [
        "Speaker labels are anonymous and local to this recording.",
        "Overlapping speech is not reliably handled.",
        "No reference: WER, DER and SNR unavailable.",
        "Progress is stage based, not a time estimate.",
    ]
    if settings.speaker_hint:
        warnings.append("Speaker count is assisted by a user hint.")
    if oracle_turns is not None:
        warnings.append("Oracle-turn ablation: reference timing/labels supplied; not automatic diarization.")
    for index, mode in enumerate(modes):
        began = time.perf_counter()
        load_before = sum(registry.load_times.values())
        try:
            progress_callback(f"{mode}:enhance", 0.15 + index * 0.25)
            if mode == "raw":
                processed = audio
            elif mode == "classical":
                processed = apply_classical(audio, settings.classical_profile)
            else:
                model = registry.get("dae")
                from speechlab.inference.enhancement import enhance_audio

                processed = enhance_audio(audio, model)
            export = save_audio(directory / f"{mode}.wav", processed)
            atomic_json(directory / f"visuals_{mode}.json", waveform_envelope(processed))
            progress_callback(f"{mode}:vad", 0.2 + index * 0.25)
            intervals = detect_speech(processed)
            segments = []
            if intervals or oracle_turns:
                progress_callback(f"{mode}:diarize", 0.25 + index * 0.25)
                speaker_config = registry.config.speaker.model_dump() | {
                    "speaker_hint": settings.speaker_hint
                }
                calibration = Path(registry.config.artifact_dir) / "speaker/calibration.json"
                if calibration.exists():
                    from speechlab.data.manifests import sha256

                    values = json.loads(calibration.read_text())
                    if values["speaker_checkpoint_sha256"] != sha256(
                        Path(registry.config.artifact_dir) / "speaker/inference.pt"
                    ):
                        raise SpeechLabError(
                            "STALE_CALIBRATION", "Retune after changing speaker weights", 503
                        )
                    speaker_config["threshold"] = values["threshold"]
                elif oracle_turns is None:
                    warnings.append(f"{mode}: clustering uses an uncalibrated starting threshold.")
                if oracle_turns is not None:
                    turns = oracle_turns
                else:
                    model = registry.get("speaker")
                    from speechlab.inference.diarization import diarize

                    turns = diarize(processed, intervals, model, speaker_config)
                progress_callback(f"{mode}:asr", 0.3 + index * 0.25)
                segments = registry.get("asr").transcribe(
                    processed, turns, registry.config.kaldi.model_dump()
                )
            validate_segments(segments, audio.duration_s)
            count = len({s["speaker_id"] for s in segments})
            if count > 6:
                warnings.append(f"{mode}: estimated count exceeds the 1–6-speaker MVP range.")
            elapsed = time.perf_counter() - began
            loading = sum(registry.load_times.values()) - load_before
            branches[mode] = {
                "status": "completed",
                "speaker_count": count,
                "segments": segments,
                "metrics": score_predictions(None, segments)
                | {
                    "processing_s": elapsed,
                    "model_loading_s": loading,
                    "processing_excluding_model_load_s": max(0, elapsed - loading),
                    "rtf": max(0, elapsed - loading) / audio.duration_s,
                },
                "signal_statistics": signal_statistics(processed.samples),
                "audio_export": export,
                "audio_url": f"/api/jobs/{key}/audio/{mode}",
            }
            (directory / f"segments_{mode}.rttm").write_text(rttm(segments, key), encoding="utf-8")
            (directory / f"transcript_{mode}.txt").write_text(transcript_text(segments), encoding="utf-8")
        except Exception as error:
            import logging

            logging.error("Branch %s failed: %s", mode, type(error).__name__)
            branches[mode] = {
                "status": "failed",
                "error": error.as_dict()
                if isinstance(error, SpeechLabError)
                else {
                    "code": "BRANCH_FAILED",
                    "message": "Branch processing failed; inspect local diagnostics",
                    "detail": None,
                },
                "speaker_count": None,
                "segments": [],
                "metrics": score_predictions(None, []),
            }
    successful = [m for m in modes if branches[m]["status"] == "completed"]
    status = "completed" if len(successful) == len(modes) else "partial" if successful else "failed"
    progress_callback("export", 0.95)
    summary = None
    if settings.llm_summary:
        warnings.append("Optional local LLM is disabled; no summary was generated.")
    result = {
        "schema_version": "1.0",
        "job_id": key,
        "status": status,
        "input": source_metadata
        | {"duration_s": audio.duration_s, "internal_sample_rate_hz": 16000, "language": "en"},
        "config": settings.model_dump(),
        "primary_branch": successful[-1] if successful else None,
        "branches": branches,
        "channel_metrics": channel_metrics,
        "warnings": warnings,
        "llm_summary": summary,
        "model_versions": registry.versions(),
    }
    with (directory / "metrics.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["branch", "status", "speaker_count", "wer", "der", "processing_s"]
        )
        writer.writeheader()
        for mode, b in branches.items():
            writer.writerow(
                {
                    "branch": mode,
                    "status": b["status"],
                    "speaker_count": b["speaker_count"],
                    **{k: b["metrics"].get(k) for k in ["wer", "der", "processing_s"]},
                }
            )
    atomic_json(directory / "result.json", result)
    return result
