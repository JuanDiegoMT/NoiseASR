import json
import shutil
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from speechlab.errors import SpeechLabError


def safe_id(value):
    try:
        if str(uuid.UUID(str(value))) != str(value):
            raise ValueError()
    except ValueError as exc:
        raise SpeechLabError("INVALID_ID", "Invalid identifier", 404) from exc
    return str(value)


class Storage:
    def __init__(self, root, max_pending=5):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db_path, self.max_pending = self.root / "jobs.sqlite3", max_pending
        self.lock = threading.RLock()
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,status TEXT,stage TEXT,progress REAL,
                  created_at REAL,updated_at REAL,config_json TEXT,error_json TEXT,artifact_dir TEXT);
                CREATE TABLE IF NOT EXISTS refs(id TEXT PRIMARY KEY,job_id TEXT REFERENCES jobs(id) ON DELETE CASCADE,
                  revision INTEGER,annotation_json TEXT,created_at REAL, UNIQUE(job_id,revision));
                CREATE TABLE IF NOT EXISTS contributions(id TEXT PRIMARY KEY,job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
                  consent_version TEXT,consent_at REAL,status TEXT,manifest_path TEXT,withdrawn_at REAL);
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.db_path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def get(self, key):
        safe_id(key)
        with self.connect() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (key,)).fetchone()
        if row is None:
            raise SpeechLabError("JOB_NOT_FOUND", "Job not found", 404)
        result = dict(row)
        result["config"] = json.loads(result.pop("config_json"))
        result["error"] = json.loads(result.pop("error_json")) if result["error_json"] else None
        return result

    def enqueue(self, config, staging):
        key, now = str(uuid.uuid4()), time.time()
        target = self.root / "jobs" / key
        with self.lock, self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            pending = db.execute("SELECT COUNT(*) FROM jobs WHERE status='queued'").fetchone()[0]
            if pending >= self.max_pending:
                raise SpeechLabError("QUEUE_FULL", "Local queue is full; try again later", 429)
            target.parent.mkdir(exist_ok=True)
            shutil.move(str(staging), target)
            db.execute(
                "INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?,?)",
                (key, "queued", "queued", 0, now, now, json.dumps(config), None, str(target)),
            )
        return key

    def update(self, key, status, stage, progress=None, error=None):
        with self.lock, self.connect() as db:
            db.execute(
                "UPDATE jobs SET status=?,stage=?,progress=?,updated_at=?,error_json=? WHERE id=?",
                (status, stage, progress, time.time(), json.dumps(error) if error else None, key),
            )

    def recover(self):
        with self.connect() as db:
            db.execute(
                "UPDATE jobs SET status='failed',stage='interrupted',error_json=? WHERE status='running'",
                (
                    json.dumps(
                        {
                            "code": "INTERRUPTED",
                            "message": "Previous worker stopped; submit again",
                            "detail": None,
                        }
                    ),
                ),
            )

    def claim(self):
        with self.lock, self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT id FROM jobs WHERE status='queued' ORDER BY created_at LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            db.execute(
                "UPDATE jobs SET status='running',stage='decode',updated_at=? WHERE id=?",
                (time.time(), row[0]),
            )
        return self.get(row[0])

    def delete(self, key):
        with self.lock:
            job = self.get(key)
            if job["status"] == "running":
                raise SpeechLabError("JOB_ACTIVE", "Wait for analysis to stop before deleting", 409)
            with self.connect() as db:
                db.execute("DELETE FROM jobs WHERE id=?", (key,))
            target = Path(job["artifact_dir"]).resolve()
            if target.parent != self.root / "jobs":
                raise RuntimeError("Unsafe job directory")
            shutil.rmtree(target, ignore_errors=False)

    def cleanup(self, hours):
        with self.connect() as db:
            ids = [
                r[0]
                for r in db.execute(
                    "SELECT id FROM jobs WHERE updated_at<? AND status NOT IN ('queued','running')",
                    (time.time() - hours * 3600,),
                )
            ]
        for key in ids:
            self.delete(key)

    def save_reference(self, key, annotation):
        with self.lock, self.connect() as db:
            revision = db.execute(
                "SELECT COALESCE(MAX(revision),0)+1 FROM refs WHERE job_id=?", (key,)
            ).fetchone()[0]
            db.execute(
                "INSERT INTO refs VALUES (?,?,?,?,?)",
                (str(uuid.uuid4()), key, revision, json.dumps(annotation), time.time()),
            )
        return revision

    def get_reference(self, key, revision):
        with self.connect() as db:
            row = db.execute(
                "SELECT annotation_json FROM refs WHERE job_id=? AND revision=?", (key, revision)
            ).fetchone()
        if not row:
            raise SpeechLabError("REFERENCE_NOT_FOUND", "Reference revision not found", 404)
        return json.loads(row[0])
