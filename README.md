# nib

**I trained a small local model to write my commit messages. It nearly caught up with Claude Haiku, and I still would not ship it.**

nib is a 0.5B model that writes a [Conventional Commits](https://www.conventionalcommits.org/) header from the staged diff, on a laptop CPU, with no network. This repo is the whole experiment: data mining, training, evaluation, and the decision.

![Monthly cost: Sonnet about $10, Haiku $0.50 to $1.40, nib zero API cost plus upkeep](docs/img/cost.svg)

**[Read the case, with videos, at ggofri.com/nib](https://ggofri.com/nib).**

## The story

1. **The problem.** My commit messages were written by Sonnet: about $10 a month for 1,033 commits across 20 repositories.
2. **The idea.** A task this narrow should fit in a small model that runs for free on my machine.
3. **The work.** 60,000 real commits from 63 public repositories, four training runs on Kaggle's free GPUs.
4. **The twist.** While building it I also trimmed my workflow. A leaner Haiku command cut the bill by about 90%.
5. **The decision.** nib got close, but what was left to save was about a dollar a month.

The lesson I keep: **optimize the workflow before you train a model.**

## Results

![Blind reads out of 23: nib v4 22, Haiku 23](docs/img/blind.svg)

| Type accuracy (1,000 commits each) | nib v4 | Claude Haiku |
|---|---|---|
| Repositories seen in training | 74.7% | 67.5% short diff, 75.2% long diff |
| Repositories never seen | **63.2%** | 57.7% |
| Exact scope, never seen | 21.7% | **35.7%** |
| Median latency | 2.5 s on a laptop CPU | 1.1 s through `claude -p` |

What these numbers do **not** show:

- That both models are equal. Round 3 is 23 diffs and one reader, and I had seen Haiku's answers before.
- That the leaner Haiku command writes as well as Sonnet. I never measured that.
- That nib is ready for new repositories: it often misses the scope.

## How it works

```mermaid
flowchart LR
  A[public repos] --> B[mine.py] --> C[build_dataset.py<br/>60k examples] --> D[Kaggle<br/>full fine-tune] --> E[quantize.py<br/>Q4_0, 336 MB] --> F[nib CLI]
  G[git diff --staged] --> H[compress<br/>~200 tokens] --> F
  I[last 5 commit headers] --> F
  F --> J[grammar<br/>constrained header]
```

- **Base:** Qwen2.5-Coder-0.5B-Instruct.
- **Small input on purpose:** on CPU, reading the prompt is the latency, so the diff is compressed to about 200 tokens.
- **Grammar:** a GBNF grammar forces the header shape. It does not check the 72-character limit; the validator does.
- **Evaluation:** a time-split test set, five repositories held out entirely, and blind reads.

## Run it

The weights are not published, so you train them first.

```bash
uv sync --extra run

# 1. data
uv run python scripts/mine.py data/mined /tmp/clones owner/repo another/repo
uv run --with tokenizers --with huggingface_hub python scripts/build_dataset.py data/mined data/v4

# 2. train: upload data/v4 to Kaggle, run notebooks/train_kaggle.ipynb with SMOKE = False

# 3. quantize, then use it in any git repo
uv run --extra run python scripts/quantize.py nib-f16.gguf ~/.cache/nib/nib-q4_0.gguf
git add -p
uv run --extra run nib            # print the header
uv run --extra run nib --commit   # open the editor with it prefilled

# evaluate and test
uv run --extra run python scripts/baseline.py ~/.cache/nib/nib-q4_0.gguf data/v4/test.jsonl --grammar --ft
python3 scripts/eval_haiku.py data/v4/test.jsonl preds.jsonl 100   # uses your Claude CLI
uv run pytest
```

## What I ended up using

```bash
git diff --staged | MAX_THINKING_TOKENS=0 claude -p "Write the Conventional Commit header for this diff." \
  --model=haiku --tools='' --safe-mode --setting-sources=user --system-prompt='' --no-session-persistence
```

Measured at $0.0005 to $0.0014 per commit.

## Read more

- [The case as a page](https://ggofri.com/nib), with two short videos, and as [slides](https://ggofri.com/nib/deck/index.html).

## Licenses

Code: MIT. Training data comes from public repositories under their own licenses; no mined diffs are redistributed here.
