"""Single prompt format shared by training, eval and the CLI."""

def make_prompt(diff: str) -> str:
    # the instruction lives in SYSTEM: every prompt token costs ~6 ms of CPU prefill
    return diff


# Training system prompt. Keep identical to the SYSTEM constant in notebooks/train_kaggle.ipynb.
SYSTEM = "Write the Conventional Commit message for this diff."
