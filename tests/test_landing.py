"""Check the static quick start against the CLI without running user commands."""

import re
import shlex
from html import unescape
from pathlib import Path

import pytest
from typer.main import get_command

from swelist.main import app


PAGE = (Path(__file__).parents[1] / "docs/index.html").read_text(encoding="utf-8")
COMMANDS = re.findall(r'<div class="command"><code>([^<]+)</code>', PAGE)


def test_landing_page_links_and_examples():
    targets = set(re.findall(r'id="([^"]+)"', PAGE))
    assert set(re.findall(r'href="#([^"]+)"', PAGE)) <= targets
    assert "swelist run --role newgrad" in COMMANDS
    assert any("swelist run --role internship" in line for line in COMMANDS)
    assert "swelist save --help" in COMMANDS
    assert any(line.startswith("swelist jobgpt ") for line in COMMANDS)


@pytest.mark.parametrize("example", COMMANDS)
def test_copyable_command_parses(example):
    program, *args = shlex.split(unescape(example))
    if program == "pip":
        assert args in (["install", "swelist"], ["install", "swelist[ai]"])
        return

    assert program == "swelist"
    command = get_command(app)
    while hasattr(command, "commands"):
        command = command.commands[args.pop(0)]

    if args == ["--help"]:
        return
    # Parse options and required arguments without running the subcommand.
    with command.make_context(command.name, args) as context:
        assert not context.args


def test_brand_assets_are_served_and_match_their_sources():
    root = Path(__file__).parents[1]
    for name in ("owlffer.svg", "favicon.ico", "favicon-16.png", "favicon-32.png",
                 "apple-touch-icon.png", "social-preview.png"):
        assert f"{name}\"" in PAGE
        assert (root / "docs" / name).read_bytes() == (root / "assets/brand" / name).read_bytes()
    assert all(' alt="' in tag for tag in re.findall(r"<img [^>]+>", PAGE))
