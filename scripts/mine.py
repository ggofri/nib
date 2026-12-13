"""Mine commits (SPEC.md §4.1). One repo at a time: clone bare -> mine -> delete clone.

usage: python scripts/mine.py OUT_DIR WORK_DIR owner/repo [owner/repo ...]
Resumable: a repo whose OUT_DIR/<owner>__<repo>.jsonl exists is skipped.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nib.compress import compress  # noqa: E402
from nib.validate import normalize, validate  # noqa: E402

BOT = re.compile(r"\[bot\]|dependabot|renovate|changeset-bot|vercel-release-bot|github-actions", re.I)
RELEASE = re.compile(r"^(v?\d+\.\d+\.\d+|release\b|version packages|merge\b|revert \"|.*-canary\.\d+)", re.I)
MAX_RAW_DIFF = 300_000  # chars; bigger diffs are generated/vendored noise
TEST_FRACTION = 0.10
STORE_TOKENS = 1500  # stored diffs stay long; the dataset builder trims them to the training budget
MAX_COMMITS = 15_000  # newest ones; the per-repo training cap is far lower


def commits(git_dir: str):
    """Stream (sha, date, author, email, message, raw_diff) without loading the whole log."""
    p = subprocess.Popen(
        ["git", "-C", git_dir, "log", "--no-merges", "-p", f"--max-count={MAX_COMMITS}", "--format=%x00%H%x01%aI%x01%an%x01%ae%x01%B%x01"],
        stdout=subprocess.PIPE,
    )
    buf = ""
    while chunk := p.stdout.read(1 << 20):
        buf += chunk.decode("utf-8", "replace")
        *done, buf = buf.split("\x00")
        for rec in done:
            if rec:
                yield rec.split("\x01", 5)
    if buf:
        yield buf.split("\x01", 5)
    p.wait()


def mine_repo(git_dir: str, repo: str, license: str) -> list[dict]:
    rows, seen = [], set()
    for rec in commits(git_dir):
        if len(rec) < 6:
            continue
        sha, date, name, email, msg, diff = rec
        msg = msg.strip()
        if BOT.search(name + email) or RELEASE.match(msg) or not diff.strip() or len(diff) > MAX_RAW_DIFF:
            continue
        small, paths = compress(diff, STORE_TOKENS)
        h = hashlib.sha1(small.encode()).hexdigest()
        if not small or h in seen:
            continue
        seen.add(h)
        rows.append({
            "repo": repo, "license": license, "sha": sha, "date": date, "message": msg,
            "diff": small, "paths": paths, "diff_hash": h,
            "conventional": not validate(normalize(msg)),
        })
    rows.sort(key=lambda r: r["date"])
    cut = len(rows) - int(len(rows) * TEST_FRACTION)  # time split: newest 10% = test
    for i, r in enumerate(rows):
        r["split"] = "train" if i < cut else "test"
    return rows


def license_of(repo: str) -> str:
    try:
        with urllib.request.urlopen(f"https://api.github.com/repos/{repo}", timeout=20) as r:
            return (json.load(r).get("license") or {}).get("spdx_id") or "NONE"
    except Exception:
        return "UNKNOWN"


def main(out: str, work: str, repos: list[str]):
    out_dir, work_dir = Path(out), Path(work)
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    for repo in repos:
        dest = out_dir / (repo.replace("/", "__") + ".jsonl")
        if dest.exists():
            print(f"skip {repo}", flush=True)
            continue
        clone = work_dir / repo.replace("/", "__")
        try:
            subprocess.run(["git", "clone", "-q", "--bare", f"https://github.com/{repo}.git", str(clone)], check=True)
            rows = mine_repo(str(clone), repo, license_of(repo))
            tmp = dest.with_suffix(".tmp")
            tmp.write_text("".join(json.dumps(r) + "\n" for r in rows))
            tmp.rename(dest)
            conv = sum(r["conventional"] for r in rows)
            print(f"{repo}: {len(rows)} kept, {conv} conventional", flush=True)
        except Exception as e:  # keep going; the repo is retried on the next run
            print(f"FAILED {repo}: {e}", flush=True)
        finally:
            shutil.rmtree(clone, ignore_errors=True)  # never keep more than one clone


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
