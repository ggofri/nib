"""Merge mined JSONL into train/test/unseen files.

usage: uv run --with tokenizers --with huggingface_hub python scripts/build_dataset.py DATA_DIR OUT_DIR [PIN.jsonl]
Keeps conventional commits only (label = normalized header), trims diffs to the token budget, adds the repo's
previous headers as context, and softly balances types. PIN.jsonl keeps a previous test set (by sha) comparable.
unseen.jsonl holds whole repos never trained on, to measure generalization.
"""
import hashlib
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nib.compress import BUDGET_TOKENS, approx_count, parse_compressed, render  # noqa: E402
from nib.prompt import HISTORY_N, make_prompt  # noqa: E402
from nib.validate import HEADER, normalize  # noqa: E402

UNSEEN = ("honojs/hono", "biomejs/biome", "PostHog/posthog", "ast-grep/ast-grep", "goreleaser/goreleaser")
NO_HISTORY = 10  # 1 in N rows gets no history, so a fresh repo still works
NOISE = re.compile(r"#\d|\b[A-Z]{2,}-\d{2,}|\bv?\d+\.\d+\.\d+|\brelease\b")


def _vague(label: str) -> bool:
    """Labels not worth imitating: one or two words, ticket/PR references, version releases."""
    subject = label.split(": ", 1)[-1]
    return len(subject.split()) < 3 or bool(NOISE.search(subject))


def _rank(r) -> str:  # deterministic sample: order by sha hash, so reruns give the same dataset
    return hashlib.sha1(r["sha"].encode()).hexdigest()


def _balance(rows: list, total: int) -> list:
    """Soft class balance: each type gets a share of `total` proportional to sqrt(its frequency)."""
    by = defaultdict(list)
    for r in sorted(rows, key=_rank):
        by[r["type"]].append(r)
    out, left = [], total
    while by and left > 0:
        norm = sum(math.sqrt(len(v)) for v in by.values())
        small = {t: v for t, v in by.items() if len(v) <= left * math.sqrt(len(v)) / norm}
        if not small:  # nobody runs out: hand out the shares and stop
            for v in by.values():
                out += v[: round(left * math.sqrt(len(v)) / norm)]
            break
        for t, v in small.items():
            out += v
            left -= len(v)
            del by[t]
    return out


def build(data_dir: str, out_dir: str, cap: int = 6000, test_n: int = 1000, train_n: int = 60_000,
          pin: str | None = None, count=approx_count, unseen=UNSEEN):
    pinned = [json.loads(l)["sha"] for l in open(pin)] if pin else []
    rows = {"train": defaultdict(list), "test": defaultdict(list), "unseen": defaultdict(list)}
    seen = set()
    for f in sorted(Path(data_dir).glob("*.jsonl")):
        repo_rows = sorted((json.loads(l) for l in f.open()), key=lambda r: r.get("date", ""))
        headers = []  # what `git log` would have shown before each commit
        for r in repo_rows:
            history, headers = headers, (headers + [r["message"].split("\n")[0]])[-HISTORY_N:]
            if not r["conventional"] or r["diff_hash"] in seen:
                continue
            seen.add(r["diff_hash"])
            label = normalize(r["message"]).split("\n")[0]
            if not (m := HEADER.match(label)):
                continue
            r.update(history=history, label=label, type=m.group(1))
            rows["unseen" if r["repo"] in unseen else r["split"]][r["repo"]].append(r)

    train = [r for rs in rows["train"].values() for r in [r for r in sorted(rs, key=_rank) if not _vague(r["label"])][:cap]]
    train = _balance([r for r in train if r["sha"] not in set(pinned)], train_n)
    train_hashes = {r["diff_hash"] for r in train}
    test_pool = [r for rs in rows["test"].values() for r in rs if r["diff_hash"] not in train_hashes]
    if pinned:
        by_sha = {r["sha"]: r for r in test_pool}
        test = [by_sha[s] for s in pinned if s in by_sha]
    else:
        test = sorted(test_pool, key=_rank)[:test_n]
    new = sorted((r for rs in rows["unseen"].values() for r in rs if r["diff_hash"] not in train_hashes), key=_rank)[:test_n]

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for name, rs in (("train", train), ("test", test), ("unseen", new)):
        sizes[name] = 0
        with (out / f"{name}.jsonl").open("w") as fh:
            for r in sorted(rs, key=_rank):
                diff = render(*parse_compressed(r["diff"]), BUDGET_TOKENS, count)
                if not diff:
                    continue
                history = [] if name == "train" and int(_rank(r), 16) % NO_HISTORY == 0 else r["history"]
                fh.write(json.dumps({
                    "repo": r["repo"], "sha": r["sha"], "license": r["license"],
                    "prompt": make_prompt(diff, history), "completion": r["label"],
                }) + "\n")
                sizes[name] += 1
    return sizes


if __name__ == "__main__":
    from huggingface_hub import hf_hub_download
    from tokenizers import Tokenizer

    tok = Tokenizer.from_file(hf_hub_download("Qwen/Qwen2.5-Coder-0.5B-Instruct", "tokenizer.json"))
    a = sys.argv
    # same vocab as llama.cpp's tokenize on the GGUF
    print(build(a[1], a[2], pin=a[3] if len(a) > 3 else None, count=lambda t: len(tok.encode(t).ids)))
