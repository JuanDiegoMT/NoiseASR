import shutil
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, Request

from app.api.jobs import ready_result
from app.api.schemas import ContributionRequest, Reference
from app.services.storage import safe_id
from speechlab.data.manifests import atomic_json, sha256
from speechlab.errors import SpeechLabError
from speechlab.evaluation.metrics import score_predictions

router = APIRouter()


@router.post("/api/jobs/{key}/reference")
def reference(request: Request, key: str, annotation: Reference):
    job, result = ready_result(request, key)
    duration = result["input"]["duration_s"]
    value = annotation.model_dump()
    if annotation.segments is not None:
        previous = 0
        for segment in annotation.segments:
            if segment.end_s > duration or segment.start_s < previous:
                raise SpeechLabError(
                    "INVALID_REFERENCE", "Reference intervals must be sorted and within audio duration"
                )
            previous = segment.start_s
    revision = request.app.state.storage.save_reference(key, value)
    metrics = {
        name: score_predictions(value, branch["segments"], {"duration_s": duration})
        for name, branch in result["branches"].items()
        if branch["status"] == "completed"
    }
    atomic_json(Path(job["artifact_dir"]) / f"reference_{revision}.json", value)
    atomic_json(Path(job["artifact_dir"]) / f"reference_metrics_{revision}.json", metrics)
    return {"revision": revision, "metrics": metrics, "raw_result_unchanged": True}


@router.post("/api/jobs/{key}/contribution", status_code=201)
def contribute(request: Request, key: str, consent: ContributionRequest):
    storage = request.app.state.storage
    with storage.lock:
        job, result = ready_result(request, key)
        annotation = storage.get_reference(key, consent.reference_revision)
        cid, now = str(uuid.uuid4()), time.time()
        directory = Path(request.app.state.config.data_dir).resolve() / "user/pending" / cid
        directory.mkdir(parents=True)
        source = Path(job["artifact_dir"]) / "input.wav"
        shutil.copy2(source, directory / "audio.wav")
        value = {
            "contribution_id": cid,
            "consent_version": consent.consent_version,
            "consent_at": now,
            "scope": "local ASR/diarization research, after human review",
            "status": "pending",
            "annotation": annotation,
            "reference_revision": consent.reference_revision,
            "audio_sha256": sha256(directory / "audio.wav"),
            "duration_s": result["input"]["duration_s"],
            "paired_clean_target": False,
        }
        atomic_json(directory / "manifest.json", value)
        with storage.connect() as db:
            db.execute(
                "INSERT INTO contributions VALUES (?,?,?,?,?,?,?)",
                (cid, key, consent.consent_version, now, "pending", str(directory / "manifest.json"), None),
            )
    return {"contribution_id": cid, "status": "pending_review", "scope": value["scope"]}


@router.delete("/api/contributions/{cid}")
def withdraw(request: Request, cid: str):
    safe_id(cid)
    storage = request.app.state.storage
    with storage.lock, storage.connect() as db:
        row = db.execute("SELECT * FROM contributions WHERE id=?", (cid,)).fetchone()
        if row is None:
            raise SpeechLabError("CONTRIBUTION_NOT_FOUND", "Contribution not found", 404)
        if row["status"] != "withdrawn":
            path = Path(row["manifest_path"]).resolve().parent
            user_root = Path(request.app.state.config.data_dir).resolve() / "user"
            if not path.is_relative_to(user_root) or path.name != cid:
                raise RuntimeError("Unsafe contribution directory")
            shutil.rmtree(path)
            approved = user_root / "approved" / f"{cid}.json"
            approved.unlink(missing_ok=True)
            db.execute(
                "UPDATE contributions SET status='withdrawn',withdrawn_at=?,manifest_path=NULL,job_id=NULL WHERE id=?",
                (time.time(), cid),
            )
    return {"withdrawn": True, "warning": "Already trained models may require retraining to remove influence"}
