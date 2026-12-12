"""Merge mined JSONL into train/test files (SPEC.md §4.2).

usage: python scripts/build_dataset.py DATA_DIR OUT_DIR [CAP_PER_REPO=6000] [TEST_N=1000]
Keeps conventional commits only, labels = normalized message, dedupes diffs across repos,
caps train per repo, and drops test diffs that also appear in train.
"""
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nib.prompt import make_prompt  # noqa: E402
from nib.validate import normalize  # noqa: E402


def build(data_dir: str, out_dir: str, cap: int = 6000, test_n: int = 1000):
    rows = {"train": defaultdict(list), "test": defaultdict(list)}
    seen = set()
    for f in sorted(Path(data_dir).glob("*.jsonl")):
        for line in f.open():
            r = json.loads(line)
            if not r["conventional"] or r["diff_hash"] in seen:
                continue
            seen.add(r["diff_hash"])
            rows[r["split"]][r["repo"]].append(r)
    # deterministic sample: order by sha hash, so reruns give the same dataset
    key = lambda r: hashlib.sha1(r["sha"].encode()).hexdigest()
    train = [r for rs in rows["train"].values() for r in sorted(rs, key=key)[:cap]]
    train_hashes = {r["diff_hash"] for r in train}
    test = sorted((r for rs in rows["test"].values() for r in rs if r["diff_hash"] not in train_hashes), key=key)[:test_n]
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, rs in (("train", train), ("test", test)):
        with (out / f"{name}.jsonl").open("w") as fh:
            for r in rs:
                fh.write(json.dumps({
                    "repo": r["repo"], "sha": r["sha"], "license": r["license"],
                    "prompt": make_prompt(r["diff"]), "completion": normalize(r["message"]),
                }) + "\n")
    return len(train), len(test)


if __name__ == "__main__":
    a = sys.argv
    print(build(a[1], a[2], *(int(x) for x in a[3:])))
