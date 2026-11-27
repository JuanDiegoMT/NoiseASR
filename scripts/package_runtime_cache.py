"""Native Windows helper: archive installed Linux packages to avoid per-file 9P copies."""

import argparse
import tarfile
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, default=Path(".venv/lib/python3.11/site-packages"))
    p.add_argument("--output", type=Path, default=Path(".tools/site-packages.tar"))
    args = p.parse_args()
    if args.output.exists():
        raise FileExistsError("Runtime archive already exists; reuse it or choose a new path")
    args.output.parent.mkdir(parents=True, exist_ok=True)

    def runtime_only(info):
        excluded = {"__pycache__", "tests", "test", "include", "docs"}
        return None if any(part in excluded for part in Path(info.name).parts) else info

    with tarfile.open(args.output, "w") as archive:
        for item in args.source.iterdir():
            archive.add(item, arcname=item.name, filter=runtime_only)
    print(args.output, args.output.stat().st_size)


if __name__ == "__main__":
    main()
