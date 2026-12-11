"""Diff compressor (SPEC.md §3.4). Same function for training and inference."""
import re

BUDGET_TOKENS = 1500
CHARS_PER_TOKEN = 4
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


def compress(diff: str, budget_tokens: int = BUDGET_TOKENS) -> tuple[str, list[str]]:
    """Return (compressed diff, kept paths). Empty string when nothing meaningful remains."""
    summaries, bodies, paths = [], [], []
    for a, b, chunk in _files(diff):
        if IGNORE.search(b) or IGNORE.search(a) or "Binary files" in chunk or "GIT binary patch" in chunk:
            continue
        if re.search(r"^similarity index 100%", chunk, re.M):
            summaries.append(f"renamed: {a} -> {b}")
        elif re.search(r"^deleted file mode", chunk, re.M):
            summaries.append(f"deleted: {a}")
        else:
            # keep hunk headers and changed lines only; context lines cost tokens
            lines = [l for l in chunk.split("\n") if l.startswith(("@@", "+", "-")) and not l.startswith(("+++", "---"))]
            if not lines:
                continue
            add = sum(l.startswith("+") for l in lines)
            bodies.append((b, add, len(lines) - add - sum(l.startswith("@@") for l in lines), lines))
        paths.append(b)
    out = list(summaries)
    remaining = budget_tokens * CHARS_PER_TOKEN - sum(len(s) + 1 for s in summaries)
    for i, (path, add, rem, lines) in enumerate(bodies):
        share = max(remaining // (len(bodies) - i), 300)
        text = f"--- {path} (+{add} -{rem})\n" + "\n".join(lines)
        if len(text) > share:
            text = text[:share].rsplit("\n", 1)[0] + "\n[truncated]"
        out.append(text)
        remaining -= len(text) + 1
    return "\n".join(out), paths
