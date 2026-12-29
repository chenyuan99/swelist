"""Append-only résumé storage alongside (never replacing) the local tracker."""

import hashlib
import os
import sqlite3
import stat
import tempfile
import uuid
from contextlib import closing, contextmanager
from pathlib import Path

from swelist.resume_render import FILE_LIMIT, YAML_LIMIT
from swelist.tracker import INIT_SQL

YAML = {".yaml", ".yml"}
TEXT = YAML | {".txt", ".md"}
FORMATS = TEXT | {".pdf", ".docx"}

SCHEMA = (
    INIT_SQL,
    """CREATE TABLE IF NOT EXISTS resume_versions (
        version TEXT NOT NULL PRIMARY KEY,
        filename TEXT NOT NULL,
        sha256 TEXT NOT NULL,
        source BLOB NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS resume_renders (
        version TEXT NOT NULL REFERENCES resume_versions(version),
        sha256 TEXT NOT NULL,
        pdf BLOB NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (version, sha256)
    )""",
    """CREATE TABLE IF NOT EXISTS resume_history (
        id INTEGER PRIMARY KEY,
        version TEXT NOT NULL REFERENCES resume_versions(version),
        application TEXT NOT NULL REFERENCES applications(name),
        company TEXT NOT NULL,
        kind TEXT NOT NULL CHECK(kind IN ('link','submission')),
        submitted_on TEXT,
        filename TEXT,
        sha256 TEXT,
        recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CHECK ((kind='link' AND submitted_on IS NULL AND filename IS NULL AND sha256 IS NULL)
            OR (kind='submission' AND submitted_on IS NOT NULL AND filename IS NOT NULL AND sha256 IS NOT NULL))
    )""",
    """CREATE TABLE IF NOT EXISTS resume_receipts (
        history_id INTEGER PRIMARY KEY REFERENCES resume_history(id),
        receipt_id TEXT NOT NULL UNIQUE,
        manifest TEXT
    )""",
)


@contextmanager
def database(db: str):
    path = Path(db).expanduser().absolute()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    except FileExistsError:
        if path.is_symlink() or not path.is_file():
            raise ValueError("Choose a regular SQLite file for --db.") from None
    with closing(sqlite3.connect(str(path))) as conn, conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN")
        for statement in SCHEMA:
            conn.execute(statement)
        yield conn


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def label(value):
    if not value.strip() or not value.isprintable() or len(value) > 255:
        raise ValueError("Use nonblank, printable labels and filenames up to 255 characters.")
    return value


def read_source(path: Path) -> bytes:
    label(path.name)
    suffix = path.suffix.lower()
    if suffix not in FORMATS:
        raise ValueError("Use .yaml, .yml, .md, .txt, .pdf or .docx.")
    if path.is_symlink() or not path.is_file():
        raise ValueError("Choose an existing regular file, not a symlink.")
    limit = YAML_LIMIT if suffix in YAML else FILE_LIMIT
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags), "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise ValueError("Expected a regular file.")
        data = handle.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError(f"Expected a nonempty file up to {limit} bytes.")
    if suffix in TEXT:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("Text and YAML files must be UTF-8.") from None
    return data


def write_new(path: Path, data: bytes, suffix: str):
    """Publish complete, private files exclusively, even in concurrent runs."""
    if path.suffix.lower() not in (YAML if suffix in YAML else {suffix}):
        raise ValueError(f"Choose a new {suffix} file. Format conversion is unsupported.")
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staging = Path(tmp) / "output"
        with os.fdopen(os.open(staging, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as handle:
            handle.write(data)
        os.link(staging, path)


def lookup(conn, version):
    row = conn.execute("SELECT * FROM resume_versions WHERE version=?", (version,)).fetchone()
    if row is None:
        raise ValueError("Unknown version. See swelist resume list.")
    if digest(row["source"]) != row["sha256"]:
        raise ValueError("Stored source checksum mismatch. Recover the database from backup.")
    return row


def add_event(conn, version, application, company, submitted_on=None, file=None):
    source = lookup(conn, version)
    if not conn.execute("SELECT 1 FROM applications WHERE name=?", (application,)).fetchone():
        raise ValueError("Unknown application. Use its exact tracker name or run swelist tracker add.")
    filename = sha = None
    kind = "link"
    if file is not None:
        kind = "submission"
        filename = file.name
        data = read_source(file)
        sha = digest(data)
        if data != source["source"]:
            pdf = conn.execute("SELECT pdf FROM resume_renders WHERE version=? AND sha256=?", (version, sha)).fetchone()
            if pdf is None or pdf["pdf"] != data or file.suffix.lower() != ".pdf":
                raise ValueError("File mismatch. Use the original, a PDF rendered from this version, or save a new snapshot.")
        elif file.suffix.lower() not in (YAML if extension(source) in YAML else {extension(source)}):
            raise ValueError("File extension does not match the original.")
    event_id = conn.execute(
        """INSERT INTO resume_history (version, application, company, kind, submitted_on, filename, sha256)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (version, application, label(company), kind, submitted_on, filename, sha),
    ).lastrowid
    if kind == "submission":
        receipt_id(conn, event_id)
    return event_id


def receipt_id(conn, event_id):
    """Assign a portable identity to an existing confirmed submission."""
    row = conn.execute("SELECT receipt_id FROM resume_receipts WHERE history_id=?", (event_id,)).fetchone()
    if row is not None:
        return row["receipt_id"]
    value = str(uuid.uuid4())
    conn.execute("INSERT INTO resume_receipts(history_id,receipt_id) VALUES (?,?)", (event_id, value))
    return value


def extension(row):
    return Path(row["filename"]).suffix.lower()


def submitted_file(conn, event_id, output):
    row = conn.execute(
        """SELECT h.filename, h.sha256, CASE WHEN h.sha256=v.sha256 THEN v.source ELSE r.pdf END AS data
           FROM resume_history h JOIN resume_versions v ON h.version=v.version
           LEFT JOIN resume_renders r ON h.version=r.version AND h.sha256=r.sha256
           WHERE h.id=? AND h.kind='submission'""",
        (event_id,),
    ).fetchone()
    if not row:
        raise ValueError("No submission with this history ID. See swelist resume history.")
    if not row["data"] or digest(row["data"]) != row["sha256"]:
        raise ValueError("Submitted file missing or damaged. Recover the database from backup.")
    write_new(output, row["data"], extension(row))
