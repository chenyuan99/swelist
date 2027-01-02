"""Portable, offline, single-submission archives. Never extract ZIP members."""

import io
import json
import os
import stat
import uuid
import zipfile
from datetime import date, datetime
from pathlib import Path

from swelist import resume_store as store
from swelist.resume_render import FILE_LIMIT, YAML_LIMIT
from swelist.tracker import DEFAULT_STATUS

MANIFEST_LIMIT = 64 * 1024
ARCHIVE_LIMIT = 2 * FILE_LIMIT + 2 * MANIFEST_LIMIT
MANIFEST_NAME = "manifest.json"
SOURCE_NAME = "source.bin"
SUBMITTED_NAME = "submitted.bin"
MEMBERS = {MANIFEST_NAME: MANIFEST_LIMIT, SOURCE_NAME: FILE_LIMIT, SUBMITTED_NAME: FILE_LIMIT}
SCHEMA_VERSION = 1


def _invalid():
    return ValueError("Invalid résumé archive. Check the manifest, member sizes, filenames and checksums.")


def _fields(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise _invalid()
    return value


def _label(value):
    if not isinstance(value, str):
        raise _invalid()
    return store.label(value)


def _filename(value):
    _label(value)
    if "/" in value or "\\" in value or ":" in value or Path(value).suffix.lower() not in store.FORMATS:
        raise _invalid()
    return value


def _timestamp(value):
    if not isinstance(value, str):
        raise _invalid()
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        if parsed.strftime("%Y-%m-%d %H:%M:%S") != value:
            raise _invalid()
    except ValueError:
        raise _invalid() from None


def _submitted_date(value):
    if not isinstance(value, str):
        raise _invalid()
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value or parsed > date.today():
            raise _invalid()
    except ValueError:
        raise _invalid() from None


def _check_file(meta, data):
    suffix = Path(_filename(meta["filename"])).suffix.lower()
    limit = YAML_LIMIT if suffix in store.YAML else FILE_LIMIT
    if not data or len(data) > limit or meta["sha256"] != store.digest(data):
        raise _invalid()
    if suffix in store.TEXT:
        try:
            data.decode("utf-8")
        except UnicodeError:
            raise _invalid() from None
    return suffix


def validate(manifest, source, submitted):
    """Validate metadata, byte integrity and source/submission relationship."""
    _fields(manifest, ("schema_version", "receipt_id", "application", "source", "submission"))
    if type(manifest["schema_version"]) is not int or manifest["schema_version"] != SCHEMA_VERSION:
        raise _invalid()
    try:
        if str(uuid.UUID(manifest["receipt_id"])) != manifest["receipt_id"]:
            raise _invalid()
    except (ValueError, AttributeError, TypeError):
        raise _invalid() from None
    application = _fields(manifest["application"], ("name", "company", "job_id"))
    _label(application["name"])
    _label(application["company"])
    if application["job_id"] is not None:
        _label(application["job_id"])
    original = _fields(manifest["source"], ("version", "filename", "sha256", "created_at"))
    receipt = _fields(manifest["submission"], ("filename", "sha256", "submitted_on", "recorded_at"))
    _label(original["version"])
    _timestamp(original["created_at"])
    _timestamp(receipt["recorded_at"])
    _submitted_date(receipt["submitted_on"])
    source_ext = _check_file(original, source)
    receipt_ext = _check_file(receipt, submitted)
    if source == submitted:
        if receipt_ext not in (store.YAML if source_ext in store.YAML else {source_ext}):
            raise _invalid()
    elif source_ext not in store.YAML or receipt_ext != ".pdf":
        raise _invalid()
    elif not submitted.startswith(b"%PDF-") or not submitted.rstrip().endswith(b"%%EOF"):
        raise _invalid()


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise _invalid()
        result[key] = value
    return result


def _read_regular(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Choose an existing regular file, not a symlink.")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags), "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise _invalid()
        content = handle.read(limit + 1)
    if not content or len(content) > limit:
        raise _invalid()
    return content


def _check_member(info):
    mode = info.external_attr >> 16
    return (
        info.filename in MEMBERS
        and info.orig_filename == info.filename
        and info.compress_type == zipfile.ZIP_STORED
        and info.compress_size == info.file_size
        and 0 < info.file_size <= MEMBERS[info.filename]
        and stat.S_IFMT(mode) in (0, stat.S_IFREG)
        and not info.flag_bits & 1
    )


def read(path):
    """Read only three bounded, uncompressed members; never use extract()."""
    raw = _read_regular(path, ARCHIVE_LIMIT)
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos = archive.infolist()
            if len(infos) != len(MEMBERS) or {item.filename for item in infos} != set(MEMBERS):
                raise _invalid()
            if not all(_check_member(item) for item in infos):
                raise _invalid()
            manifest = json.loads(archive.read(MANIFEST_NAME).decode("utf-8"), object_pairs_hook=_unique)
            source = archive.read(SOURCE_NAME)
            submitted = archive.read(SUBMITTED_NAME)
    except (zipfile.BadZipFile, RuntimeError, UnicodeError, json.JSONDecodeError):
        raise _invalid() from None
    validate(manifest, source, submitted)
    return manifest, source, submitted


def pack(manifest, source, submitted):
    """Encode the public format from explicitly supplied local bytes."""
    validate(manifest, source, submitted)
    output = io.BytesIO()
    metadata = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if len(metadata) > MANIFEST_LIMIT:
        raise _invalid()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, content in ((MANIFEST_NAME, metadata), (SOURCE_NAME, source), (SUBMITTED_NAME, submitted)):
            entry = zipfile.ZipInfo(name)
            entry.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(entry, content)
    return output.getvalue()


def _event(conn, event_id):
    row = conn.execute(
        """SELECT h.*, a.job_id FROM resume_history h JOIN applications a ON a.name=h.application
           WHERE h.id=? AND h.kind='submission'""",
        (event_id,),
    ).fetchone()
    if row is None:
        raise ValueError("No submission with this history ID. See swelist resume history.")
    return row


def _manifest_json(manifest):
    return json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _bind_manifest(conn, receipt_id, manifest):
    """Freeze origin metadata independently of any destination display labels."""
    encoded = _manifest_json(manifest)
    row = conn.execute("SELECT manifest FROM resume_receipts WHERE receipt_id=?", (receipt_id,)).fetchone()
    if row["manifest"] is None:
        conn.execute("UPDATE resume_receipts SET manifest=? WHERE receipt_id=?", (encoded, receipt_id))
    elif row["manifest"] != encoded:
        raise ValueError("Portable receipt manifest conflict. Nothing was overwritten.")


def export(conn, event_id):
    event = _event(conn, event_id)
    version = store.lookup(conn, event["version"])
    source = version["source"]
    if event["sha256"] == version["sha256"]:
        submitted = source
    else:
        render = conn.execute(
            "SELECT pdf FROM resume_renders WHERE version=? AND sha256=?", (version["version"], event["sha256"])
        ).fetchone()
        if render is None:
            raise ValueError("Submitted artifact is missing. Recover the database from backup.")
        submitted = render["pdf"]
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "receipt_id": store.receipt_id(conn, event_id),
        "application": {"name": event["application"], "company": event["company"], "job_id": event["job_id"] or None},
        "source": {key: version[key] for key in ("version", "filename", "sha256", "created_at")},
        "submission": {key: event[key] for key in ("filename", "sha256", "submitted_on", "recorded_at")},
    }
    row = conn.execute("SELECT manifest FROM resume_receipts WHERE receipt_id=?", (manifest["receipt_id"],)).fetchone()
    if row["manifest"] is not None:
        frozen = json.loads(row["manifest"])
        # A local destination may be renamed and an identical local version may
        # have a different creation time; neither changes the original receipt.
        if (
            frozen["submission"] != manifest["submission"]
            or frozen["application"]["company"] != manifest["application"]["company"]
        ):
            raise ValueError("Portable receipt metadata disagrees with the stored submission.")
        if any(frozen["source"][key] != manifest["source"][key] for key in ("version", "filename", "sha256")):
            raise ValueError("Portable receipt metadata disagrees with the stored version.")
        manifest = frozen
    payload = pack(manifest, source, submitted)
    _bind_manifest(conn, manifest["receipt_id"], manifest)
    return payload


def _application(conn, application, create_application):
    row = conn.execute("SELECT job_id FROM applications WHERE name=?", (application["name"],)).fetchone()
    if row is None:
        if not create_application:
            raise ValueError("Unknown application. Add its exact tracker name or pass --create-application.")
        conn.execute(
            "INSERT INTO applications (name, status, job_id) VALUES (?, ?, ?)",
            (application["name"], DEFAULT_STATUS, application["job_id"]),
        )
    elif (row["job_id"] or None) != application["job_id"]:
        raise ValueError("Application job ID conflict. Nothing was overwritten.")


def _version(conn, original, source):
    row = conn.execute("SELECT * FROM resume_versions WHERE version=?", (original["version"],)).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO resume_versions(version,filename,sha256,source,created_at) VALUES (?,?,?,?,?)",
            (original["version"], original["filename"], original["sha256"], source, original["created_at"]),
        )
    elif row["filename"] != original["filename"] or row["sha256"] != original["sha256"] or row["source"] != source:
        raise ValueError("Résumé version conflict. Nothing was overwritten.")


def _render(conn, version, receipt, submitted):
    row = conn.execute("SELECT pdf FROM resume_renders WHERE version=? AND sha256=?", (version, receipt["sha256"])).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO resume_renders(version,sha256,pdf,created_at) VALUES (?,?,?,?)",
            (version, receipt["sha256"], submitted, receipt["recorded_at"]),
        )
    elif row["pdf"] != submitted:
        raise ValueError("Stored rendered artifact conflict. Nothing was overwritten.")


def restore(conn, manifest, source, submitted, destination, create_application=False):
    """Import within caller's transaction, without changing existing tracker state."""
    validate(manifest, source, submitted)
    application = dict(manifest["application"], name=_label(destination))
    original = manifest["source"]
    receipt = manifest["submission"]
    _application(conn, application, create_application)
    _version(conn, original, source)
    if source != submitted:
        _render(conn, original["version"], receipt, submitted)
    values = (
        original["version"],
        application["name"],
        application["company"],
        receipt["submitted_on"],
        receipt["filename"],
        receipt["sha256"],
    )
    existing = conn.execute(
        """SELECT h.* FROM resume_receipts r JOIN resume_history h ON r.history_id=h.id
           WHERE r.receipt_id=?""",
        (manifest["receipt_id"],),
    ).fetchone()
    if existing:
        previous = tuple(existing[key] for key in ("version", "application", "company", "submitted_on", "filename", "sha256"))
        if previous != values or existing["kind"] != "submission" or existing["recorded_at"] != receipt["recorded_at"]:
            raise ValueError("Portable receipt conflict. Nothing was overwritten.")
        _bind_manifest(conn, manifest["receipt_id"], manifest)
        return existing["id"]
    event_id = conn.execute(
        """INSERT INTO resume_history(version,application,company,kind,submitted_on,filename,sha256,recorded_at)
           VALUES (?,?,?,'submission',?,?,?,?)""",
        (*values, receipt["recorded_at"]),
    ).lastrowid
    conn.execute(
        "INSERT INTO resume_receipts(history_id,receipt_id,manifest) VALUES (?,?,?)",
        (event_id, manifest["receipt_id"], _manifest_json(manifest)),
    )
    return event_id
