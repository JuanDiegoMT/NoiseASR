"""La API que usa la página web, de punta a punta, con los modelos entrenados.

Sube una conversación de prueba con dos hablantes (hablantes no vistos al entrenar) en WAV y en
WebM/Opus, el formato que graba el micrófono del navegador. Revisa las tres ramas, las
exportaciones, la puntuación contra la referencia y el borrado. No cambia nada del sistema.
"""
import json
import shutil
import subprocess
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.model_registry import ModelRegistry
from speechlab.config import load_config
from speechlab.data.manifests import read_jsonl

pytestmark = pytest.mark.integration
RAMAS = ["raw", "classical", "dae"]


@pytest.fixture
def real(tmp_path):
    config = load_config()
    health = ModelRegistry(config).readiness()
    if not all(health[k]["ready"] for k in ["asr", "dae", "speaker"]):
        pytest.skip("Real trained Kaldi, DAE and speaker bundles are required; run make train-smoke")
    manifest = Path(config.data_dir) / "manifests/smoke/conversations_test.jsonl"
    if not manifest.exists() or shutil.which("ffmpeg") is None:
        pytest.skip("Held-out conversation manifest or ffmpeg unavailable")
    row = next(r for r in read_jsonl(manifest) if len({s["speaker_id"] for s in r["segments"]}) == 2)
    config = config.model_copy(update={"runtime_dir": str(tmp_path / "runtime")})
    with TestClient(create_app(config)) as client:
        yield client, row, tmp_path


def wait(client, key, limit_s=900):
    deadline = time.monotonic() + limit_s
    while time.monotonic() < deadline:
        state = client.get(f"/api/jobs/{key}").json()
        if state["status"] in ["completed", "partial", "failed"]:
            return state
        time.sleep(2)
    raise AssertionError(f"Job {key} did not finish in {limit_s} s")


def test_web_api_wav_and_browser_webm_all_branches(real):
    client, row, tmp_path = real
    wav = Path(row["clean_path"])
    webm = tmp_path / "microphone.webm"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(wav), "-ac", "1", "-ar", "48000",
                    "-c:a", "libopus", "-b:a", "48k", str(webm)], check=True)
    reference = [{"speaker_id": s["speaker_id"].replace("librispeech:", "spk"), "start_s": round(s["start_s"], 3),
                  "end_s": round(s["end_s"], 3), "text": s["text"]} for s in row["segments"]]
    keys = {}
    for name, path in {"wav": wav, "webm": webm}.items():
        with path.open("rb") as handle:
            answer = client.post("/api/jobs", files={"audio": (path.name, handle)},
                                 data={"settings": json.dumps({"enhancement_mode": "compare"})})
        assert answer.status_code == 202, answer.text
        keys[name] = answer.json()["job_id"]
    wer = {}
    for name, key in keys.items():
        assert wait(client, key)["status"] == "completed"
        result = client.get(f"/api/jobs/{key}/result").json()
        assert abs(result["input"]["duration_s"] - row["duration_s"]) < 0.1
        for branch in RAMAS:
            b = result["branches"][branch]
            assert b["status"] == "completed"
            assert b["segments"] and any(s["text"] for s in b["segments"])
            assert b["speaker_count"] == len({s["speaker_id"] for s in b["segments"]})
            starts = [s["start_s"] for s in b["segments"]]
            assert starts == sorted(starts)
            for fmt in ["txt", "rttm"]:
                assert client.get(f"/api/jobs/{key}/export/{fmt}", params={"branch": branch}).status_code == 200
            assert client.get(f"/api/jobs/{key}/audio/{branch}").status_code == 200
        for fmt in ["json", "csv"]:
            assert client.get(f"/api/jobs/{key}/export/{fmt}").status_code == 200
        scored = client.post(f"/api/jobs/{key}/reference", json={"segments": reference})
        assert scored.status_code == 200, scored.text
        metrics = scored.json()["metrics"]
        assert client.get(f"/api/jobs/{key}/result").json() == result  # the correction does not touch the output
        wer[name] = {branch: metrics[branch]["wer"] for branch in RAMAS}
        # E0 gave 20.6 % (raw) over 10 clean test conversations; above 50 % something is broken.
        assert wer[name]["raw"] < 0.5, wer
    # The browser format must not change the result much (5 December run: 14.6 % WAV, 16.7 % WebM).
    assert abs(wer["webm"]["raw"] - wer["wav"]["raw"]) <= 0.15, wer
    for key in keys.values():
        assert client.delete(f"/api/jobs/{key}").status_code == 200
        assert client.get(f"/api/jobs/{key}").status_code == 404
    jobs = tmp_path / "runtime" / "jobs"
    assert not jobs.exists() or not any(jobs.iterdir())
