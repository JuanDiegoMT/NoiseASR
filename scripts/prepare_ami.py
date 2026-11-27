import argparse
import json
from pathlib import Path

from speechlab.data.ami import prepare_ami_session
from speechlab.data.manifests import write_jsonl


def main():
    p = argparse.ArgumentParser(
        description="Prepare verified official AMI releases; no automatic mirror/license assumptions"
    )
    p.add_argument(
        "--session-map", type=Path, required=True, help='JSON: {"session_id":"path/to/documented-mixed.wav"}'
    )
    p.add_argument("--words-dir", type=Path, required=True)
    p.add_argument(
        "--release-provenance",
        required=True,
        help="Exact official audio/annotation release and attribution URL",
    )
    a = p.parse_args()
    rows = []
    for session, audio in json.loads(a.session_map.read_text()).items():
        row = prepare_ami_session(session, audio, a.words_dir)
        row["release_provenance"] = a.release_provenance
        rows.append(row)
    write_jsonl("data/manifests/final/ami_test.jsonl", rows)
    print(f"Prepared {len(rows)} AMI sessions. Review alignment/UEM before any evaluation.")


if __name__ == "__main__":
    main()
