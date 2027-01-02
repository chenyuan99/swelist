"""Offline, synthetic CLI tests. Real RenderCV is exercised in the 3.12 CI lane."""

import hashlib
import json
import sqlite3
import subprocess
from importlib.util import find_spec
from pathlib import Path

import pytest
from typer.testing import CliRunner

from swelist import resume_render
from swelist.main import app

FIXTURES = Path(__file__).parent / "fixtures" / "rendercv"
real = pytest.mark.skipif(find_spec("rendercv") is None, reason="requires the resume extra")
APPLICATION = "Example — Developer"
COMPANY = ["--company", "Café Labs"]
WHEN = ["--date", "2024-02-29"]


@pytest.fixture
def cli(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    def invoke(*args, fail=False, group="resume"):
        result = runner.invoke(app, [group, *map(str, args), "--db", "tracker.db"])
        assert result.exit_code == int(fail), (result.exception, result.output)
        return result.output

    return invoke


def test_legacy_tracker_repeat_init_and_downgrade(cli):
    cli("init", group="tracker")
    cli("add", APPLICATION, "--notes", "Keep this", group="tracker")
    with sqlite3.connect("tracker.db") as conn:
        conn.execute("ALTER TABLE applications ADD COLUMN extra TEXT DEFAULT 'custom'")
        conn.execute("PRAGMA user_version = 17")
        before = conn.execute("SELECT * FROM applications").fetchall()
    cli("init", "--output", "new.yml")
    cli("init")
    assert "cv:" in Path("new.yml").read_text()
    cli("init", "--output", "new.yml", fail=True)
    Path("old.md").write_bytes(b"First\r\n")
    cli("save", "v1", "old.md")
    cli("link", "v1", APPLICATION, *COMPANY)
    assert not cli("history", "--submissions")
    cli("record", "v1", APPLICATION, "old.md", *COMPANY, *WHEN)
    with sqlite3.connect("tracker.db") as conn:
        assert before == conn.execute("SELECT * FROM applications").fetchall()
        assert conn.execute("PRAGMA user_version").fetchone() == (17,)
        assert not conn.execute("PRAGMA foreign_key_check").fetchall()
    # Original tracker commands still operate on the same database.
    cli("update", APPLICATION, "--status", "Done", group="tracker")
    assert json.loads(cli("get", APPLICATION, group="tracker"))["status"] == "Done"
    assert "Keep this" in cli("export", group="tracker")
    assert "old.md" in cli("history", "--submissions")


@pytest.mark.parametrize(
    "ext,content", [("txt", b"one\r\n"), ("md", b"two"), ("pdf", b"%PDF-1.7\xff"), ("docx", b"PK\x03\x04")]
)
def test_exact_snapshots_no_conversion_or_clobber(cli, ext, content):
    source = Path("original." + ext)
    copy = Path("copy." + ext)
    source.write_bytes(content)
    cli("import", "original", source)
    source.write_bytes(b"modified")
    cli("save", "original", source, fail=True)
    cli("save", "next", source)
    assert (
        "modified" in cli("diff", "original", "next")
        if ext in ("txt", "md")
        else (hashlib.sha256(content).hexdigest() in cli("diff", "original", "next"))
    )
    cli("restore", "original", source, fail=True)
    assert source.read_bytes() == b"modified"
    copy.symlink_to(source)
    cli("export", "original", copy, fail=True)
    cli("save", "link", copy, fail=True)
    copy.unlink()
    cli("export", "original", copy)
    assert copy.read_bytes() == content
    cli("render", "original", "new.pdf", fail=True)
    cli("restore", "original", "fake.yml", fail=True)
    assert not Path("new.pdf").exists()
    assert not Path("fake.yml").exists()
    assert [json.loads(line)["version"] for line in cli("list").splitlines()] == ["next", "original"]


def test_submission_requires_matching_version_file_date_and_application(cli):
    file = Path("draft.txt")
    file.write_bytes(b"original")
    cli("save", "A", file)
    cli("link", "A", APPLICATION, *COMPANY, fail=True)
    cli("add", APPLICATION, group="tracker")
    cli("link", "B", APPLICATION, *COMPANY, fail=True)
    cli("link", "A", APPLICATION, *COMPANY)
    cli("artifact", 1, "no.txt", fail=True)
    for invalid in ["2023-02-29", "2024-2-9", "20240229", "9999-01-01"]:
        cli("record", "A", APPLICATION, file, *COMPANY, "--date", invalid, fail=True)
    cli("record", "A", APPLICATION, file, "--company", " ", *WHEN, fail=True)
    file.write_bytes(b"changed")
    cli("record", "A", APPLICATION, file, *COMPANY, *WHEN, fail=True)
    assert not cli("history", "--submissions")
    cli("save", "B", file)
    cli("record", "B", APPLICATION, file, *COMPANY, *WHEN)
    file.unlink()
    assert not cli("history", "--company", "Labs")
    assert not cli("history", "--application", "Other")
    assert json.loads(cli("history", "--version", "A"))["kind"] == "link"
    event = json.loads(cli("history", "--company", "CAFÉ LABS", "--submissions"))
    assert (event["kind"], event["version"], event["submitted_on"]) == ("submission", "B", WHEN[-1])
    assert event["filename"] == "draft.txt"
    assert event["application"] == APPLICATION
    cli("artifact", event["id"], "actual.txt")
    assert Path("actual.txt").read_bytes() == b"changed"
    with sqlite3.connect("tracker.db") as conn:
        conn.execute("UPDATE resume_versions SET source=x'01' WHERE version='B'")
    cli("artifact", event["id"], "bad.txt", fail=True)
    cli("restore", "B", "bad.txt", fail=True)
    assert not Path("bad.txt").exists()


def test_missing_or_wrong_renderer_does_not_save(cli, monkeypatch):
    monkeypatch.setattr(resume_render.metadata, "version", lambda _: "2.7")
    assert "swelist[resume]" in cli("save", "bad", FIXTURES / "simple.yaml", fail=True)
    assert not cli("list")


def test_reject_oversized_unknown_empty_and_non_utf8(cli):
    for filename, data in [("big.yml", b"x" * (256 * 1024 + 1)), ("bad.txt", b"\xff"), ("empty.pdf", b""), ("file.py", b"x")]:
        Path(filename).write_bytes(data)
        cli("import", "bad", filename, fail=True)
    assert not cli("list")


@real
@pytest.mark.parametrize(
    "yaml",
    [
        "cv: {photo: 'https://example.com/p.png'}",
        "cv: {photo: ../file}",
        "cv: {name: Test}\ndesign: {theme: custom}",
        "cv: {name: Test}\nsettings: {render_command: {pdf_path: [wrong]}}",
        "cv: {name: Test}\nsettings: {render_command: {design: /etc/hosts}}",
        "cv: {name: Test}\nsettings: {render_command: {dont_generate_pdf: wrong}}",
        "cv: {name: '#read(\"test\")'}",
        'cv: {name: "\\u0023import test"}',
        "cv: {name: '![test](image.png)'}",
        "cv: {name: '[url](file:///test)'}",
        "cv: {name: Test}\nsettings: {render_command: {locale: ../locale.yml}}",
        "cv: {name: Test}\nsettings: {render_command: {watch: true}}",
        "cv: &x {name: *x}",
        "cv: !!python/object:object {}",
        "cv: {name: x, name: y}",
        "cv: {name: test}\n---\ncv: {name: other}",
        "cv: " + "[" * 40 + "]" * 40,
        "cv: {name: " + "A" * 8200 + "}",
    ],
)
def test_reject_before_renderer(cli, monkeypatch, yaml):
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("unsafe input reached renderer"))
    Path("unsafe.yml").write_text(yaml)
    cli("import", "unsafe", "unsafe.yml", fail=True)
    assert not cli("list")


@real
def test_renderer_isolation_timeout_and_incomplete_output(cli, monkeypatch):
    calls = []
    monkeypatch.setenv("UNRELATED_SECRET", "hidden")

    def simulate(argv, cwd, env, **kwargs):
        assert "-I" in argv
        assert argv[-1] == "--quiet"
        assert "UNRELATED_SECRET" not in env
        assert Path(env["HOME"]) == cwd
        assert (cwd / "input.yaml").read_bytes() == (FIXTURES / "simple.yaml").read_bytes()
        assert list(cwd.rglob("version_check.json"))
        assert list(cwd.rglob("fontawesome/0.6.0/lib.typ"))
        calls.append(cwd)
        if len(calls) == 1:
            raise subprocess.TimeoutExpired(argv, 30)
        (cwd / "result.pdf").write_bytes(b"%PDF-fake")
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(subprocess, "run", simulate)
    for _ in range(2):
        cli("save", "test", FIXTURES / "simple.yaml", fail=True)
    assert len(set(calls)) == 2
    assert not any(folder.exists() for folder in calls)
    assert not cli("list")


@real
def test_real_validation_and_simple_render(cli):
    for name in ["invalid-schema.yaml", "invalid-yaml.yaml"]:
        error = cli("import", "invalid", FIXTURES / name, fail=True)
        assert "Alex Example" not in error
        assert "broken" not in error
    Path("schema.yml").write_text("cv: {name: Example, email: invalid-email}")
    assert "schema" in cli("save", "invalid", "schema.yml", fail=True)
    assert not cli("list")
    cli("import", "basic", FIXTURES / "simple.yaml")
    cli("render", "basic", "basic.pdf")
    assert Path("basic.pdf").read_bytes().startswith(b"%PDF-")


@real
def test_rich_round_trip_and_archived_pdf(cli):
    source = (FIXTURES / "rich.yml").read_bytes()
    cli("import", "base", FIXTURES / "rich.yml")
    cli("restore", "base", "edit.yaml")
    assert Path("edit.yaml").read_bytes() == source
    edited = source.replace(b"Alex Example", b"Jordan Example")
    Path("edit.yaml").write_bytes(edited)
    cli("save", "edited", "edit.yaml")
    assert "+  name: Jordan Example" in cli("diff", "base", "edited")
    for version, expected in [("base", source), ("edited", edited)]:
        cli("export", version, version + ".yml")
        assert Path(version + ".yml").read_bytes() == expected
        cli("render", version, version + ".pdf")
    pdf = Path("edited.pdf")
    submitted = pdf.read_bytes()
    cli("add", APPLICATION, group="tracker")
    cli("record", "base", APPLICATION, pdf, *COMPANY, *WHEN, fail=True)
    cli("record", "edited", APPLICATION, pdf, *COMPANY, *WHEN)
    pdf.unlink()
    cli("artifact", 1, "submitted.pdf")
    assert Path("submitted.pdf").read_bytes() == submitted
    assert json.loads(cli("history"))["sha256"] == hashlib.sha256(submitted).hexdigest()
    reader = pytest.importorskip("pypdf").PdfReader("submitted.pdf")
    assert len(reader.pages) == 1
    text = reader.pages[0].extract_text()
    for part in ("Jordan Example", "Example Systems", "Now", "Data Studio", "Zürich", "Jan 2026"):
        assert part in text


@real
def test_custom_outputs_preserved_but_never_passed_to_renderer(cli, tmp_path, monkeypatch):
    from ruamel.yaml import YAML

    source = (FIXTURES / "rich.yml").read_bytes()
    outside = tmp_path / "forbidden"
    options = f"""  render_command:
    # These directives are for a different local workflow.
    output_folder: '{outside}'
    pdf_path: '{outside}/override.pdf'
    typst_path: ../unused.typ
    markdown_path: 'C:\\example\\notes.md'
    html_path: 'OUTPUT_FOLDER/site.html'
    png_path: 'preview.png'
    design:
    locale:
    dont_generate_pdf: true
    dont_generate_typst: true
    dont_generate_png: false
    dont_generate_html: false
    dont_generate_markdown: false
"""
    original = source + options.encode()
    Path("custom.yml").write_bytes(original)
    run = subprocess.run
    calls = []

    def inspect(argv, cwd, **kwargs):
        yaml = YAML(typ="safe", pure=True)
        staged = yaml.load(cwd / "input.yaml")
        assert staged == yaml.load(source)
        assert list(staged["cv"]["sections"]) == list(yaml.load(source)["cv"]["sections"])
        assert str(outside) not in " ".join(argv)
        calls.append(cwd)
        return run(argv, cwd=cwd, **kwargs)

    monkeypatch.setattr(subprocess, "run", inspect)
    cli("import", "custom", "custom.yml")
    cli("export", "custom", "original.yaml")
    cli("render", "custom", "selected.pdf")
    assert len(calls) == 2
    assert Path("selected.pdf").read_bytes().startswith(b"%PDF-")
    assert not outside.exists()
    assert Path("original.yaml").read_bytes() == original
