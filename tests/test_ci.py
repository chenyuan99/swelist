"""Regression checks for the locked Python installs in the CI workflow."""

import shlex
from pathlib import Path


def test_ci_installs_only_hashed_wheels():
    workflow = Path(__file__).parents[1] / ".github/workflows/ci.yml"
    commands = [shlex.split(line) for line in workflow.read_text().splitlines() if "pip install" in line]
    assert commands
    for command in commands:
        assert "--require-hashes" in command
        assert command[command.index("--only-binary") + 1] == ":all:"
    local = next(command for command in commands if "$RUNNER_TEMP/wheel.txt" in command)
    assert "--no-index" in local
    assert "--no-deps" in local
