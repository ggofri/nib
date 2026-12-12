"""Evaluate a GGUF on the test set: header validity, type/scope accuracy, latency.

usage: python scripts/baseline.py MODEL.gguf TEST.jsonl [N=50] [--grammar]
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from llama_cpp import Llama, LlamaGrammar  # noqa: E402

from nib.grammar import HEADER_GBNF  # noqa: E402
from nib.validate import HEADER, validate  # noqa: E402

SYSTEM = "You write git commit messages. Reply with ONLY the one-line Conventional Commit header, nothing else."


def run(model: str, test: str, n: int, use_grammar: bool) -> dict:
    llm = Llama(model_path=model, n_ctx=4096, verbose=False)
    grammar = LlamaGrammar.from_string(HEADER_GBNF) if use_grammar else None
    rows = [json.loads(l) for l in open(test)][:n]
    stats = dict(n=len(rows), valid=0, type_ok=0, scope_ok=0, scope_n=0, secs=0.0)
    for r in rows:
        t0 = time.time()
        out = llm.create_chat_completion(
            messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": r["prompt"]}],
            max_tokens=48, temperature=0, grammar=grammar,
        )["choices"][0]["message"]["content"]
        stats["secs"] += time.time() - t0
        got = out.strip().split("\n")[0].strip("`")
        ref = HEADER.match(r["completion"].split("\n")[0])
        g = HEADER.match(got)
        stats["valid"] += not validate(got)
        stats["type_ok"] += bool(g and ref and g.group(1) == ref.group(1))
        if ref and ref.group(2):
            stats["scope_n"] += 1
            stats["scope_ok"] += bool(g and g.group(2) == ref.group(2))
    stats["sec_per_item"] = round(stats["secs"] / len(rows), 2)
    return stats


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    print(run(a[0], a[1], int(a[2]) if len(a) > 2 else 50, "--grammar" in sys.argv))
