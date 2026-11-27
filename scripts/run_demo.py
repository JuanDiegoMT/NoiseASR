import argparse
import shutil
import uuid
from pathlib import Path

from app.api.schemas import Settings
from app.services.model_registry import ModelRegistry
from app.services.pipeline import run_pipeline
from speechlab.audio.io import load_audio, save_audio
from speechlab.audio.paths import local_audio_path
from speechlab.config import load_config
from speechlab.data.manifests import atomic_json


def analyze_file(audio_path, config, output=None, settings=None):
    audio_path = local_audio_path(audio_path)
    audio = load_audio(audio_path)
    key = str(uuid.uuid4())
    directory = Path(output or Path(config.runtime_dir) / "cli" / key)
    directory.mkdir(parents=True, exist_ok=False)
    shutil.copy2(audio_path, directory / f"original{Path(audio_path).suffix.lower()}")
    save_audio(directory / "input.wav", audio)
    atomic_json(directory / "input_metadata.json", audio.metadata)
    options = settings or Settings(enhancement_mode="compare")
    job = {"id": key, "artifact_dir": str(directory), "config": options.model_dump()}
    result = run_pipeline(job, ModelRegistry(config), lambda stage, progress: print(stage, flush=True))
    print(f"Actual result: {directory / 'result.json'} ({result['status']})")
    return result, directory


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--profile", choices=["smoke", "final"], default="smoke")
    p.add_argument("--audio", type=Path, required=True)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    result, _ = analyze_file(a.audio, load_config(f"configs/{a.profile}.yaml"), a.output)
    if result["status"] != "completed":
        raise SystemExit(
            "Model pipeline incomplete; inspect result errors. No successful full demo is claimed."
        )


if __name__ == "__main__":
    main()
