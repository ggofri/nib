"""Re-render the prompts of a built dataset with the token-budgeted compressor (no re-mining needed).

usage: uv run --with tokenizers --with huggingface_hub python scripts/recompress.py IN_DIR OUT_DIR [BUDGET]
Completions are cut to the header line. Reads IN_DIR/{train,test}.jsonl; the stored diffs use the old char-budget format, which parse_compressed understands.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from huggingface_hub import hf_hub_download  # noqa: E402
from tokenizers import Tokenizer  # noqa: E402

from nib.compress import BUDGET_TOKENS, parse_compressed, render  # noqa: E402
from nib.prompt import make_prompt  # noqa: E402


def recompress(in_dir: str, out_dir: str, budget: int = BUDGET_TOKENS) -> dict:
    tok = Tokenizer.from_file(hf_hub_download("Qwen/Qwen2.5-Coder-0.5B-Instruct", "tokenizer.json"))
    count = lambda t: len(tok.encode(t).ids)  # same vocab as llama.cpp's tokenize on the GGUF
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    stats = {}
    for name in ("train", "test"):
        kept = dropped = 0
        with open(Path(in_dir) / f"{name}.jsonl") as src, open(Path(out_dir) / f"{name}.jsonl", "w") as dst:
            for line in src:
                r = json.loads(line)
                old = r["prompt"].split("\n\n", 1)[1]
                diff = render(*parse_compressed(old), budget, count)
                if not diff:
                    dropped += 1
                    continue
                r["prompt"] = make_prompt(diff)
                r["completion"] = r["completion"].split("\n")[0]  # v1 emits the header only: ~6x fewer tokens to generate
                dst.write(json.dumps(r) + "\n")
                kept += 1
        stats[name] = (kept, dropped)
    return stats


if __name__ == "__main__":
    a = sys.argv
    print(recompress(a[1], a[2], *(int(x) for x in a[3:])))
