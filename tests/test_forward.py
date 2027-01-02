"""Exercise the static Pages redirect without a browser, network or credentials."""

import json
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

import pytest

ROOT = Path(__file__).parents[1]
TARGET = "https://www.offerplus.io/swelist"
SOURCE = "https://yuanchen.io/swelist"
SECTIONS = "top sections demo demo-title run offerplus apply tracker profile skills resume jobgpt"


def forward(url):
    parsed = urlsplit(url)
    location = dict(
        origin=f"{parsed.scheme}://{parsed.netloc}", pathname=parsed.path, hash="#" + parsed.fragment, search=parsed.query
    )
    return subprocess.check_output(
        [
            "node",
            "-e",
            """
        globalThis.location = JSON.parse(process.argv[1]);
        location.replace = href => process.stdout.write(href);
        require('./docs/forward.js');
        """,
            json.dumps(location),
        ],
        cwd=ROOT,
        text=True,
    )


@pytest.mark.parametrize("section", SECTIONS.split())
def test_preserve_known_sections_only(section):
    assert forward(f"{SOURCE}/?ref=readme&code=discard#{section}") == f"{TARGET}?ref=readme#{section}"


def test_fixed_target_and_scope():
    assert forward(SOURCE + "?next=//invalid.test#access_token=discard") == TARGET
    assert forward(SOURCE + "/index.html?utm_source=github&utm_medium=referral") == (
        TARGET + "?utm_source=github&utm_medium=referral"
    )
    assert forward(SOURCE + "?ref=github&ref=readme&utm_campaign=unknown#demo?code=discard") == TARGET
    assert not forward(TARGET)
    assert not forward(SOURCE + "/demo/which-resume.mp4")
    assert not forward(SOURCE + "-other")


def test_fallback_and_transcript():
    page = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    fallback = f'<p class="move"><a href="{TARGET}">Open the guide on OfferPlus</a></p>'
    assert fallback in page.split("<!-- Pages only -->")[1].split("<!-- End Pages only -->")[0]
    assert page.index(fallback) < page.index("<header>")
    assert '<meta name="referrer" content="no-referrer">' in page
    assert 'href="./demo/transcript.txt"' in page
    transcript = (ROOT / "docs/demo/transcript.txt").read_text(encoding="utf-8")
    captions = (ROOT / "docs/demo/which-resume.en.vtt").read_text(encoding="utf-8")
    for cue in captions.strip().split("\n\n")[1:]:
        assert " ".join(cue.splitlines()[2:]) in transcript
