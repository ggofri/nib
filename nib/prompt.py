"""Single prompt format shared by training, eval and the CLI."""

def make_prompt(diff: str) -> str:
    return f"Write a Conventional Commit message for this diff.\n\n{diff}"


# Training system prompt. Keep identical to the SYSTEM constant in notebooks/train_kaggle.ipynb.
SYSTEM = "You write git commit messages. Reply with ONLY the Conventional Commit message (header, optional body and footer)."
