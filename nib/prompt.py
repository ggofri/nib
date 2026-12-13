"""Single prompt format shared by training, eval and the CLI."""

HISTORY_N = 5  # recent headers show the repo's types, scopes and style
HISTORY_CHARS = 60  # every prompt token costs ~6 ms of CPU prefill


def make_prompt(diff: str, history: list[str] = ()) -> str:
    """history is oldest first, as subject lines."""
    if not history:
        return diff
    recent = "\n".join(h[:HISTORY_CHARS] for h in history[-HISTORY_N:])
    return f"Recent commits:\n{recent}\nDiff:\n{diff}"


# Training system prompt. Keep identical to the SYSTEM constant in notebooks/train_kaggle.ipynb.
SYSTEM = "Write the Conventional Commit message for this diff."
