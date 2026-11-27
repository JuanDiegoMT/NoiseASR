import asyncio
import json
import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import ValidationError

from app.api.schemas import Settings
from speechlab.audio.io import FORMATS, MAX_BYTES, load_audio, save_audio, waveform_envelope
from speechlab.data.manifests import atomic_json
from speechlab.errors import SpeechLabError

router = APIRouter()


@router.post("/api/jobs", status_code=202)
async def submit(request: Request, audio: UploadFile = File(...), settings: str = Form("{}")):
    if len(settings) > 65536:
        raise SpeechLabError("INVALID_SETTINGS", "Settings exceed size limit")
    try:
        options = Settings.model_validate_json(settings)
    except (ValueError, ValidationError) as exc:
        raise SpeechLabError("INVALID_SETTINGS", "Invalid analysis settings") from exc
    filename = audio.filename or ""
    if "/" in filename or "\\" in filename or ".." in filename:
        raise SpeechLabError("INVALID_FILENAME", "Use a simple audio filename")
    extension = Path(filename).suffix.lower()
    if extension not in FORMATS:
        raise SpeechLabError("UNSUPPORTED_FORMAT", "Use WAV, FLAC, MP3, M4A, OGG or WebM", 415)
    storage = request.app.state.storage
    staging = Path(tempfile.mkdtemp(prefix="upload_", dir=storage.root))
    try:
        original = staging / f"original{extension}"
        total = 0
        with original.open("xb") as handle:
            while block := await audio.read(1024 * 1024):
                total += len(block)
                if total > MAX_BYTES:
                    raise SpeechLabError("UPLOAD_TOO_LARGE", "Audio exceeds 50 MiB", 413)
                handle.write(block)
        decoded = await asyncio.to_thread(load_audio, original)
        export = save_audio(staging / "input.wav", decoded)
        atomic_json(staging / "input_metadata.json", decoded.metadata | {"input_export": export})
        atomic_json(staging / "visuals_input.json", waveform_envelope(decoded))
        key = storage.enqueue(options.model_dump(), staging)
        return {"job_id": key, "status": "queued"}
    finally:
        await audio.close()
        if staging.exists():
            shutil.rmtree(staging)


@router.get("/api/jobs/{key}")
def poll(request: Request, key: str):
    job = request.app.state.storage.get(key)
    return {k: job[k] for k in ["id", "status", "stage", "progress", "created_at", "updated_at", "error"]} | {
        "progress_kind": "stage_based"
    }


def ready_result(request, key):
    job = request.app.state.storage.get(key)
    if (
        job["status"] not in ["completed", "partial", "failed"]
        or not (Path(job["artifact_dir"]) / "result.json").exists()
    ):
        raise SpeechLabError("RESULT_NOT_READY", "Result is unavailable; inspect job state", 409)
    return job, json.loads((Path(job["artifact_dir"]) / "result.json").read_text())


@router.get("/api/jobs/{key}/result")
def result(request: Request, key: str):
    return ready_result(request, key)[1]


@router.get("/api/jobs/{key}/audio/{variant}")
def audio_file(request: Request, key: str, variant: str):
    job = request.app.state.storage.get(key)
    if variant not in ["original", "input", "raw", "classical", "dae", "simulated"]:
        raise SpeechLabError("INVALID_VARIANT", "Unknown audio variant", 404)
    root = Path(job["artifact_dir"])
    path = next(root.glob("original.*"), None) if variant == "original" else root / f"{variant}.wav"
    if path is None or not path.is_file():
        raise SpeechLabError("ARTIFACT_NOT_FOUND", "Audio artifact unavailable", 404)
    return FileResponse(path)


@router.get("/api/jobs/{key}/visuals/{variant}")
def visuals(request: Request, key: str, variant: str):
    job = request.app.state.storage.get(key)
    if variant not in ["input", "raw", "classical", "dae", "simulated"]:
        raise SpeechLabError("INVALID_VARIANT", "Unknown visualization variant", 404)
    path = Path(job["artifact_dir"]) / f"visuals_{variant}.json"
    if not path.exists():
        raise SpeechLabError("ARTIFACT_NOT_FOUND", "Visualization unavailable", 404)
    value = json.loads(path.read_text())
    if variant in ["raw", "classical", "dae"] and (Path(job["artifact_dir"])/f"{variant}.wav").is_file():
        value["spectrogram_url"] = f"/api/jobs/{key}/spectrogram/{variant}"
    return value


@router.get("/api/jobs/{key}/spectrogram/{variant}")
def spectrogram(request: Request, key: str, variant: str):
    job = request.app.state.storage.get(key)
    if variant not in ["raw", "classical", "dae"]:
        raise SpeechLabError("INVALID_VARIANT", "Unknown spectrogram variant", 404)
    path = Path(job["artifact_dir"]) / f"spectrogram_{variant}.png"
    if not path.is_file():
        source = Path(job["artifact_dir"])/f"{variant}.wav"
        if not source.is_file():
            raise SpeechLabError("ARTIFACT_NOT_FOUND", "Branch audio unavailable", 404)
        from speechlab.evaluation.reports import save_spectrogram
        save_spectrogram(load_audio(source), path)
    return FileResponse(path, media_type="image/png")


@router.get("/api/jobs/{key}/export/{format}")
def export(request: Request, key: str, format: str, branch: str = "raw"):
    job, _ = ready_result(request, key)
    if branch not in ["raw", "classical", "dae"] or format not in ["txt", "json", "rttm", "csv"]:
        raise SpeechLabError("INVALID_EXPORT", "Unknown export format or branch", 404)
    name = {
        "txt": f"transcript_{branch}.txt",
        "json": "result.json",
        "rttm": f"segments_{branch}.rttm",
        "csv": "metrics.csv",
    }[format]
    path = Path(job["artifact_dir"]) / name
    if not path.is_file():
        raise SpeechLabError("ARTIFACT_NOT_FOUND", "Export unavailable for this branch", 404)
    return FileResponse(path, filename=name, media_type="application/octet-stream")


@router.delete("/api/jobs/{key}")
def delete(request: Request, key: str):
    request.app.state.storage.delete(key)
    return {"deleted": True, "contributions": "Separate contributions remain until explicit withdrawal"}
