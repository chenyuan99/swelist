"""Parse the skill examples without running shell commands or external services."""

import shlex
from pathlib import Path

import pytest
from typer.main import get_command

from swelist.main import app
from swelist.tracker import STATUS_VALUES

ROOT = Path(__file__).parents[1]
SKILL = (ROOT / "skills/swelist/SKILL.md").read_text(encoding="utf-8")
MANAGER = (ROOT / "skills/job-application-manager/SKILL.md").read_text(encoding="utf-8")
FLOW = SKILL.split("## Local résumé versions", 1)[1].split("\n## ", 1)[0]


def examples(markdown):
    for line in markdown.splitlines():
        command = line.strip().removeprefix("submission_id=$(").removesuffix(" |")
        if command.startswith("swelist ") and "[--" not in command and "--help" not in command:
            yield shlex.split(command.replace("$submission_id", "7"), comments=True)[1:]


@pytest.mark.parametrize("args", list(examples(SKILL)) + list(examples(MANAGER)))
def test_skill_commands_parse(args):
    command = get_command(app)
    remaining = list(args)
    while hasattr(command, "commands"):
        command = command.commands[remaining.pop(0)]
    with command.make_context(command.name, remaining) as ctx:
        assert not ctx.args
        if args[:2] in (["tracker", "add"], ["tracker", "update"]):
            assert ctx.params["status"] in STATUS_VALUES


def test_demo_uses_one_database_and_separates_plans_from_submissions():
    commands = list(examples(FLOW))
    for args in commands:
        assert args[args.index("--db") + 1] == "$db"
    actions = [" ".join(args[:2]) for args in commands]
    assert actions.index("tracker add") < actions.index("resume link")
    assert actions.index("resume link") < actions.index("resume record")
    assert actions.index("resume record") < actions.index("resume artifact")
    assert 'swelist resume artifact "$submission_id"' in FLOW


def test_recipe_skill_checks_capabilities_and_privacy():
    recipe = SKILL.split("## Assemble from a private achievement bank", 1)[1].split("\n## ", 1)[0]
    assert "swelist resume bank --help" in recipe
    assert "swelist resume assemble --help" in recipe
    assert "Swelist 0.1.13 or later" in recipe
    assert "version: 0.1.13" in SKILL
    assert "owning entry" in recipe
    assert "stable ID" in recipe
    assert "Evidence is omitted" in recipe
    commands = list(examples(recipe))
    assert ["resume", "bank", "init"] in commands
    assert ["resume", "assemble", "--recipe", "backend"] in commands
    assert ["resume", "assemble", "--recipe", "backend", "--output", "backend.yaml"] in commands
    assert not any(args[:2] in (["resume", "record"], ["tracker", "add"]) for args in commands)
