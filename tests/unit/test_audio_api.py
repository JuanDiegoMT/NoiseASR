import io
import json
import time
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from app.main import create_app
from speechlab.audio.io import AudioRecord, load_audio, run_command
from speechlab.config import ProjectConfig
from speechlab.errors import SpeechLabError


def wav_bytes(seconds=1.2, channels=1):
    handle = io.BytesIO()
    sf.write(handle, np.zeros((int(seconds * 16000), channels)), 16000, format="WAV", subtype="PCM_16")
    return handle.getvalue()


@pytest.fixture
def client(tmp_path):
    config = ProjectConfig(
        runtime_dir=str(tmp_path / "runtime"),
        data_dir=str(tmp_path / "data"),
        artifact_dir=str(tmp_path / "artifacts"),
    )
    with TestClient(create_app(config)) as client:
        yield client


def await_job(client, key):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        response = client.get(f"/api/jobs/{key}").json()
        if response["status"] in ["completed", "partial", "failed"]:
            return response
        time.sleep(0.05)
    raise AssertionError("Worker did not finish bounded silence test")


def test_real_wav_webm_mono_and_limits(tmp_path):
    source = tmp_path / "source.wav"
    sf.write(source, np.ones((16000, 2)) * 0.1, 16000)
    audio = load_audio(source)
    assert audio.samples.shape == (16000,)
    assert audio.metadata["source_channels"] == 2
    webm = tmp_path / "browser.webm"
    run_command(["ffmpeg", "-v", "error", "-i", str(source), "-c:a", "libopus", str(webm)])
    decoded = load_audio(webm)
    assert abs(decoded.duration_s - 1) < 0.02
    assert decoded.sample_rate == 16000 and np.isfinite(decoded.samples).all()
    fake = tmp_path / "fake.mp3"
    fake.write_bytes(source.read_bytes())
    with pytest.raises(SpeechLabError, match="disagree"):
        load_audio(fake)
    corrupt = tmp_path / "corrupt.wav"
    corrupt.write_bytes(b"not audio")
    with pytest.raises(SpeechLabError):
        load_audio(corrupt)
    short = tmp_path / "short.wav"
    short.write_bytes(wav_bytes(0.5))
    with pytest.raises(SpeechLabError, match="seconds"):
        load_audio(short)
    oversized = tmp_path / "oversized.wav"
    with oversized.open("wb") as handle:
        handle.truncate(50 * 1024 * 1024 + 1)
    with pytest.raises(SpeechLabError) as error:
        load_audio(oversized)
    assert error.value.status == 413


def test_health_input_validation_path_origin(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert not response.json()["models"]["dae"]["ready"]
    assert client.get("/").status_code == 200
    assert client.get("/api/jobs/invalid").status_code == 404
    assert client.post("/api/jobs", files={"audio": ("../escape.wav", wav_bytes())}).status_code == 422
    assert (
        client.post(
            "/api/jobs", files={"audio": ("audio.wav", wav_bytes())}, data={"settings": '{"speaker_hint":0}'}
        ).status_code
        == 422
    )
    assert client.post("/api/jobs", files={"audio": ("audio.exe", b"bad")}).status_code == 415
    assert client.post("/api/jobs", files={"audio": ("audio.wav", b"")}).status_code == 422
    assert (
        client.post(
            "/api/jobs",
            headers={"Origin": "https://attacker.invalid"},
            files={"audio": ("a.wav", wav_bytes())},
        ).status_code
        == 403
    )


def test_real_worker_silence_partial_and_reference_privacy(client):
    uploaded = client.post(
        "/api/jobs",
        files={"audio": ("silence.wav", wav_bytes())},
        data={"settings": json.dumps({"enhancement_mode": "compare"})},
    )
    assert uploaded.status_code == 202
    key = uploaded.json()["job_id"]
    state = await_job(client, key)
    assert state["status"] == "partial"
    result = client.get(f"/api/jobs/{key}/result").json()
    assert result["branches"]["dae"]["error"]["code"] == "MODEL_NOT_READY"
    assert result["branches"]["raw"]["speaker_count"] == 0
    assert result["branches"]["raw"]["segments"] == []
    assert result["branches"]["raw"]["metrics"]["wer"] is None
    assert client.get(f"/api/jobs/{key}/audio/raw").status_code == 200
    assert client.get(f"/api/jobs/{key}/export/txt").status_code == 200
    assert client.get(f"/api/jobs/{key}/visuals/raw").json()["max"] == [0.0] * 1920
    assert client.get(f"/api/jobs/{key}/audio/unknown").status_code == 404
    saved = client.post(f"/api/jobs/{key}/reference", json={"transcript": "<script>alert('xss')</script>"})
    assert saved.status_code == 200
    assert saved.json()["revision"] == 1
    assert client.get(f"/api/jobs/{key}/result").json() == result
    assert (
        client.post(
            f"/api/jobs/{key}/contribution",
            json={"consent": False, "consent_version": "1.0", "reference_revision": 1},
        ).status_code
        == 422
    )
    contribution = client.post(
        f"/api/jobs/{key}/contribution",
        json={"consent": True, "consent_version": "1.0", "reference_revision": 1},
    )
    assert contribution.status_code == 201
    cid = contribution.json()["contribution_id"]
    assert client.delete(f"/api/jobs/{key}").status_code == 200
    assert client.get(f"/api/jobs/{key}").status_code == 404
    assert client.delete(f"/api/contributions/{cid}").status_code == 200
    assert client.delete(f"/api/contributions/{cid}").status_code == 200


def test_speech_reports_missing_models_instead_of_empty_transcript(client):
    # A real generated waveform is only an ingestion fixture. No fake ASR production output.
    rng = np.random.default_rng(3)
    data = io.BytesIO()
    sf.write(data, rng.normal(0, 0.1, 32000), 16000, format="WAV")
    uploaded = client.post(
        "/api/jobs",
        files={"audio": ("noise.wav", data.getvalue())},
        data={"settings": '{"enhancement_mode":"dae"}'},
    )
    key = uploaded.json()["job_id"]
    state = await_job(client, key)
    assert state["status"] == "failed"
    assert client.get(f"/api/jobs/{key}/result").json()["branches"]["dae"]["speaker_count"] is None


def test_frontend_xss_defense():
    text = Path("app/static/app.js").read_text()
    assert "innerHTML" not in text
    assert "textContent" in text
    html = Path("app/static/index.html").read_text()
    assert 'id="consent" type="checkbox"' in html
    assert 'id="consent" type="checkbox" checked' not in html


def test_audio_record_rejects_nonfinite():
    with pytest.raises(SpeechLabError):
        AudioRecord(np.array([float("nan")]))
