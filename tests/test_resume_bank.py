"""Synthetic offline achievement bank and recipe CLI acceptance tests."""

import copy
import json
import subprocess
from importlib.util import find_spec
from pathlib import Path

import pytest
from typer.testing import CliRunner

from swelist import resume_bank
from swelist.main import app

RUNNER = CliRunner()


def invoke(*args, fail=False):
    result = RUNNER.invoke(app, ["resume", *map(str, args)])
    assert result.exit_code == int(fail), (result.exception, result.output)
    return result.output


@pytest.fixture
def bank(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    invoke("bank", "init")
    return Path("resume-bank.json")


def test_init_preview_selection_and_no_overwrite(bank):
    original = bank.read_bytes()
    invoke("bank", "init", fail=True)
    assert bank.read_bytes() == original
    rows = [json.loads(line) for line in invoke("bank", "list", "--tag", "PYTHON").splitlines()]
    assert [row["id"] for row in rows] == ["api-reliability", "data-validation"]
    assert all("evidence" not in row for row in rows)
    assert not invoke("bank", "list", "--tag", "not-matched")
    assert "data-validation" not in invoke("bank", "list", "--tag", "backend")
    preview = invoke("assemble", "--recipe", "backend")
    invoke("assemble", "--recipe", "backend", "--output", "backend.yaml")
    invoke("assemble", "--recipe", "backend", "--output", "backend.yaml", fail=True)
    assert Path("backend.yaml").read_text() == preview
    assert bank.read_bytes() == original
    sections = json.loads(preview)["cv"]["sections"]
    assert list(sections) == ["experience", "education"]
    assert sections["experience"][0]["highlights"] == [resume_bank.STARTER["entries"][0]["achievements"][0]["text"]]
    assert "evidence" not in preview
    assert "example records" not in preview
    assert sections["education"][0]["degree"] == "BS"
    data = json.loads(invoke("assemble", "--recipe", "data"))
    assert data["cv"]["sections"]["experience"][0]["highlights"] == ["Added data validation for example records."]
    assert list(data["cv"]["sections"]) == ["experience", "projects", "education"]
    assert data["cv"]["sections"]["projects"][0]["highlights"] == ["Created a reproducible report from fictional data."]
    assert not Path("tracker.db").exists()


def test_explicit_order_unicode_and_private_evidence(bank, monkeypatch):
    contents = json.loads(bank.read_text())
    contents["cv"]["social_networks"] = [{"network": "GitHub", "username": "fictional-example"}]
    contents["entries"][0]["achievements"][0]["text"] = "Built café services."
    contents["entries"][0]["achievements"][0]["evidence"] = "PRIVATE_SECRET_TEST_CANARY"
    contents["entries"][0]["achievements"][0]["tags"] += ["Web API"]
    contents["recipes"]["backend"][0]["achievements"] = ["data-validation", "api-reliability"]
    bank.write_text(json.dumps(contents))
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("assembly launched subprocess"))
    output = invoke("assemble", "--recipe", "backend")
    assert json.loads(output)["cv"]["sections"]["experience"][0]["highlights"] == [
        "Added data validation for example records.",
        "Built café services.",
    ]
    assert json.loads(output)["cv"]["social_networks"][0]["network"] == "GitHub"
    assert "PRIVATE_SECRET_TEST_CANARY" not in output
    assert "PRIVATE_SECRET_TEST_CANARY" not in invoke("bank", "list")
    assert json.loads(invoke("bank", "list", "--tag", "web api"))["id"] == "api-reliability"


def _corrupt_recipe(recipe, case):
    if case == "unknown-entry":
        recipe[0]["entry"] = "missing"
    elif case == "duplicate-entry":
        recipe.append(recipe[0])
    elif case == "unknown-achievement":
        recipe[0]["achievements"] = ["missing"]
    elif case == "cross-entry":
        recipe[1]["achievements"] = ["api-reliability"]
    elif case == "duplicate-selection":
        recipe[0]["achievements"] *= 2
    elif case == "bad-type":
        recipe[0]["achievements"] = {}


@pytest.mark.parametrize(
    "case",
    [
        "unknown-entry",
        "duplicate-entry",
        "unknown-achievement",
        "cross-entry",
        "duplicate-selection",
        "duplicate-id",
        "wrong-schema",
        "unsafe-markup",
        "unexpected-field",
        "empty-recipe",
        "bad-type",
    ],
)
def test_bad_banks_fail_without_writing(bank, case):
    d = copy.deepcopy(resume_bank.STARTER)
    _corrupt_recipe(d["recipes"]["backend"], case)
    if case == "duplicate-id":
        d["entries"][0]["achievements"].append(d["entries"][0]["achievements"][0])
    elif case == "wrong-schema":
        d["schema_version"] = True
    elif case == "unsafe-markup":
        d["entries"][0]["achievements"][0]["text"] = '#read("private")'
    elif case == "unexpected-field":
        d["entries"][0]["entry"]["evidence"] = "PRIVATE_SECRET_TEST_CANARY"
    elif case == "empty-recipe":
        d["recipes"]["data"] = []
    bank.write_text(json.dumps(d))
    before = bank.read_bytes()
    error = invoke("assemble", "--recipe", "backend", "--output", "bad.yaml", fail=True)
    assert "PRIVATE_SECRET_TEST_CANARY" not in error
    assert not Path("bad.yaml").exists()
    assert bank.read_bytes() == before


@pytest.mark.parametrize("tag", ["", "line\nbreak", "a" * 81, 1])
def test_invalid_tag_labels_are_rejected(bank, tag):
    data = json.loads(bank.read_text())
    data["entries"][0]["achievements"][0]["tags"] = [tag]
    bank.write_text(json.dumps(data))
    invoke("bank", "list", fail=True)
    invoke("assemble", "--recipe", "backend", "--output", "bad.yaml", fail=True)
    assert not Path("bad.yaml").exists()


def test_malformed_duplicate_and_oversize(bank):
    for data in [b'{"schema_version":1,"schema_version":2}', b"\xff", b"[" * 3000, b"x" * (256 * 1024 + 1)]:
        bank.write_bytes(data)
        invoke("bank", "list", fail=True)
    bank.write_text(json.dumps(resume_bank.STARTER))
    invoke("assemble", "--recipe", "unknown", fail=True)
    alias = Path("alias.json")
    alias.symlink_to(bank)
    invoke("bank", "list", "--bank", alias, fail=True)


@pytest.mark.skipif(find_spec("rendercv") is None, reason="requires the resume extra")
def test_recipe_save_render_record_recover(bank):
    invoke("assemble", "--recipe", "backend", "--output", "backend.yaml")
    invoke("save", "back", "backend.yaml", "--db", "test.db")
    invoke("render", "back", "backend.pdf", "--db", "test.db")
    result = RUNNER.invoke(app, ["tracker", "add", "Fictional - Role", "--db", "test.db"])
    assert result.exit_code == 0, result.output
    invoke(
        "record",
        "back",
        "Fictional - Role",
        "backend.pdf",
        "--company",
        "Fictional",
        "--date",
        "2024-01-01",
        "--db",
        "test.db",
    )
    event = json.loads(invoke("history", "--submissions", "--db", "test.db"))
    invoke("artifact", event["id"], "recovered.pdf", "--db", "test.db")
    assert Path("recovered.pdf").read_bytes() == Path("backend.pdf").read_bytes()
    invoke("assemble", "--recipe", "data", "--output", "data.yaml")
    invoke("save", "data", "data.yaml", "--db", "test.db")
    invoke("render", "data", "data.pdf", "--db", "test.db")
    assert Path("data.pdf").read_bytes().startswith(b"%PDF-")
