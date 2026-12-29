"""Local résumé commands. Nothing here contacts the OfferPlus or JobGPT clients."""

import difflib
import json
import sqlite3
from datetime import date
from functools import wraps
from pathlib import Path
from typing import Optional

import typer

from swelist import resume_bank as bank
from swelist import resume_store as store
from swelist.resume_render import render
from swelist.tracker import DB_HELP, DEFAULT_DB

resume_app = typer.Typer(help="Version résumés and record submissions locally.", no_args_is_help=True)
bank_app = typer.Typer(help="Manage a portable achievement bank.", no_args_is_help=True)
resume_app.add_typer(bank_app, name="bank")


def command(name, app=resume_app):
    """Keep errors actionable without echoing source data or renderer diagnostics."""

    def register(func):
        @wraps(func)
        def run(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except FileExistsError:
                message = "Output already exists. Choose a new filename."
            except OSError:
                message = "Cannot access file. Check paths, permissions and free space."
            except sqlite3.Error:
                message = "Cannot update SQLite. Check tracker schema, locks, permissions and free space."
            except ValueError as error:
                message = str(error)
            typer.echo(f"Error: {message}", err=True)
            raise typer.Exit(1)

        app.command(name)(run)
        return func

    return register


@command("init", bank_app)
def bank_init(output: Path = typer.Option(bank.DEFAULT_BANK, help="New JSON bank path.")):
    """Write a fictional starter achievement bank without overwriting files."""
    bank.initialize(output)
    typer.echo("Starter bank written. Replace fictional content with verified achievements.")


@command("list", bank_app)
def bank_list(
    source: Path = typer.Option(bank.DEFAULT_BANK, "--bank", help="JSON achievement bank."),
    tag: Optional[str] = typer.Option(None, help="Filter exact tag, case-insensitive."),
):
    """List reusable achievements as JSON lines, excluding private evidence."""
    for achievement in bank.list_achievements(source, tag):
        typer.echo(json.dumps(achievement, ensure_ascii=False))


@command("assemble")
def assemble_resume(
    recipe: str = typer.Option(..., help="Named recipe from the achievement bank."),
    source: Path = typer.Option(bank.DEFAULT_BANK, "--bank", help="JSON achievement bank."),
    output: Optional[Path] = typer.Option(None, help="New YAML path; omit to preview on stdout."),
):
    """Assemble a deterministic draft; no rendering, tracking or network access."""
    data = bank.assemble(source, recipe)
    if output is None:
        typer.echo(data.decode("utf-8"), nl=False)
    else:
        store.write_new(output, data, ".yaml")
        typer.echo("Draft written. Use resume save to validate and version it.")


@command("init")
def initialize(
    output: Optional[Path] = typer.Option(None, help="Also write a new starter YAML file."),
    db: str = typer.Option(DEFAULT_DB, help=DB_HELP),
):
    """Initialize local storage. Safe to repeat."""
    with store.database(db):
        if output:
            store.write_new(
                output, b"cv:\n  name: Alex Example\n  sections:\n    summary:\n      - Edit this summary.\n", ".yaml"
            )
    typer.echo("Resume storage initialized.")


@command("import")
@command("save")
def save_version(version: str, file: Path, db: str = typer.Option(DEFAULT_DB, help=DB_HELP)):
    """Save an immutable version from native RenderCV YAML or an ordinary file."""
    store.label(version)
    data = store.read_source(file)
    if file.suffix.lower() in store.YAML:
        render(data)
    with store.database(db) as conn:
        cursor = conn.execute(
            "INSERT INTO resume_versions(version,filename,sha256,source) VALUES (?,?,?,?) ON CONFLICT(version) DO NOTHING",
            (version, file.name, store.digest(data), data),
        )
        if not cursor.rowcount:
            raise ValueError("Version exists. Choose a new name.")
    typer.echo(f"Saved {version} ({store.digest(data)}).")


@command("list")
def versions(db: str = typer.Option(DEFAULT_DB, help=DB_HELP)):
    """List versions, newest first, as one JSON object per line."""
    with store.database(db) as conn:
        for row in conn.execute("SELECT version, filename, sha256, created_at FROM resume_versions ORDER BY rowid DESC"):
            typer.echo(json.dumps(dict(row), ensure_ascii=False))


@command("diff")
def diff(left: str, right: str, db: str = typer.Option(DEFAULT_DB, help=DB_HELP)):
    """Show a unified text diff or compare binary snapshots by SHA-256."""
    with store.database(db) as conn:
        a, b = store.lookup(conn, left), store.lookup(conn, right)
    if a["source"] == b["source"]:
        typer.echo("Identical files.")
    elif store.extension(a) in store.TEXT and store.extension(b) in store.TEXT:
        lines = difflib.unified_diff(a["source"].decode().splitlines(True), b["source"].decode().splitlines(True), left, right)
        for line in lines:
            typer.echo(line, nl=not line.endswith("\n"))
            if not line.endswith("\n"):
                typer.echo("\\ No newline at end of file")
    else:
        for row in (a, b):
            typer.echo(f"{row['version']} {row['sha256']}")


@command("restore")
@command("export")
def export_version(version: str, output: Path, db: str = typer.Option(DEFAULT_DB, help=DB_HELP)):
    """Write an exact, editable copy in its original format to a new file."""
    with store.database(db) as conn:
        row = store.lookup(conn, version)
        store.write_new(output, row["source"], store.extension(row))
    typer.echo("Original bytes written.")


@command("render")
def render_pdf(version: str, output: Path, db: str = typer.Option(DEFAULT_DB, help=DB_HELP)):
    """Render a saved YAML version to a new PDF and archive its exact bytes."""
    with store.database(db) as conn:
        row = store.lookup(conn, version)
    if store.extension(row) not in store.YAML:
        raise ValueError("Only RenderCV YAML can be rendered. Use resume export for ordinary snapshots.")
    pdf = render(row["source"])
    sha = store.digest(pdf)
    with store.database(db) as conn:
        conn.execute(
            "INSERT INTO resume_renders(version,sha256,pdf) VALUES (?,?,?) ON CONFLICT(version,sha256) DO NOTHING",
            (version, sha, pdf),
        )
        store.write_new(output, pdf, ".pdf")
    typer.echo(f"Rendered PDF ({sha}).")


@command("link")
def link(version: str, application: str, company: str = typer.Option(...), db: str = typer.Option(DEFAULT_DB, help=DB_HELP)):
    """Associate a version with a tracker application without claiming submission."""
    with store.database(db) as conn:
        event = store.add_event(conn, version, application, company)
    typer.echo(f"Recorded link {event}.")


@command("record")
def record(
    version: str,
    application: str,
    file: Path,
    company: str = typer.Option(...),
    submitted: str = typer.Option(..., "--date", help="Actual submission date (YYYY-MM-DD)."),
    db: str = typer.Option(DEFAULT_DB, help=DB_HELP),
):
    """Record an already submitted file. Never applies, sends or changes tracker status."""
    try:
        day = date.fromisoformat(submitted)
        if day.isoformat() != submitted or day > date.today():
            raise ValueError
    except ValueError:
        raise ValueError("Enter an actual submission date (YYYY-MM-DD), today or earlier.") from None
    with store.database(db) as conn:
        event = store.add_event(conn, version, application, company, submitted, file)
    typer.echo(f"Recorded submission {event}.")


@command("history")
def history(
    company: Optional[str] = typer.Option(None, help="Exact employer, case-insensitive."),
    application: Optional[str] = typer.Option(None, help="Exact tracker name."),
    version: Optional[str] = typer.Option(None),
    submissions: bool = typer.Option(False, "--submissions", help="Omit planning links."),
    db: str = typer.Option(DEFAULT_DB, help=DB_HELP),
):
    """Show links and confirmed submissions in recording order, newest first (JSON lines)."""
    with store.database(db) as conn:
        rows = conn.execute(
            """SELECT * FROM resume_history WHERE (? IS NULL OR application=?)
               AND (? IS NULL OR version=?) AND (?=0 OR kind='submission') ORDER BY id DESC""",
            (application, application, version, version, submissions),
        )
        for row in rows:
            if company is None or row["company"].casefold() == company.casefold():
                typer.echo(json.dumps(dict(row), ensure_ascii=False))


@command("artifact")
def artifact(event_id: int, output: Path, db: str = typer.Option(DEFAULT_DB, help=DB_HELP)):
    """Recover the exact file submitted for a history ID to a new path."""
    with store.database(db) as conn:
        store.submitted_file(conn, event_id, output)
    typer.echo("Submitted bytes written.")
