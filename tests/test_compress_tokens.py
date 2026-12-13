from nib.compress import compress, parse_compressed, render


def f(path, body):
    return f"diff --git a/{path} b/{path}\nindex 1..2 100644\n--- a/{path}\n+++ b/{path}\n{body}\n"


def words(t):  # stand-in tokenizer
    return len(t.split()) or 1


def test_hunk_header_keeps_only_context():
    out, _ = compress(f("a.py", "@@ -10,3 +10,4 @@ def foo():\n+x"))
    assert "@@ def foo():" in out and "-10,3" not in out


def test_token_budget_is_respected_and_every_file_listed():
    big = lambda p: f(p, "@@ -1 +1 @@\n" + "\n".join(f"+line number {i}" for i in range(500)))
    out, paths = compress(big("a.py") + big("b.py") + big("c.py"), budget_tokens=60, count=words)
    assert words(out) <= 60 + 3 * 5  # header lines are always kept
    assert all(p in out for p in paths)


def test_many_files_collapse():
    d = "".join(f(f"f{i}.py", "@@ -1 +1 @@\n+x") for i in range(40))
    out, _ = compress(d, budget_tokens=40, count=words)
    assert "more files" in out and words(out) < 80


def test_long_lines_are_cut():
    out, _ = compress(f("a.py", "@@ -1 +1 @@\n+" + "x" * 5000))
    assert len(out) < 400


def test_parse_compressed_roundtrip():
    d = f("a.py", "@@ -1 +1 @@ ctx\n-a\n+b") + "diff --git a/o b/n\nsimilarity index 100%\nrename from o\nrename to n\n"
    legacy_like = "renamed: o -> n\n--- a.py (+1 -1)\n@@ -1 +1 @@ ctx\n-a\n+b\n[truncated]"
    s, b = parse_compressed(legacy_like)
    assert s == ["renamed: o -> n"] and b[0][0] == "a.py" and b[0][3] == ["@@ -1 +1 @@ ctx", "-a", "+b"]
    assert render(s, b) == compress(d)[0]


def test_summaries_are_capped():
    d = "".join(f"diff --git a/o{i} b/n{i}\nsimilarity index 100%\nrename from o{i}\nrename to n{i}\n" for i in range(200))
    out, _ = compress(d, budget_tokens=40, count=words)
    assert "more renamed/deleted" in out and words(out) < 60


def test_code_mentioning_binary_markers_is_kept():
    out, paths = compress(f("a.py", '@@ -0,0 +1 @@\n+if "Binary files" in chunk or "GIT binary patch" in chunk:'))
    assert paths == ["a.py"] and out
