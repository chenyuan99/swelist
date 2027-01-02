"""Run the pinned RenderCV CLI on a self-contained, bounded YAML document."""

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

YAML_LIMIT = 256 * 1024
FILE_LIMIT = 16 * 1024 * 1024
INSTALL = "Use a Python 3.12+ virtual environment and pip install 'swelist[resume]' (RenderCV 2.8)."
THEMES = {"classic", "ember", "engineeringclassic", "engineeringresumes", "harvard", "ink", "moderncv", "opal", "sb2nov"}
OUTPUT_TYPES = ("markdown", "html", "typst", "pdf", "png")
OUTPUT_PATHS = {"output_folder", *(f"{kind}_path" for kind in OUTPUT_TYPES)}
OUTPUT_SWITCHES = {f"dont_generate_{kind}" for kind in OUTPUT_TYPES}


def _check_command(command):
    """Validate the 2.8 options that will be removed before invoking the CLI."""
    for key, value in _mapping(command).items():
        _check_option(key, value)


def _check_option(key, value):
    if key in ("design", "locale"):
        if value is not None:
            raise ValueError("Inline design and locale. Auxiliary files are unsupported.")
    elif key in OUTPUT_PATHS:
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            raise ValueError("Use nonempty strings for RenderCV output paths.")
    elif key in OUTPUT_SWITCHES:
        if not isinstance(value, bool):
            raise ValueError("Use true or false for RenderCV output switches.")
    else:
        raise ValueError("Unknown settings.render_command option. Check the RenderCV 2.8 schema.")


def _check_events(events):
    """Limit nesting before construction and reject YAML indirection."""
    from ruamel.yaml.events import CollectionEndEvent, CollectionStartEvent, DocumentStartEvent, ScalarEvent

    depth = 0
    for count, event in enumerate(events):
        if isinstance(event, CollectionStartEvent):
            depth += 1
        elif isinstance(event, CollectionEndEvent):
            depth -= 1
        if count > 10000 or depth > 32 or (isinstance(event, ScalarEvent) and len(event.value) > 8192):
            raise ValueError("YAML too complex (32 levels, 10000 events, 8192 characters per scalar).")
        if getattr(event, "anchor", None) or getattr(event, "tag", None):
            raise ValueError("Remove YAML anchors, aliases and tags.")
        if isinstance(event, DocumentStartEvent) and (event.version or event.tags):
            raise ValueError("Remove YAML directives.")


def _parse(data):
    from ruamel.yaml import YAML, YAMLError

    try:
        text = data.decode("utf-8")
        _check_events(YAML(typ="safe", pure=True).parse(text))
        try:
            return YAML(typ="safe", pure=True).load(text)
        except ValueError:
            raise ValueError("Invalid YAML scalar. Check dates and numbers.") from None
    except (YAMLError, UnicodeError, OverflowError, RecursionError, TypeError) as exc:
        mark = getattr(exc, "problem_mark", None)
        location = f" at line {mark.line + 1}" if mark else ""
        raise ValueError(f"Invalid UTF-8 YAML{location}. Check syntax, duplicate keys and dates.") from None


# RenderCV deliberately passes Typst through Markdown. Restrict markup before
# invoking it, including mapping keys (section headings) and template fields.
LINK = re.compile(r"\[[^\[\]]+\]\((?:https?://|mailto:|tel:)[^\s\[\]]+\)", re.I)


def _check_text(value, path=()):
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or key == "<<":
                raise ValueError("Use plain string keys in YAML.")
            _check_text(key)
            _check_text(item, path + (key,))
    elif isinstance(value, list):
        for item in value:
            _check_text(item, path)
    elif isinstance(value, str):
        _check_scalar(value, path)


def _check_scalar(value, path):
    if path[:2] == ("design", "colors") and re.fullmatch(r"#[0-9a-fA-F]{3,8}", value):
        return
    if re.search(r'[#"\\]|!\[|\$\$|&(?:quot|lbrack|rbrack|num);', value, re.I):
        raise ValueError("Remove Typst, images, math, literal double quotes, backslashes and # outside hex colors.")
    if re.search(r"[\[\]]", LINK.sub("", value)):
        raise ValueError("Use brackets only in inline HTTP(S), mailto or tel links.")


def _mapping(value):
    if not isinstance(value, dict):
        raise ValueError("Expected a mapping for cv, design, settings and settings.render_command.")
    return value


def _render_input(data: bytes) -> bytes:
    """Prepare only the ephemeral renderer input. The store always gets the original."""
    from ruamel.yaml import YAML

    if len(data) > YAML_LIMIT:
        raise ValueError("YAML exceeds 256 KiB.")
    doc = _mapping(_parse(data))
    cv = _mapping(doc.get("cv"))
    if not cv or cv.get("photo") is not None:
        raise ValueError("Provide a nonempty cv without photo references.")
    if cv.get("sections") is not None and not isinstance(cv["sections"], dict):
        raise ValueError("cv.sections must map each section title to a list of entries.")
    theme = _mapping(doc.get("design", {})).get("theme", "classic")
    if not isinstance(theme, str) or theme not in THEMES:
        raise ValueError("Choose a built-in RenderCV 2.8 theme.")
    settings = _mapping(doc.get("settings", {}))
    if "render_command" not in settings:
        _check_text(doc)
        return data

    # Never resolve or pass through output paths, even if they look safe.
    _check_command(settings.pop("render_command"))
    _check_text(doc)
    yaml = YAML(typ="safe", pure=True)
    yaml.sort_base_mapping_type_on_output = False
    stream = io.StringIO()
    yaml.dump(doc, stream)
    return stream.getvalue().encode("utf-8")


def _environment(folder):
    # The 2.8 CLI otherwise starts a background version check even for --quiet.
    cache = folder / "Library" / "Caches" if sys.platform == "darwin" else folder
    # The bundled rendercv Typst template unconditionally imports this package.
    archive = (Path(__file__).parent / "vendor/fontawesome-0.6.0.tar.gz").read_bytes()
    if hashlib.sha256(archive).hexdigest() != "31374c788d6850c7fd3da742a67e8a753e5644fa0c677b845f75be8aa488380c":
        raise ValueError("Damaged offline icon package. Reinstall swelist.")
    packages = cache / "typst/packages"
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as bundle:
        bundle.extractall(packages / "preview/fontawesome/0.6.0", filter="data")
    (cache / "rendercv").mkdir(parents=True)
    (cache / "rendercv/version_check.json").write_text(json.dumps({"last_check": time.time(), "latest_version": "2.8"}))
    env = {key: str(folder) for key in ("HOME", "TMPDIR", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "XDG_CACHE_HOME")}
    env["TYPST_PACKAGE_CACHE_PATH"] = str(packages)
    if "SYSTEMROOT" in os.environ:
        env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    return env


def render(data: bytes) -> bytes:
    """Use the official CLI for both schema validation and real PDF compilation."""
    try:
        from importlib import metadata

        if metadata.version("rendercv") != "2.8":
            raise ValueError(INSTALL)
        data = _render_input(data)
    except ImportError:
        raise ValueError(INSTALL) from None

    with tempfile.TemporaryDirectory(prefix="swelist-") as tmp:
        folder = Path(tmp).resolve()
        (folder / "input.yaml").write_bytes(data)
        args = [
            sys.executable,
            "-I",
            "-m",
            "rendercv",
            "render",
            "input.yaml",
            "--typst-path",
            "result.typ",
            "--pdf-path",
            "result.pdf",
            "--dont-generate-markdown",
            "--dont-generate-png",
            "--quiet",
        ]
        try:
            result = subprocess.run(
                args,
                cwd=folder,
                env=_environment(folder),
                timeout=30,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired:
            raise ValueError("RenderCV timed out after 30s. Simplify the document.") from None
        pdf = folder / "result.pdf"
        if result.returncode or pdf.is_symlink() or not pdf.is_file():
            raise ValueError(
                "RenderCV 2.8 failed. Check fields against the v2.8 schema and remove unsupported markup. " + INSTALL
            )
        if pdf.stat().st_size > FILE_LIMIT:
            raise ValueError("Rendered PDF exceeds 16 MiB.")
        content = pdf.read_bytes()
        if not content.startswith(b"%PDF-") or not content.rstrip().endswith(b"%%EOF"):
            raise ValueError("RenderCV did not produce a complete PDF.")
        return content
