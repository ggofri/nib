import json

from nib.prompt import make_prompt
from scripts.build_dataset import _vague, build


def row(repo, sha, h, split="train", conv=True, msg="Fix: handle the empty diff (#1)"):
    return {"repo": repo, "license": "MIT", "sha": sha, "diff": "--- a.py (+1 -0)\n+x = 1", "diff_hash": h,
            "split": split, "conventional": conv, "message": msg}


def test_build(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    (d / "a.jsonl").write_text("".join(json.dumps(r) + "\n" for r in [
        row("a", "1", "h1"), row("a", "2", "h2"), row("a", "3", "h3"),
        row("a", "4", "h4", conv=False),
        row("a", "5", "h5", split="test"), row("a", "6", "h1", split="test"),  # h1 leaks from train
    ]))
    (d / "b.jsonl").write_text(json.dumps(row("b", "7", "h2")) + "\n")  # cross-repo duplicate
    assert build(str(d), str(tmp_path / "o"), cap=2, test_n=10) == {"train": 2, "test": 1, "unseen": 0}
    t = [json.loads(l) for l in (tmp_path / "o" / "train.jsonl").open()]
    assert all(r["completion"] == "fix: handle the empty diff" for r in t)


def test_history_unseen_and_balance(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    rows = [row("a", str(i), f"h{i}", msg="fix: handle the edge (#7)") for i in range(40)]
    rows += [row("a", "x1", "hx", msg="perf: cache the parsed diff"), row("a", "x2", "hy", split="test", msg="feat: add the test flag")]
    for i, r in enumerate(rows):
        r["date"] = f"2026-01-01T00:{i:02}"
    (d / "a.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (d / "n.jsonl").write_text(json.dumps(row("new/repo", "n", "hn")) + "\n")
    sizes = build(str(d), str(tmp_path / "o"), train_n=10, unseen=("new/repo",))
    assert sizes["unseen"] == 1
    train = [json.loads(l) for l in (tmp_path / "o" / "train.jsonl").open()]
    assert "perf: cache the parsed diff" in [r["completion"] for r in train] and len(train) <= 11  # the rare type survives
    test = json.loads((tmp_path / "o" / "test.jsonl").read_text())
    assert test["prompt"].startswith("Recent commits:\nfix: handle the edge\n") and "perf: cache the parsed diff\nDiff:\n--- a.py" in test["prompt"]


def test_vague_labels_and_refs_are_removed():
    assert _vague("fix: update sample") and _vague("chore: changelog for #2380") and _vague("chore: publish release notes")
    assert not _vague("fix: keep UTF-8 names intact")
    assert make_prompt("d", ["feat: add x (TRS-12) (#3)", "fix: read UTF-8 files"]) == "Recent commits:\nfeat: add x\nfix: read UTF-8 files\nDiff:\nd"
