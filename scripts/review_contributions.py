import argparse
import json
import time
from pathlib import Path

from app.services.storage import Storage, safe_id
from speechlab.config import load_config
from speechlab.data.manifests import atomic_json, sha256


def main():
    parser = argparse.ArgumentParser(description="Offline human review; approval does not trigger training")
    parser.add_argument("--config", default="configs/smoke.yaml")
    parser.add_argument("--approve", help="Explicit contribution UUID reviewed by the operator")
    parser.add_argument("--reviewer", help="Local reviewer pseudonym")
    args = parser.parse_args()
    config = load_config(args.config)
    storage = Storage(config.runtime_dir)
    with storage.connect() as db:
        if not args.approve:
            print([dict(row) for row in db.execute("SELECT id,status,consent_at FROM contributions")])
            return
        safe_id(args.approve)
        if not args.reviewer:
            parser.error("--reviewer is required for approval")
        row = db.execute("SELECT * FROM contributions WHERE id=?", (args.approve,)).fetchone()
        if not row or row["status"] != "pending":
            raise ValueError("Contribution is not pending with active consent")
        path = Path(row["manifest_path"])
        manifest = json.loads(path.read_text())
        if sha256(path.parent / "audio.wav") != manifest["audio_sha256"]:
            raise ValueError("Audio changed since contribution")
        manifest.update(status="approved", reviewed_at=time.time(), reviewer=args.reviewer)
        atomic_json(path, manifest)
        # Keep path stable so withdrawal always removes the actual audio.
        db.execute("UPDATE contributions SET status='approved' WHERE id=?", (args.approve,))
        output = Path(config.data_dir) / "user/approved" / f"{args.approve}.json"
        atomic_json(
            output,
            {
                "contribution_id": args.approve,
                "manifest_path": str(path.resolve()),
                "warning": "Recheck live consent before each training manifest; not a paired DAE sample",
            },
        )
        print(f"Approved {args.approve}; no training started")


if __name__ == "__main__":
    main()
