import time
from pathlib import Path

import pytest

from app.services.storage import Storage
from speechlab.errors import SpeechLabError


def staging(root, name):
    path = root / name
    path.mkdir()
    (path / "input.wav").write_bytes(b"unit fixture only")
    return path


def test_queue_claim_recovery_delete_and_limit(tmp_path):
    storage = Storage(tmp_path / "runtime", max_pending=1)
    key = storage.enqueue({}, staging(tmp_path, "a"))
    with pytest.raises(SpeechLabError) as error:
        storage.enqueue({}, staging(tmp_path, "b"))
    assert error.value.code == "QUEUE_FULL"
    assert storage.claim()["id"] == key
    assert storage.claim() is None
    with pytest.raises(SpeechLabError) as error:
        storage.delete(key)
    assert error.value.code == "JOB_ACTIVE"
    storage.recover()
    assert storage.get(key)["error"]["code"] == "INTERRUPTED"
    directory = Path(storage.get(key)["artifact_dir"])
    storage.delete(key)
    assert not directory.exists()


def test_cleanup_and_reference_revisions(tmp_path):
    storage = Storage(tmp_path / "runtime")
    key = storage.enqueue({}, staging(tmp_path, "a"))
    assert storage.save_reference(key, {"transcript": "one"}) == 1
    assert storage.save_reference(key, {"transcript": "two"}) == 2
    assert storage.get_reference(key, 1)["transcript"] == "one"
    storage.update(key, "completed", "finished", 1)
    with storage.connect() as db:
        db.execute("UPDATE jobs SET updated_at=? WHERE id=?", (time.time() - 25 * 3600, key))
    storage.cleanup(24)
    with pytest.raises(SpeechLabError):
        storage.get(key)
    with storage.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM refs").fetchone()[0] == 0
