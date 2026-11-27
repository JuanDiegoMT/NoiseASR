import logging
import threading
import time

from app.services.pipeline import run_pipeline
from speechlab.errors import SpeechLabError


class Worker:
    def __init__(self, storage, registry):
        self.storage, self.registry = storage, registry
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True, name="speechlab-worker")

    def start(self):
        self.storage.recover()
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        self.thread.join(timeout=190)

    def run(self):
        cleanup_at = 0
        while not self.stop_event.is_set():
            if time.time() > cleanup_at:
                self.storage.cleanup(self.registry.config.retention_hours)
                cleanup_at = time.time() + 300
            job = self.storage.claim()
            if job is None:
                self.stop_event.wait(0.2)
                continue
            try:
                result = run_pipeline(
                    job,
                    self.registry,
                    lambda stage, fraction: self.storage.update(job["id"], "running", stage, fraction),
                )
                error = (
                    {
                        "code": "ANALYSIS_FAILED",
                        "message": "All branches failed; check model readiness",
                        "detail": None,
                    }
                    if result["status"] == "failed"
                    else None
                )
                self.storage.update(job["id"], result["status"], "finished", 1, error)
            except Exception as exc:
                error = (
                    exc.as_dict()
                    if isinstance(exc, SpeechLabError)
                    else {
                        "code": "INTERNAL_ERROR",
                        "message": "Analysis failed; see local diagnostics",
                        "detail": None,
                    }
                )
                # Log exception class only; no audio, transcript or potentially private paths.
                logging.error("Job %s failed: %s", job["id"], type(exc).__name__)
                self.storage.update(job["id"], "failed", "failed", None, error)
