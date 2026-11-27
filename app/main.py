import os
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.errors import install_handlers
from app.api.limits import UploadLimit
from app.api.jobs import router as jobs_router
from app.api.references import router as references_router
from app.services.model_registry import ModelRegistry
from app.services.storage import Storage
from app.services.worker import Worker
from speechlab.config import load_config


def create_app(config=None, *, start_worker=True):
    config = config or load_config(os.environ.get("SPEECHLAB_CONFIG", "configs/smoke.yaml"))
    storage = Storage(config.runtime_dir, config.max_pending_jobs)
    registry = ModelRegistry(config)
    worker = Worker(storage, registry)

    @asynccontextmanager
    async def lifespan(app):
        if start_worker:
            worker.start()
        yield
        if start_worker:
            worker.stop()

    app = FastAPI(title="SpeechLab", lifespan=lifespan)
    app.add_middleware(UploadLimit)
    app.state.config, app.state.storage, app.state.registry = config, storage, registry
    install_handlers(app)

    @app.middleware("http")
    async def local_origin(request: Request, call_next):
        origin = request.headers.get("origin")
        if (
            request.method in ["POST", "DELETE", "PUT", "PATCH"]
            and origin
            and urlparse(origin).netloc != request.headers.get("host")
        ):
            return JSONResponse(
                {
                    "error": {
                        "code": "ORIGIN_REJECTED",
                        "message": "Use the local application page",
                        "detail": None,
                    }
                },
                status_code=403,
            )
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self' blob:; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'"
        )
        return response

    static = Path(__file__).parent / "static"
    app.mount("/static", StaticFiles(directory=static), name="static")
    app.include_router(jobs_router)
    app.include_router(references_router)

    @app.get("/")
    def index():
        return FileResponse(static / "index.html")

    @app.get("/api/health")
    def health():
        return {"alive": True, "models": registry.readiness(), "profile": config.profile}

    @app.get("/api/config")
    def configuration():
        return {
            "formats": ["wav", "flac", "mp3", "m4a", "ogg", "webm"],
            "max_bytes": 50 * 1024 * 1024,
            "min_duration_s": 1,
            "max_duration_s": 300,
            "language": "en",
            "speaker_range": [1, 6],
            "sampling_frequency": [4000, 8000, 16000],
            "bit_depth": [4, 8, 16],
            "snr_db": [-10, 40],
            "model_versions": registry.versions(),
            "retention_hours": config.retention_hours,
            "llm_enabled": False,
        }

    return app


app = create_app()
