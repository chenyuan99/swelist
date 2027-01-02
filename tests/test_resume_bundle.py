"""Fictional archive fixtures: no actual applications or personal data."""

import io
import json
import shutil
import sqlite3
import zipfile
from importlib.util import find_spec
from pathlib import Path

import pytest
from typer.testing import CliRunner

from swelist import resume_bundle as bundle
from swelist.main import app


def invoke(*args, fail=False):
    result = CliRunner().invoke(app, list(map(str, args)))
    assert result.exit_code == int(fail), (result.exception, result.output)
    return result.output


def resume(*args, db="source.db", fail=False):
    return invoke("resume", *args, "--db", db, fail=fail)


def tracker(*args, db="source.db", fail=False):
    return invoke("tracker", *args, "--db", db, fail=fail)


@pytest.fixture
def archive(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("sent.txt").write_bytes(b"Verified fictional achievement.\r\n")
    tracker("init")
    tracker("add", "Example — Developer", "--job-id", "EX101", "--notes", "Do not export private tracker notes")
    resume("save", "backend", "sent.txt")
    resume("link", "backend", "Example — Developer", "--company", "Example")
    for _ in range(2):
        resume("record", "backend", "Example — Developer", "sent.txt", "--company", "Example", "--date", "2025-01-02")
    resume("bundle", "export", 2, "one.zip")
    resume("bundle", "export", 3, "two.zip")
    return tmp_path


def _import(path="one.zip", app_name="Example — Developer", **kwargs):
    return resume("bundle", "import", path, "--application", app_name, db="dest.db", **kwargs)


def _rows(db, table):
    with sqlite3.connect(db) as conn:
        return conn.execute(f"SELECT * FROM {table}").fetchall()


def test_receipts_portable_identity_roundtrip_and_retry(archive):
    one, source, submitted = bundle.read(Path("one.zip"))
    two, _, _ = bundle.read(Path("two.zip"))
    assert one["receipt_id"] != two["receipt_id"]
    assert source == submitted
    assert b"Do not export private tracker notes" not in Path("one.zip").read_bytes()
    resume("bundle", "export", 2, "again.zip")
    assert Path("again.zip").read_bytes() == Path("one.zip").read_bytes()
    resume("bundle", "export", 2, "one.zip", fail=True)
    resume("bundle", "export", 1, "link.zip", fail=True)
    result = json.loads(invoke("resume", "verify", "one.zip"))
    assert result["integrity"] == "verified"
    assert result["receipt_id"] == one["receipt_id"]
    assert not Path("dest.db").exists()
    assert "Unknown application" in _import(fail=True)
    tracker("init", db="dest.db")
    tracker("add", "Example — Developer", "--job-id", "EX101", "--status", "In progress", "--notes", "Retain", db="dest.db")
    before = _rows("dest.db", "applications")
    for path in ("one.zip", "two.zip", "one.zip"):
        _import(path)
    history = [json.loads(line) for line in resume("history", "--submissions", db="dest.db").splitlines()]
    assert len(history) == 2
    assert _rows("dest.db", "applications") == before
    for item in history:
        target = f"recovered-{item['id']}.txt"
        resume("artifact", item["id"], target, db="dest.db")
        assert Path(target).read_bytes() == submitted
    assert len(_rows("dest.db", "resume_versions")) == 1
    assert len(_rows("dest.db", "resume_receipts")) == 2


def test_mapping_create_and_version_conflict_rollback(archive):
    tracker("init", db="dest.db")
    tracker("add", "Wrong", "--job-id", "OTHER", db="dest.db")
    assert "job ID conflict" in _import(app_name="Wrong", fail=True)
    Path("different.txt").write_text("different")
    resume("save", "backend", "different.txt", db="dest.db")
    before = _rows("dest.db", "applications")
    output = resume("bundle", "import", "one.zip", "--application", "Mapped", "--create-application", db="dest.db", fail=True)
    assert "version conflict" in output
    assert _rows("dest.db", "applications") == before
    assert not _rows("dest.db", "resume_history")
    resume("bundle", "import", "one.zip", "--application", "Mapped", "--create-application", db="fresh.db")
    row = json.loads(tracker("get", "Mapped", db="fresh.db"))
    assert row["job_id"] == "EX101"
    assert row["applied_on"] is None
    assert row["status"] == "Not started"
    resume("bundle", "import", "one.zip", "--application", "Other", "--create-application", db="fresh.db", fail=True)
    assert len(_rows("fresh.db", "applications")) == 1


def _corrupt_manifest(members, mutation):
    manifest = json.loads(members["manifest.json"])
    if mutation == "bad-date":
        manifest["submission"]["submitted_on"] = "9999-01-01"
    elif mutation == "bad-id":
        manifest["receipt_id"] = "bad"
    elif mutation == "bad-version":
        manifest["schema_version"] = True
    elif mutation == "slash":
        manifest["source"]["filename"] = "../sent.txt"
    elif mutation == "bad-sha":
        manifest["source"]["sha256"] = "a" * 64
    members["manifest.json"] = json.dumps(manifest).encode()
    if mutation == "bad-json":
        members["manifest.json"] = b'{"schema_version":1,"schema_version":1}'


@pytest.mark.parametrize(
    "mutation",
    [
        "bytes",
        "extra",
        "traversal",
        "compressed",
        "missing",
        "duplicate",
        "bad-json",
        "bad-date",
        "bad-id",
        "bad-version",
        "slash",
        "bad-sha",
        "symlink",
        "oversize",
    ],
)
def test_reject_malformed_bundle_before_import(archive, mutation):
    with zipfile.ZipFile("one.zip") as file:
        members = {name: file.read(name) for name in file.namelist()}
    if mutation == "bytes":
        members["submitted.bin"] += b"!"
    elif mutation == "extra":
        members["extra"] = b"x"
    elif mutation == "traversal":
        members["../escape"] = members.pop("source.bin")
    elif mutation == "missing":
        del members["source.bin"]
    elif mutation == "oversize":
        members["source.bin"] = b"x" * (bundle.FILE_LIMIT + 1)
    _corrupt_manifest(members, mutation)
    with zipfile.ZipFile(
        "broken.zip", "w", compression=zipfile.ZIP_DEFLATED if mutation == "compressed" else zipfile.ZIP_STORED
    ) as file:
        for name, data in members.items():
            if mutation == "symlink" and name == "source.bin":
                info = zipfile.ZipInfo(name)
                info.external_attr = 0o120777 << 16
                file.writestr(info, data)
            else:
                file.writestr(name, data)
        if mutation == "duplicate":
            with pytest.warns(UserWarning):
                file.writestr("source.bin", b"x")
    invoke("resume", "verify", "broken.zip", fail=True)
    _import("broken.zip", fail=True)
    assert not Path("dest.db").exists()
    assert not Path("escape").exists()


def test_legacy_receipt_assignment_and_file_corruption(archive):
    with sqlite3.connect("source.db") as conn:
        conn.execute("DROP TABLE resume_receipts")
    resume("bundle", "export", 2, "legacy.zip")
    first, _, _ = bundle.read(Path("legacy.zip"))
    resume("bundle", "export", 2, "legacy2.zip")
    second, _, _ = bundle.read(Path("legacy2.zip"))
    assert first["receipt_id"] == second["receipt_id"]
    with sqlite3.connect("source.db") as conn:
        conn.execute("UPDATE resume_versions SET source=x'01'")
    resume("bundle", "export", 2, "corrupt.zip", fail=True)
    assert not Path("corrupt.zip").exists()
    invoke("resume", "verify", "one.zip", "--max-pages", "1", fail=True)


def test_same_receipt_changed_metadata_is_not_new_submission(archive):
    manifest, source, submitted = bundle.read(Path("one.zip"))
    manifest["submission"]["submitted_on"] = "2025-01-03"
    Path("changed.zip").write_bytes(bundle.pack(manifest, source, submitted))
    resume("bundle", "import", "one.zip", "--application", "Example — Developer", "--create-application", db="dest.db")
    assert "receipt conflict" in _import("changed.zip", fail=True)
    assert len(_rows("dest.db", "resume_history")) == 1


@pytest.mark.skipif(find_spec("rendercv") is None, reason="requires RenderCV")
def test_rendered_pdf_roundtrip_and_optional_readability(tmp_path, monkeypatch):
    fixture = Path(__file__).parent / "fixtures" / "rendercv" / "simple.yaml"
    monkeypatch.chdir(tmp_path)
    tracker("init")
    tracker("add", "Example — Developer")
    resume("save", "backend", fixture)
    resume("render", "backend", "actual.pdf")
    resume("record", "backend", "Example — Developer", "actual.pdf", "--company", "Example", "--date", "2025-01-02")
    resume("bundle", "export", 1, "pdf.zip")
    manifest, source, submitted = bundle.read(Path("pdf.zip"))
    assert source == fixture.read_bytes()
    assert submitted == Path("actual.pdf").read_bytes()
    resume("bundle", "import", "pdf.zip", "--application", "Example — Developer", "--create-application", db="dest.db")
    resume("artifact", 1, "restored.pdf", db="dest.db")
    assert Path("restored.pdf").read_bytes() == submitted
    if shutil.which("pdfinfo") and shutil.which("pdftotext"):
        from pypdf import PdfReader

        phrase = PdfReader(io.BytesIO(submitted)).pages[0].extract_text().splitlines()[0]
        Path("expected.txt").write_text(phrase)
        result = json.loads(invoke("resume", "verify", "pdf.zip", "--max-pages", 1, "--expect-text", "expected.txt"))
        assert result["pages"] == 1
        assert result["expected_phrases_checked"] == 1
        Path("expected.txt").write_text("UNRECOVERABLE FAKE PHRASE")
        error = invoke("resume", "verify", "pdf.zip", "--expect-text", "expected.txt", fail=True)
        assert "1 expected phrase" in error
        assert "UNRECOVERABLE FAKE PHRASE" not in error


def test_optional_pdf_check_failures(tmp_path, monkeypatch):
    import subprocess

    from swelist import resume_pdf_check as check

    with pytest.raises(ValueError, match="positive page"):
        check.verify_pdf(b"%PDF-1.7", max_pages=0)
    with pytest.raises(ValueError, match="submitted PDF"):
        check.verify_pdf(b"not pdf", max_pages=1)
    expected = tmp_path / "expected.txt"
    expected.write_bytes(b"\xff")
    with pytest.raises(ValueError, match="UTF-8"):
        check.verify_pdf(b"%PDF-1.7", expect_text=expected)
    expected.write_text("   ")
    with pytest.raises(ValueError, match="nonblank"):
        check.verify_pdf(b"%PDF-1.7", expect_text=expected)
    monkeypatch.setattr(check.shutil, "which", lambda _: None)
    with pytest.raises(ValueError, match="Poppler"):
        check.verify_pdf(b"%PDF-1.7", max_pages=1)
    monkeypatch.setattr(check.shutil, "which", lambda _: "/fake/pdfinfo")

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("pdfinfo", 30)

    monkeypatch.setattr(check.subprocess, "run", timeout)
    with pytest.raises(ValueError, match="timed out"):
        check.verify_pdf(b"%PDF-1.7", max_pages=1)

    def completed(output, code=0):
        def run(*args, **kwargs):
            kwargs["stdout"].write(output)
            return subprocess.CompletedProcess(args, code)

        return run

    monkeypatch.setattr(check.subprocess, "run", completed(b"", code=1))
    with pytest.raises(ValueError, match="inspection failed"):
        check.verify_pdf(b"%PDF-1.7", max_pages=1)
    monkeypatch.setattr(check.subprocess, "run", completed(b""))
    with pytest.raises(ValueError, match="empty or excessive"):
        check.verify_pdf(b"%PDF-1.7", max_pages=1)
    monkeypatch.setattr(check.subprocess, "run", completed(b"Unknown"))
    with pytest.raises(ValueError, match="page count"):
        check.verify_pdf(b"%PDF-1.7", max_pages=1)
    monkeypatch.setattr(check.subprocess, "run", completed(b"Pages: 2\n"))
    with pytest.raises(ValueError, match="exceeding"):
        check.verify_pdf(b"%PDF-1.7", max_pages=1)
    expected.write_text("Fictional achievement")

    def fake_poppler(args, **kwargs):
        content = b"Pages: 1\n" if args[1] == "submitted.pdf" else b"Fictional  achievement"
        kwargs["stdout"].write(content)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(check.subprocess, "run", fake_poppler)
    result = check.verify_pdf(b"%PDF-1.7", max_pages=1, expect_text=expected)
    assert result["pages"] == 1
    assert result["expected_phrases_checked"] == 1
    expected.write_text("Wrong phrase")
    with pytest.raises(ValueError, match="not recovered"):
        check.verify_pdf(b"%PDF-1.7", max_pages=1, expect_text=expected)


def test_bad_zip_regressions(archive):
    Path("not.zip").write_bytes(b"not a ZIP")
    invoke("resume", "verify", "not.zip", fail=True)
    Path("linked.zip").symlink_to("one.zip")
    invoke("resume", "verify", "linked.zip", fail=True)
    manifest, source, submitted = bundle.read(Path("one.zip"))
    manifest["source"]["created_at"] = "invalid"
    with pytest.raises(ValueError):
        bundle.pack(manifest, source, submitted)
    manifest["source"]["created_at"] = "2025-01-02 14:00:00"
    manifest["application"]["job_id"] = 10
    with pytest.raises(ValueError):
        bundle.pack(manifest, source, submitted)


def test_identical_bytes_distinct_employers_and_retry(archive):
    tracker("add", "Second — Engineer", "--job-id", "EX202")
    resume("record", "backend", "Second — Engineer", "sent.txt", "--company", "Second", "--date", "2025-01-02")
    resume("bundle", "export", 4, "second.zip")
    resume("bundle", "import", "one.zip", "--application", "Example — Developer", "--create-application", db="dest.db")
    resume("bundle", "import", "second.zip", "--application", "Second — Engineer", "--create-application", db="dest.db")
    _import("one.zip")
    assert len(_rows("dest.db", "resume_history")) == 2
    assert len(_rows("dest.db", "resume_versions")) == 1
    for event_id in (1, 2):
        target = f"exact-{event_id}.txt"
        resume("artifact", event_id, target, db="dest.db")
        assert Path(target).read_bytes() == Path("sent.txt").read_bytes()


def test_failed_export_keeps_legacy_receipt_identity(archive):
    with sqlite3.connect("source.db") as conn:
        conn.execute("DROP TABLE resume_receipts")
    resume("bundle", "export", 2, "one.zip", fail=True)
    receipt_id = _rows("source.db", "resume_receipts")[0][1]
    resume("bundle", "export", 2, "retry.zip")
    manifest, _, _ = bundle.read(Path("retry.zip"))
    assert manifest["receipt_id"] == receipt_id


def test_reexport_preserves_origin_manifest_after_mapping(archive):
    resume("bundle", "import", "one.zip", "--application", "Mapped", "--create-application", db="dest.db")
    resume("bundle", "export", 1, "mapped.zip", db="dest.db")
    original, original_source, original_sent = bundle.read(Path("one.zip"))
    mapped, mapped_source, mapped_sent = bundle.read(Path("mapped.zip"))
    assert mapped == original
    assert mapped_source == original_source
    assert mapped_sent == original_sent
    original["source"]["created_at"] = "2020-01-01 00:00:00"
    Path("tampered.zip").write_bytes(bundle.pack(original, original_source, original_sent))
    result = resume("bundle", "import", "tampered.zip", "--application", "Mapped", db="dest.db", fail=True)
    assert "manifest conflict" in result
    assert len(_rows("dest.db", "resume_history")) == 1


@pytest.mark.parametrize(
    "section,key,value",
    [
        ("application", "unexpected", "extra"),
        ("source", "created_at", 123),
        ("source", "created_at", "2025-1-02 14:00:00"),
        ("submission", "submitted_on", 20250102),
    ],
)
def test_manifest_rejects_noncanonical_fields(archive, section, key, value):
    manifest, source, submitted = bundle.read(Path("one.zip"))
    manifest[section][key] = value
    with pytest.raises(ValueError, match="Invalid résumé archive"):
        bundle.pack(manifest, source, submitted)


def test_receipt_uuid_must_be_canonical(archive):
    manifest, source, submitted = bundle.read(Path("one.zip"))
    manifest["receipt_id"] = "{aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa}"
    with pytest.raises(ValueError, match="Invalid résumé archive"):
        bundle.pack(manifest, source, submitted)


def _with_artifacts(manifest, source_name, source, submitted_name, submitted):
    manifest["source"].update(filename=source_name, sha256=bundle.store.digest(source))
    manifest["submission"].update(filename=submitted_name, sha256=bundle.store.digest(submitted))
    return manifest, source, submitted


@pytest.mark.parametrize(
    "source_name,source,submitted_name,submitted",
    [
        ("bad.txt", b"\xff", "sent.txt", b"\xff"),
        ("draft.txt", b"Same bytes", "sent.md", b"Same bytes"),
        ("draft.txt", b"Text", "sent.pdf", b"%PDF-1.7\n%%EOF"),
        ("draft.yaml", b"cv: {}\n", "sent.pdf", b"%PDF-1.7\ntruncated"),
    ],
)
def test_valid_checksums_do_not_bypass_artifact_type_checks(archive, source_name, source, submitted_name, submitted):
    manifest, _, _ = bundle.read(Path("one.zip"))
    args = _with_artifacts(manifest, source_name, source, submitted_name, submitted)
    with pytest.raises(ValueError, match="Invalid résumé archive"):
        bundle.pack(*args)


def test_archive_file_type_is_checked_again_after_open(archive, monkeypatch):
    import stat
    from types import SimpleNamespace

    with monkeypatch.context() as patch:
        patch.setattr(bundle.os, "fstat", lambda _: SimpleNamespace(st_mode=stat.S_IFDIR))
        with pytest.raises(ValueError, match="Invalid résumé archive"):
            bundle.read(Path("one.zip"))


def test_manifest_encoder_enforces_byte_limit(archive, monkeypatch):
    manifest, source, submitted = bundle.read(Path("one.zip"))
    monkeypatch.setattr(bundle, "MANIFEST_LIMIT", 64)
    with pytest.raises(ValueError, match="Invalid résumé archive"):
        bundle.pack(manifest, source, submitted)


@pytest.fixture
def rendered_envelope(archive):
    # Synthetic envelope tests storage, not PDF readability or real rendering.
    manifest, _, _ = bundle.read(Path("one.zip"))
    args = _with_artifacts(
        manifest,
        "draft.yaml",
        b"cv: {}\n",
        "sent.pdf",
        b"%PDF-1.7\nfictional envelope\n%%EOF",
    )
    Path("rendered.zip").write_bytes(bundle.pack(*args))
    _import("rendered.zip", app_name="Example — Developer", fail=True)
    resume("bundle", "import", "rendered.zip", "--application", "Example — Developer", "--create-application", db="dest.db")
    return Path("rendered.zip")


def test_absent_render_prevents_export(rendered_envelope):
    with sqlite3.connect("dest.db") as conn:
        conn.execute("DELETE FROM resume_renders")
    error = resume("bundle", "export", 1, "missing.zip", db="dest.db", fail=True)
    assert "Submitted artifact is missing" in error
    assert not Path("missing.zip").exists()


def test_corrupt_render_retry_does_not_replace_existing_bytes(rendered_envelope):
    with sqlite3.connect("dest.db") as conn:
        conn.execute("UPDATE resume_renders SET pdf=?", (b"corrupted",))
    before = _rows("dest.db", "resume_renders")
    error = _import(rendered_envelope, fail=True)
    assert "Stored rendered artifact conflict" in error
    assert _rows("dest.db", "resume_renders") == before
    assert len(_rows("dest.db", "resume_history")) == 1


@pytest.mark.parametrize(
    "statement,expected",
    [
        ("UPDATE resume_history SET company='Changed' WHERE id=2", "disagrees with the stored submission"),
        ("UPDATE resume_versions SET filename='changed.txt'", "disagrees with the stored version"),
    ],
)
def test_export_rejects_database_metadata_drift(archive, statement, expected):
    with sqlite3.connect("source.db") as conn:
        conn.execute(statement)
    error = resume("bundle", "export", 2, "drift.zip", fail=True)
    assert expected in error
    assert not Path("drift.zip").exists()


def test_cli_pdf_verification_uses_isolated_environment(rendered_envelope, monkeypatch):
    import subprocess

    from swelist import resume_pdf_check as check

    monkeypatch.setenv("SYSTEMROOT", "C:/Windows")
    monkeypatch.setenv("UNRELATED_SECRET", "not passed")
    monkeypatch.setattr(check.shutil, "which", lambda name: "/fake/" + name)
    calls = []

    def fake_poppler(args, **kwargs):
        calls.append(args[0])
        assert kwargs["env"]["SYSTEMROOT"] == "C:/Windows"
        assert "UNRELATED_SECRET" not in kwargs["env"]
        assert kwargs["timeout"] == 30
        assert (kwargs["cwd"] / "submitted.pdf").read_bytes() == bundle.read(rendered_envelope)[2]
        result = b"Pages: 1\n" if args[0].endswith("pdfinfo") else b"Fictional  achievement"
        kwargs["stdout"].write(result)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(check.subprocess, "run", fake_poppler)
    Path("expected.txt").write_text("Fictional achievement", encoding="utf-8")
    verified = json.loads(invoke("resume", "verify", rendered_envelope, "--max-pages", 1, "--expect-text", "expected.txt"))
    assert verified["integrity"] == "verified"
    assert verified["pages"] == 1
    assert verified["expected_phrases_checked"] == 1
    assert calls == ["/fake/pdfinfo", "/fake/pdftotext"]
