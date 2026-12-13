"""nib: write a Conventional Commit header for the staged diff, locally.

usage: nib [--model PATH] [--commit]   (model: $NIB_MODEL or ~/.cache/nib/nib-q4_0.gguf)
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

from nib.compress import compress
from nib.grammar import HEADER_GBNF
from nib.prompt import HISTORY_N, SYSTEM, make_prompt


def generate(diff: str, model: str, history: list[str] = ()) -> str:
    from llama_cpp import Llama, LlamaGrammar  # optional dependency: uv sync --extra run

    # 10 threads beat 12 and 8 on a 2P+8E laptop CPU; prompt tokens are the latency
    llm = Llama(model_path=model, n_ctx=1024, n_threads=10, verbose=False)
    text, _ = compress(diff, count=lambda t: len(llm.tokenize(t.encode(), add_bos=False)))
    if not text:
        sys.exit("nib: nothing to describe (only lockfiles/generated files staged?)")
    out = llm.create_chat_completion(
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": make_prompt(text, history)}],
        max_tokens=48, temperature=0, grammar=LlamaGrammar.from_string(HEADER_GBNF),
    )
    return out["choices"][0]["message"]["content"].strip().split("\n")[0]


def main() -> None:
    ap = argparse.ArgumentParser(prog="nib")
    ap.add_argument("--model", default=os.environ.get("NIB_MODEL", str(Path.home() / ".cache/nib/nib-q4_0.gguf")))
    ap.add_argument("--commit", action="store_true", help="open the editor with the message prefilled")
    a = ap.parse_args()
    diff = subprocess.run(["git", "diff", "--staged", "-U0"], capture_output=True, text=True, check=True).stdout
    if not diff:
        sys.exit("nib: nothing staged")
    # fails harmlessly (empty) in a repo with no commits yet
    log = subprocess.run(["git", "log", f"-{HISTORY_N}", "--no-merges", "--format=%s"], capture_output=True, text=True)
    msg = generate(diff, a.model, log.stdout.splitlines()[::-1])
    print(msg)
    if a.commit:
        subprocess.run(["git", "commit", "-e", "-m", msg], check=True)


if __name__ == "__main__":
    main()
