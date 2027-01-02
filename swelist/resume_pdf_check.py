"""Optional local PDF checks. No document text is printed or sent anywhere."""

import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path

from swelist.resume_bundle import MANIFEST_LIMIT, _read_regular

TEXT_LIMIT = 1024 * 1024
PDF_NAME = "submitted.pdf"
POPPLER = "Install the local Poppler utilities (pdfinfo and pdftotext) for optional PDF checks."


def _normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).split())


def _run(command, args, folder, output):
    executable = shutil.which(command)
    if executable is None:
        raise ValueError(POPPLER)
    env = {key: str(folder) for key in ("HOME", "TMPDIR", "TEMP", "TMP", "USERPROFILE")}
    env.update({"LANG": "C", "LC_ALL": "C"})
    if "SYSTEMROOT" in os.environ:
        env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    try:
        with output.open("wb") as target:
            result = subprocess.run(
                [executable, *args],
                cwd=folder,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=target,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
    except subprocess.TimeoutExpired:
        raise ValueError("PDF inspection timed out. Check the file locally.") from None
    if result.returncode:
        raise ValueError("PDF inspection failed. Check the file locally.")
    try:
        return _read_regular(output, TEXT_LIMIT).decode("utf-8", errors="replace")
    except ValueError:
        raise ValueError("PDF inspection produced empty or excessive output.") from None


def verify_pdf(data, max_pages=None, expect_text=None):
    """Inspect the exact submitted PDF only, optionally checking user-provided phrases."""
    if max_pages is not None and max_pages < 1:
        raise ValueError("Use a positive page limit.")
    if not data.startswith(b"%PDF-"):
        raise ValueError("Optional PDF checks require a submitted PDF.")
    expected = []
    if expect_text is not None:
        try:
            expected = [_normalize(line) for line in _read_regular(expect_text, MANIFEST_LIMIT).decode("utf-8").splitlines()]
        except UnicodeError:
            raise ValueError("Expected text must be UTF-8.") from None
        expected = [line for line in expected if line]
        if not expected:
            raise ValueError("Expected text must contain at least one nonblank phrase.")
    with tempfile.TemporaryDirectory(prefix="swelist-verify-") as tmp:
        folder = Path(tmp).resolve()
        (folder / PDF_NAME).write_bytes(data)
        info = _run("pdfinfo", [PDF_NAME], folder, folder / "info")
        pages = re.search(r"^Pages:\s+(\d+)\s*$", info, flags=re.MULTILINE)
        if pages is None or int(pages[1]) < 1:
            raise ValueError("Could not determine the PDF page count.")
        count = int(pages[1])
        if max_pages is not None and count > max_pages:
            raise ValueError(f"PDF has {count} pages, exceeding the limit of {max_pages}.")
        if expected:
            text = _normalize(_run("pdftotext", ["-enc", "UTF-8", PDF_NAME, "-"], folder, folder / "text"))
            missing = sum(phrase not in text for phrase in expected)
            if missing:
                raise ValueError(f"{missing} expected phrase(s) not recovered from the submitted PDF.")
    return {"pages": count, "expected_phrases_checked": len(expected)}
