import argparse
import json
from pathlib import Path

from app.services.model_registry import ModelRegistry
from scripts.run_demo import analyze_file
from speechlab.config import load_config
from speechlab.data.manifests import atomic_json, read_jsonl, sha256
from speechlab.evaluation.metrics import score_predictions
from speechlab.audio.paths import local_audio_path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--profile", choices=["smoke", "final"], default="smoke")
    p.add_argument("--audio", type=Path)
    a = p.parse_args()
    config = load_config(f"configs/{a.profile}.yaml")
    registry = ModelRegistry(config)
    health = registry.readiness()
    print(json.dumps(health, indent=2))
    if not all(health[k]["ready"] for k in ["dae", "speaker", "asr"]):
        raise SystemExit("MODEL_NOT_READY: train all required models before integration validation")
    reference = None
    audio = a.audio
    if audio is None:
        rows = read_jsonl(Path(config.data_dir) / "manifests" / a.profile / "conversations_test.jsonl")
        reference = rows[0]
        audio = Path(reference["clean_path"])
    audio = local_audio_path(audio)
    result, directory = analyze_file(audio, config)
    if result["status"] != "completed":
        raise SystemExit("Integration failed; no validation marker written")
    if not all(any(s["text"].strip() for s in b["segments"]) for b in result["branches"].values()):
        raise SystemExit("Validation requires real speech and a nonempty decoded transcript in every branch")
    scores = {
        k: score_predictions(reference, b["segments"], {"duration_s": result["input"]["duration_s"]})
        for k, b in result["branches"].items()
    }
    atomic_json(
        Path(config.artifact_dir) / "validated.json",
        {
            "audio_sha256": sha256(audio),
            "model_versions": registry.versions(),
            "reference_provenance": reference.get("recording_id")
            if reference
            else "user-supplied; no quality reference",
            "result_path": str(directory / "result.json"),
            "scores": scores,
        },
    )
    print(json.dumps(scores, indent=2))


if __name__ == "__main__":
    main()
