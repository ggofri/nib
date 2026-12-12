import json

from scripts.build_dataset import build


def row(repo, sha, h, split="train", conv=True, msg="Fix: a (#1)"):
    return {"repo": repo, "license": "MIT", "sha": sha, "diff": "d", "diff_hash": h,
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
    assert build(str(d), str(tmp_path / "o"), cap=2, test_n=10) == (2, 1)
    t = [json.loads(l) for l in (tmp_path / "o" / "train.jsonl").open()]
    assert all(r["completion"] == "fix: a" for r in t)
