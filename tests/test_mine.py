import subprocess

from scripts.mine import main, mine_repo


def git(cwd, *a):
    subprocess.run(["git", "-C", str(cwd), "-c", "user.name=h", "-c", "user.email=h@x.io", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *a], check=True, capture_output=True)


def make_repo(tmp_path):
    r = tmp_path / "src"
    r.mkdir()
    git(r, "init", "-q")
    for i, msg in enumerate(["feat: add a", "Fix b (#2)", "v1.0.0", "chore: lock only", "feat: add a again"]):
        (r / ("yarn.lock" if "lock" in msg else f"f{i}.txt")).write_text(f"line {i}\n" if "again" not in msg else "line 0\n")
        git(r, "add", "-A")
        git(r, "commit", "-q", "-m", msg, "--date", f"2026-01-0{i + 1}T00:00:00")
    return r


def test_mine_repo(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.mine.TEST_FRACTION", 0.4)
    rows = mine_repo(str(make_repo(tmp_path) / ".git"), "o/r", "MIT")
    msgs = [r["message"] for r in rows]
    assert msgs == ["feat: add a", "Fix b (#2)", "feat: add a again"]  # release + lock-only dropped
    assert [r["conventional"] for r in rows] == [True, False, True]
    assert rows[-1]["split"] == "test" and rows[0]["split"] == "train"
    assert rows[0]["license"] == "MIT" and rows[0]["paths"] == ["f0.txt"]


def test_main_cleans_clone_and_resumes(tmp_path, monkeypatch):
    src = make_repo(tmp_path)
    monkeypatch.setattr("scripts.mine.license_of", lambda r: "MIT")
    real_run = subprocess.run
    monkeypatch.setattr(
        "scripts.mine.subprocess.run",
        lambda cmd, **kw: real_run(["git", "clone", "-q", "--bare", str(src), cmd[-1]], **kw) if cmd[:2] == ["git", "clone"] else real_run(cmd, **kw),
    )
    main(str(tmp_path / "out"), str(tmp_path / "work"), ["o/r"])
    assert (tmp_path / "out" / "o__r.jsonl").exists()
    assert not (tmp_path / "work" / "o__r").exists()
