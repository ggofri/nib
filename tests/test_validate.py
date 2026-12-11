import pytest
from nib.validate import normalize, validate

OK = [
    "feat: add parser",
    "fix(next): handle empty config",
    "feat(ai-sdk)!: drop v1 api\n\nWhy.\n\nBREAKING CHANGE: v1 removed",
    "revert: feat: add parser\n\nThis reverts commit abc1234.",
    "chore: bump deps\n\nLonger explanation of why.",
]
BAD = [
    "Add parser",
    "feature: add parser",
    "feat: Add parser",
    "feat: add parser.",
    "feat(Core): x",
    "feat: " + "x" * 70,
    "feat: add parser\nno blank line",
    "feat: add parser \U0001f680",
    "feat!: drop api",
    "feat: drop api\n\nBREAKING CHANGE: x",
    "revert: feat: add parser",
    "wip: stuff",
    "fix: tweak\n\nCo-Authored-By: Claude <x@y>",
]


@pytest.mark.parametrize("m", OK)
def test_valid(m):
    assert validate(m) == []


@pytest.mark.parametrize("m", BAD)
def test_invalid(m):
    assert validate(m)


def test_normalize():
    assert normalize("Feature(Next Js): Add thing. (#123)\n\nSigned-off-by: a") == "feat(next-js): add thing"
    assert validate(normalize("Fix: Crash on empty input (#9)")) == []
