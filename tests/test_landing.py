"""Check the static quick start against the CLI without running user commands."""

import hashlib
import re
import shlex
from html import unescape
from pathlib import Path

import pytest
from typer.main import get_command

from swelist.main import app

ROOT = Path(__file__).parents[1]
PAGE = (ROOT / "docs/index.html").read_text(encoding="utf-8")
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
        assert args in (["install", "swelist"], ["install", "swelist[ai]"], ["install", "swelist[resume]"])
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
    for name in (
        "owlffer.svg",
        "favicon.ico",
        "favicon-16.png",
        "favicon-32.png",
        "apple-touch-icon.png",
        "social-preview.png",
    ):
        assert f'{name}"' in PAGE
        assert (ROOT / "docs" / name).read_bytes() == (ROOT / "assets/brand" / name).read_bytes()
    assert all(' alt="' in tag for tag in re.findall(r"<img [^>]+>", PAGE))


@pytest.mark.parametrize("asset", ["site.css", "commands.js", "forward.js"])
def test_landing_assets_change_url_when_contents_change(asset):
    # A returning visitor can have a newer HTML page than the cached demo styles and script.
    version = hashlib.sha256((ROOT / "docs" / asset).read_bytes()).hexdigest()[:12]
    assert f'"./{asset}?v={version}"' in PAGE


def test_demo_player_and_fallback_use_the_approved_video():
    assert 'href="#demo"' in PAGE
    (player,) = re.findall(r"<video\b[^>]*>", PAGE)
    for attribute in ("controls", "playsinline", 'preload="none"'):
        assert attribute in player
    assert "autoplay" not in player
    assert 'src="./demo/which-resume.mp4"' in player
    assert 'href="./demo/which-resume.mp4"' in PAGE
    video = ROOT / "docs/demo/which-resume.mp4"
    assert hashlib.sha256(video.read_bytes()).hexdigest() == "fbdb40de62bbe3e822ed0a642ebfb56fd20d20cf038322bb807311d3fb71ce43"


def test_demo_has_english_captions():
    (track,) = re.findall(r"<track\b[^>]*>", PAGE)
    assert 'kind="captions"' in track
    assert 'srclang="en"' in track
    assert 'label="English"' in track
    assert 'src="./demo/which-resume.en.vtt"' in track
    captions = (ROOT / "docs/demo/which-resume.en.vtt").read_text(encoding="utf-8")
    assert captions.startswith("WEBVTT\n\n")
    assert captions.count(" --> ") == 22


def test_readme_links_to_demo_and_reuses_poster():
    assert 'poster="./demo/which-resume.jpg"' in PAGE
    assert (ROOT / "docs/demo/which-resume.jpg").is_file()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert readme.count("](https://www.offerplus.io/swelist#demo)") == 2
    assert "(https://yuanchen.io/swelist/demo/which-resume.jpg)" in readme
