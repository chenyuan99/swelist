# Portable résumé submission archive v1

This local interchange contract is independent of SQLite and of any private résumé
repository. A producer must have confirmed the actual submission before constructing
a receipt. Drafts, planned links and recruiter review are not confirmed employer
submissions. The archive contains personal information; keep real archives private.
Fictional values only appear in this documentation.

A ZIP file has exactly three regular, unencrypted, ZIP_STORED members:
`manifest.json` (UTF-8, up to 64 KiB), `source.bin`, and `submitted.bin`
(each up to 16 MiB; YAML up to 256 KiB). Text and YAML bytes are UTF-8.
The manifest uses these exact fields:

```json
{
  "schema_version": 1,
  "receipt_id": "4a1485a9-c101-4ce8-abae-e2923b4b5b33",
  "application": {
    "name": "Example — Developer",
    "company": "Example",
    "job_id": "EX101"
  },
  "source": {
    "version": "backend-2025-01-02",
    "filename": "original.pdf",
    "sha256": "<SHA-256 of source.bin>",
    "created_at": "2025-01-02 14:00:00"
  },
  "submission": {
    "filename": "sent.pdf",
    "sha256": "<SHA-256 of submitted.bin>",
    "submitted_on": "2025-01-02",
    "recorded_at": "2025-01-02 15:00:00"
  }
}
```

Replace the illustrative digest placeholders with 64 lowercase hexadecimal
characters from the actual bytes. UUIDs are canonical and generated once per
confirmed receipt; never derive identity from the PDF hash or destination
application ID. Retry with the same UUID and content; use a distinct UUID for a
different actual receipt. Dates use ISO calendar days, not guesses; timestamps
use UTC SQLite-style YYYY-MM-DD HH:MM:SS. Job ID may be null. The two members may
contain identical bytes (e.g. an opaque original PDF); if different, source is
YAML and submitted bytes are a complete PDF. No evidence notes, application
status, contact metadata outside original documents, or entire tracker export
are included. Use basename filenames only. ZIP members are never extracted.

`swelist.resume_bundle.pack(manifest, source_bytes, submitted_bytes)` provides a
local Python encoder for other tools; use the CLI to verify and import. A bridge
from an external archive should construct metadata from a verified original
receipt and retain its UUID outside public repositories. The importer does not
authenticate claims in a manifest or prove a PDF was rendered from the YAML;
the origin producer is responsible for that association. It validates byte
integrity, format, schema, size limits, and explicit application mapping.
The destination receipt gets a new local history ID. Conflicting version
labels, job IDs or portable receipt IDs fail transactionally; existing tracker
status and notes are not overwritten. A mapped local application name may be
different from the original label; the UUID and original manifest remain unchanged
on re-export. A retry with modified origin metadata is rejected.

Optional `swelist resume verify receipt.zip --max-pages 1 --expect-text phrases.txt`
checks a trusted submitted PDF using local Poppler tools. Each nonblank UTF-8 line
must be found after Unicode and whitespace normalization. It prints counts and
errors, not private document text. These checks do not authenticate the receipt,
prove reading order, validate every claim, or predict ATS performance.
