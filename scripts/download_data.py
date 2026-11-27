"""Sequential, resumable official-mirror downloads. No downloads in tests."""

import argparse
import hashlib
import json
import shutil
import tarfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from speechlab.data.manifests import atomic_json, sha256

MIRRORS = ["https://openslr.elda.org/resources", "https://openslr.trmal.net/resources"]


def download(url, destination, max_bytes=13_000_000_000):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    part = destination.with_suffix(destination.suffix + ".part")
    for attempt in range(3):
        offset = part.stat().st_size if part.exists() else 0
        request = urllib.request.Request(url, headers={"Range": f"bytes={offset}-"} if offset else {})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                resumed = response.status == 206 and offset > 0
                if resumed and not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
                    raise ValueError("Server returned an inconsistent resume range")
                total = int(response.headers.get("Content-Length", 0)) + (offset if resumed else 0)
                if total > max_bytes:
                    raise ValueError(f"Download exceeds {max_bytes} byte budget")
                written = offset if resumed else 0
                with part.open("ab" if resumed else "wb") as out:
                    while block := response.read(1024 * 1024):
                        written += len(block)
                        if written > max_bytes:
                            raise ValueError("Download byte budget exceeded")
                        out.write(block)
                if total and written != total:
                    raise OSError("Incomplete response")
            part.replace(destination)
            return
        except (OSError, urllib.error.URLError):
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def extract_archive(archive, destination, noise_only=False):
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    # Streaming member iteration bounds RAM. Refuse links, devices and any traversal.
    with tarfile.open(archive, "r|gz") as tar:
        for member in tar:
            target = (destination / member.name).resolve()
            if not target.is_relative_to(destination) or member.issym() or member.islnk() or member.isdev():
                raise ValueError("Unsafe archive member")
            keep = (
                not noise_only
                or "/noise/" in f"/{member.name}/"
                or Path(member.name).name.lower() in {"license", "readme", "copying"}
            )
            if not keep or member.isdir():
                continue
            if not member.isfile():
                raise ValueError("Unsupported archive member")
            if target.exists():
                if target.stat().st_size != member.size:
                    raise ValueError(f"Existing extraction differs: {target}")
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(member) as source, target.open("xb") as out:
                shutil.copyfileobj(source, out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=["smoke", "final"], default="smoke")
    parser.add_argument(
        "--datasets", nargs="+", choices=["librispeech", "musan", "lm"], default=["librispeech", "musan"]
    )
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    root = Path(args.data_dir)
    root.mkdir(exist_ok=True, parents=True)
    manifest_path = root / "download_manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    catalog = []
    if "librispeech" in args.datasets:
        catalog += (
            [(31, name, "librispeech") for name in ["train-clean-5.tar.gz", "dev-clean-2.tar.gz"]]
            if args.profile == "smoke"
            else [
                (12, name, "librispeech")
                for name in ["train-clean-100.tar.gz", "dev-clean.tar.gz", "test-clean.tar.gz"]
            ]
        )
    if "musan" in args.datasets:
        catalog.append((17, "musan.tar.gz", "musan"))
    if "lm" in args.datasets:
        catalog += [
            (11, name, "lm")
            for name in ["librispeech-vocab.txt", "librispeech-lexicon.txt", "3-gram.pruned.3e-7.arpa.gz"]
        ]
    for resource, name, dataset in catalog:
        path = root / "raw/archives" / name
        entry = {
            "dataset": dataset,
            "release": f"OpenSLR SLR{resource}",
            "profile": args.profile,
            "attribution": f"https://openslr.org/{resource}/",
            "license": "Public domain" if resource == 11 else "CC BY 4.0; retain included per-file terms",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "status": "pending",
        }
        manifest[name] = entry
        atomic_json(manifest_path, manifest)
        try:
            if not path.exists():
                if args.offline:
                    raise FileNotFoundError(f"Place official archive at {path}")
                for mirror in MIRRORS:
                    try:
                        entry["url"] = f"{mirror}/{resource}/{name}"
                        print(f"Downloading {entry['url']}", flush=True)
                        download(entry["url"], path)
                        break
                    except (OSError, urllib.error.URLError):
                        if mirror == MIRRORS[-1]:
                            raise
            entry["sha256"] = sha256(path)
            entry["bytes"] = path.stat().st_size
            # Verify publisher MD5 whenever the resource supplies it. Never call a local SHA a publisher check.
            checksum_file = root / "raw/archives" / f"slr{resource}_md5sum.txt"
            if resource in (12, 31):
                if not checksum_file.exists() and not args.offline:
                    download(f"{MIRRORS[0]}/{resource}/md5sum.txt", checksum_file, max_bytes=100000)
                if not checksum_file.exists():
                    raise FileNotFoundError(f"Publisher checksums required: {checksum_file}")
                expected = {
                    line.split()[-1].lstrip("*"): line.split()[0]
                    for line in checksum_file.read_text().splitlines()
                    if line.strip()
                }.get(name)
                with path.open("rb") as f:
                    actual = hashlib.file_digest(f, "md5").hexdigest()
                if not expected or expected != actual:
                    raise ValueError(f"Publisher MD5 mismatch for {name}; preserve archive for inspection")
                entry["publisher_checksum_verified"] = True
            else:
                entry["publisher_checksum_verified"] = False
            if name.endswith(".tar.gz"):
                extract_archive(
                    path, root / "raw" / dataset, noise_only=dataset == "musan" and args.profile == "smoke"
                )
            elif dataset == "lm":
                target = root / "raw/lm" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    shutil.copy2(path, target)
            entry["status"] = "complete"
        except Exception as exc:
            entry.update(status="failed", error=f"{type(exc).__name__}: {exc}")
            atomic_json(manifest_path, manifest)
            raise
        atomic_json(manifest_path, manifest)
        print(f"Verified locally: {name} ({entry['bytes']} bytes)", flush=True)


if __name__ == "__main__":
    main()
