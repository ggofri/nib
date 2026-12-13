"""Benchmark Claude Haiku (low effort, via the `claude` CLI) on the same test set, scored like nib.

usage: python scripts/eval_haiku.py TEST.jsonl PREDS.jsonl [N] [--score-only]
Resumable: rows already in PREDS are not re-sent. Outputs are for measurement only, never for training.
"""
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nib.validate import HEADER, TYPES, validate  # noqa: E402

SYSTEM = (
    "You write the header line of a Conventional Commits 1.0.0 message for the diff you are given. "
    f"Format: type(scope)!: subject, at most 72 characters. Allowed types: {', '.join(TYPES)}. "
    "Scope is optional, kebab-case, the package or area changed. Subject is imperative, starts lowercase, "
    "no trailing period. Reply with ONLY the header line."
)
CMD = ["claude", "-p", "--model", "haiku", "--effort", "low", "--tools", "", "--strict-mcp-config",
       "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence",
       "--system-prompt", SYSTEM, "--output-format", "json"]


def score(pairs) -> dict:
    s = dict(n=0, valid=0, type_ok=0, scope_ok=0, scope_n=0)
    for ref_msg, got in pairs:
        ref, g = HEADER.match(ref_msg), HEADER.match(got)
        s["n"] += 1
        s["valid"] += not validate(got)
        s["type_ok"] += bool(g and ref and g.group(1) == ref.group(1))
        if ref and ref.group(2):
            s["scope_n"] += 1
            s["scope_ok"] += bool(g and g.group(2) == ref.group(2))
    return s


def ask(row: dict, cwd: str) -> dict | None:
    for _ in range(2):
        try:
            p = subprocess.run(CMD, input=row["prompt"], capture_output=True, text=True, cwd=cwd, timeout=120)
            d = json.loads(p.stdout)
        except (subprocess.TimeoutExpired, json.JSONDecodeError):
            continue
        if d.get("is_error"):
            continue
        lines = [l.strip().strip("`").strip() for l in d["result"].split("\n")]
        got = next((l for l in lines if l), "")
        u = d.get("usage", {})
        tokens_in = sum(u.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        return {"sha": row["sha"], "ref": row["completion"].split("\n")[0], "got": got,
                "tokens_in": tokens_in, "tokens_out": u.get("output_tokens", 0),
                "usd": d.get("total_cost_usd", 0), "ms": d.get("duration_ms", 0)}
    return None


def main() -> None:
    argv = [a for a in sys.argv[1:] if a != "--score-only"]
    test, out = argv[0], Path(argv[1])
    rows = [json.loads(l) for l in open(test)][: int(argv[2]) if len(argv) > 2 else 1000]
    done = {json.loads(l)["sha"] for l in out.open()} if out.exists() else set()
    todo = [] if "--score-only" in sys.argv else [r for r in rows if r["sha"] not in done]
    fails = 0
    with tempfile.TemporaryDirectory() as cwd, out.open("a") as fh, ThreadPoolExecutor(6) as pool:
        for f in as_completed([pool.submit(ask, r, cwd) for r in todo]):
            res = f.result()
            if res is None:
                fails += 1
                if fails > 20:  # quota or auth problem: stop instead of burning through the set
                    pool.shutdown(cancel_futures=True)
                    break
                continue
            fh.write(json.dumps(res) + "\n")
            fh.flush()
    preds = [json.loads(l) for l in out.open()]
    s = score((p["ref"], p["got"]) for p in preds)
    for k in ("tokens_in", "tokens_out", "usd", "ms"):
        s["avg_" + k] = round(sum(p.get(k, 0) for p in preds) / max(len(preds), 1), 5)
    s["failed"] = fails
    print(s)


if __name__ == "__main__":
    main()
