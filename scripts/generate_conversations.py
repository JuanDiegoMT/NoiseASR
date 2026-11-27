import argparse
from pathlib import Path

from speechlab.data.manifests import read_jsonl, write_jsonl
from speechlab.data.synthetic import generate_conversation


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--profile", choices=["smoke", "final"], default="smoke")
    p.add_argument("--count", type=int)
    p.add_argument("--seed", type=int, default=1042)
    args = p.parse_args()
    base = Path("data/manifests") / args.profile
    count = args.count or (10 if args.profile == "smoke" else 50)
    for split_index, split in enumerate(["train", "dev", "test"]):
        rows = read_jsonl(base / f"{split}.jsonl")
        noise = read_jsonl(base / f"noise_{split}.jsonl")
        max_k = min(6, len({r["speaker_id"] for r in rows}))
        results = []
        for i in range(count):
            key = f"syn_{split}_{i:04d}"
            existing = Path("data/synthetic") / args.profile / split / f"{key}.json"
            if existing.exists():
                import json

                results.append(json.loads(existing.read_text()))
                continue
            for attempt in range(100):
                try:
                    result = generate_conversation(
                        rows,
                        noise,
                        existing.parent,
                        key,
                        split,
                        i % max_k + 1,
                        args.seed + split_index * 100000 + i * 100 + attempt,
                    )
                    results.append(result)
                    break
                except ValueError:
                    if attempt == 99:
                        raise
        write_jsonl(base / f"conversations_{split}.jsonl", results)
    print(f"Generated/reused {count} conversations per split; see manifests for actual speaker counts")


if __name__ == "__main__":
    main()
