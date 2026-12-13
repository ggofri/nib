"""Diff compressor (SPEC.md §3.4). Same function for training and inference."""
import re

BUDGET_TOKENS = 200  # CPU prefill is ~150 tok/s on the target laptop, so tokens are latency
MAX_LINE = 100
IGNORE = re.compile(
    r"(^|/)(package-lock\.json|pnpm-lock\.yaml|yarn\.lock|Cargo\.lock|uv\.lock|poetry\.lock|go\.sum|bun\.lockb?)$"
    r"|(^|/)(dist|build|\.next|node_modules|__snapshots__|__generated__)/"
    r"|\.(snap|min\.js|min\.css|map|png|jpe?g|gif|ico|woff2?|pdf|svg)$|\.generated\.",
)


def _files(diff: str):
    for chunk in re.split(r"^(?=diff --git )", diff, flags=re.M):
        m = re.match(r"diff --git a/(.+?) b/(.+)", chunk)
        if m:
            yield m.group(1), m.group(2), chunk


def approx_count(text: str) -> int:
    """Conservative token estimate (code is ~3 chars/token); pass a real tokenizer's count when you have one."""
    return len(text) // 3 + 1


def parse(diff: str):
    """Split a git diff into (summaries, bodies, paths); bodies are (path, added, removed, changed lines)."""
    summaries, bodies, paths = [], [], []
    for a, b, chunk in _files(diff):
        if IGNORE.search(b) or IGNORE.search(a) or re.search(r"^(Binary files |GIT binary patch)", chunk, re.M):
            continue
        if re.search(r"^similarity index 100%", chunk, re.M):
            summaries.append(f"renamed: {a} -> {b}")
        elif re.search(r"^deleted file mode", chunk, re.M):
            summaries.append(f"deleted: {a}")
        else:
            lines = [l for l in chunk.split("\n") if l.startswith(("@@", "+", "-")) and not l.startswith(("+++", "---"))]
            if not lines:
                continue
            add = sum(l.startswith("+") for l in lines)
            bodies.append((b, add, sum(l.startswith("-") for l in lines), lines))
        paths.append(b)
    return summaries, bodies, paths


def parse_compressed(text: str):
    """Inverse of the old (char-budget) output format, so stored datasets can be re-rendered without re-mining."""
    summaries, bodies = [], []
    for l in text.split("\n"):
        m = re.match(r"--- (\S+) \(\+(\d+) -(\d+)\)$", l)
        if m:
            bodies.append((m.group(1), int(m.group(2)), int(m.group(3)), []))
        elif l.startswith(("renamed: ", "deleted: ")):
            summaries.append(l)
        elif bodies and l.startswith(("@@", "+", "-")):
            bodies[-1][3].append(l)
    return summaries, bodies


def _line(l: str) -> str | None:
    if l.startswith("@@"):  # line numbers cost tokens and say nothing; keep the function context
        ctx = l.split("@@")[-1].strip()
        return f"@@ {ctx[:60]}" if ctx else None
    return l[:MAX_LINE]


def render(summaries, bodies, budget_tokens: int = BUDGET_TOKENS, count=approx_count) -> str:
    out, remaining = [], budget_tokens
    for i, sm in enumerate(summaries):
        if remaining < budget_tokens * 0.6:  # renames/deletes may use at most 40% of the budget
            out.append(f"... {len(summaries) - i} more renamed/deleted")
            break
        out.append(sm[:200])
        remaining -= count(out[-1]) + 1
    for i, (path, add, rem, lines) in enumerate(bodies):
        left = len(bodies) - i
        if remaining < 20:
            out.append(f"... {left} more files")
            break
        share = remaining // left
        text = f"--- {path} (+{add} -{rem})"
        used = count(text) + 1
        for l in map(_line, lines):
            if l is None:
                continue
            c = count(l) + 1
            if used + c > share:
                text += "\n[truncated]"
                break
            text += "\n" + l
            used += c
        out.append(text)
        remaining -= used
    return "\n".join(out)


def compress(diff: str, budget_tokens: int = BUDGET_TOKENS, count=approx_count) -> tuple[str, list[str]]:
    """Return (compressed diff, kept paths). Empty string when nothing meaningful remains."""
    summaries, bodies, paths = parse(diff)
    return render(summaries, bodies, budget_tokens, count), paths
