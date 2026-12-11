"""Strict Conventional Commits validator (SPEC.md §2) and rule-based normalizer."""
import re

TYPES = "feat fix docs style refactor perf test build ci chore revert".split()
HEADER = re.compile(
    rf"^({'|'.join(TYPES)})(?:\(([a-z0-9]+(?:-[a-z0-9]+)*)\))?(!)?: (\S.*)$"
)
FORBIDDEN = re.compile(r"\bWIP\b|co-authored-by|generated (?:with|by)|\bclaude\b|\bcodex\b|\bchatgpt\b", re.I)
BREAKING = "BREAKING CHANGE: "
ALIASES = {"feature": "feat", "bugfix": "fix", "documentation": "docs", "tests": "test", "perf": "perf"}


def validate(msg: str) -> list[str]:
    """Return a list of errors; empty means valid."""
    errs = []
    lines = msg.rstrip("\n").split("\n")
    header = lines[0]
    m = HEADER.match(header)
    if not m:
        return ["header: not `type(scope)!: subject` with an allowed type"]
    typ, _, bang, subject = m.groups()
    if len(header) > 72:
        errs.append("header: longer than 72 chars")
    if subject[0].isupper():
        errs.append("subject: must start lowercase")
    if subject.endswith("."):
        errs.append("subject: trailing period")
    if not msg.isascii():
        errs.append("message: non-ASCII (emoji?) not allowed")
    if FORBIDDEN.search(msg) or header.startswith(("Merge", "Release")):
        errs.append("message: forbidden content (WIP/merge/release/AI mention)")
    if len(lines) > 1:
        if lines[1] != "":
            errs.append("body: needs a blank line after the header")
        errs += [f"body: line {i + 1} longer than 72 chars" for i, l in enumerate(lines) if i and len(l) > 72]
    has_footer = any(l.startswith(BREAKING) and len(l) > len(BREAKING) for l in lines[1:])
    if bool(bang) != has_footer:
        errs.append("breaking: `!` and `BREAKING CHANGE:` footer must appear together")
    if typ == "revert" and not re.search(r"^This reverts commit [0-9a-f]{7,40}\.$", msg, re.M):
        errs.append("revert: body needs `This reverts commit <sha>.`")
    return errs


def normalize(msg: str) -> str:
    """Light rule-based cleanup of an existing message. Result may still be invalid."""
    lines = [l.rstrip() for l in msg.strip().split("\n") if not re.match(r"(?i)signed-off-by:", l)]
    h = re.sub(r"\s*\(#\d+\)$", "", lines[0]).rstrip(".")
    m = re.match(r"^(\w+)(?:\(([^)]*)\))?(!)?:\s*(.*)$", h)
    if m:
        typ, scope, bang, sub = m.groups()
        typ = ALIASES.get(typ.lower(), typ.lower())
        scope = f"({re.sub(r'[^a-z0-9]+', '-', scope.lower()).strip('-')})" if scope else ""
        scope = "" if scope == "()" else scope
        h = f"{typ}{scope}{bang or ''}: {sub[:1].lower() + sub[1:]}"
    return "\n".join([h] + lines[1:]).rstrip("\n")
