from nib.compress import compress


def f(path, body="@@ -1 +1 @@\n-a\n+b\n c"):
    return f"diff --git a/{path} b/{path}\nindex 1..2 100644\n--- a/{path}\n+++ b/{path}\n{body}\n"


def test_ignores_lockfiles_and_generated():
    out, paths = compress(f("pnpm-lock.yaml") + f("dist/x.js") + f("a.snap") + f("src/a.ts"))
    assert paths == ["src/a.ts"] and "pnpm-lock" not in out


def test_context_lines_dropped():
    out, _ = compress(f("src/a.ts"))
    assert "\n c" not in out and "+b" in out and "(+1 -1)" in out


def test_rename_delete_binary():
    d = ("diff --git a/o.ts b/n.ts\nsimilarity index 100%\nrename from o.ts\nrename to n.ts\n"
         "diff --git a/d.ts b/d.ts\ndeleted file mode 100644\n--- a/d.ts\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n"
         "diff --git a/i.bin b/i.bin\nBinary files differ\n")
    out, paths = compress(d)
    assert "renamed: o.ts -> n.ts" in out and "deleted: d.ts" in out and "i.bin" not in paths


def test_budget_truncates():
    big = f("src/a.ts", "@@ -1 +1 @@\n" + "\n".join(f"+line {i}" for i in range(5000)))
    out, _ = compress(big + f("src/b.ts"), budget_tokens=500)
    assert len(out) < 500 * 3 + 100 and "[truncated]" in out and "src/b.ts" in out


def test_empty():
    assert compress(f("yarn.lock"))[0] == ""
