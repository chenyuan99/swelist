<img src="https://raw.githubusercontent.com/chenyuan99/swelist/main/assets/brand/owlffer-portrait.png" alt="Owl’ffer, the OfferPlus owl on mint" width="150" height="150">

# swelist

Swelist · From the makers of [OfferPlus](https://www.offerplus.io/)

[![CI](https://github.com/chenyuan99/swelist/actions/workflows/ci.yml/badge.svg)](https://github.com/chenyuan99/swelist/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/chenyuan99/swelist/branch/main/graph/badge.svg)](https://codecov.io/gh/chenyuan99/swelist)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![PyPI version](https://badge.fury.io/py/swelist.svg)](https://badge.fury.io/py/swelist)
[![Swelist monthly PyPI downloads](https://img.shields.io/pypi/dm/swelist?label=PyPI%20downloads)](https://pypistats.org/packages/swelist)
[![Python Versions](https://img.shields.io/pypi/pyversions/swelist.svg)](https://pypi.org/project/swelist/)

A CLI tool for job seekers to track tech internships and new-grad positions. Data is sourced from the [Summer2027-Internships](https://github.com/SimplifyJobs/Summer2027-Internships) and [New-Grad-Positions](https://github.com/SimplifyJobs/New-Grad-Positions) repositories.

**[Watch the demo — Which résumé did I send? (1:10)](https://www.offerplus.io/swelist#demo)**

See how Mina finds the exact PDF she sent so she can prepare for her interview.

[![Watch the Swelist demo showing Mina’s interview invitation](https://yuanchen.io/swelist/demo/which-resume.jpg)](https://www.offerplus.io/swelist#demo)

## Features

- Track both internships and new-grad positions
- Filter job postings by time (last day, week, or month)
- Filter job postings by locations
- View company name, job title, location, and application link
- Real-time data from GitHub repositories
- Offline résumé versions, RenderCV PDFs and submission history (`swelist resume`)
- Local SQLite application tracker (`swelist tracker`)
- Export career profile to HTML (`swelist profile`)
- AI-powered interview prep via `swelist jobgpt`

## Installation

The current source requires Python 3.12 or newer. [Swelist 0.1.13 on PyPI](https://pypi.org/project/swelist/0.1.13/)
still declares Python 3.7 or newer. If you use an older interpreter, upgrade to Python 3.12+ and create a fresh
virtual environment before [working from source](CONTRIBUTING.md#work-on-python-code).

To install the published release, run

```bash
pip install swelist
```

## Version résumés offline

Use Python 3.12+ in a virtual environment for native [RenderCV 2.8 YAML](https://github.com/rendercv/rendercv/blob/v2.8/schema.json).
Run `python -m pip install --upgrade 'swelist[resume]>=0.1.12'` and check
`swelist resume --help`. For older installations, see the [source install fallback](https://github.com/chenyuan99/swelist/blob/main/skills/swelist/SKILL.md#installation).
After installation, all `swelist resume` commands work locally without a key, account or network.
Nothing is uploaded, emailed or applied for. The separate `swelist save` and JobGPT commands keep their existing behavior.

Start with your own `.yaml` or `.yml`, the [synthetic example](https://github.com/chenyuan99/swelist/blob/main/tests/fixtures/rendercv/rich.yml),
or create a starter with `swelist resume init --output cv.yaml`.

```bash
swelist resume init
swelist resume import base cv.yaml
swelist resume restore base draft.yml
# Edit draft.yml in your editor, for example change cv.name.
swelist resume save backend draft.yml
swelist resume list
swelist resume diff base backend
swelist resume export backend portable.yaml
swelist resume render backend backend.pdf
```

Import and save both validate YAML with the official renderer before storing a new,
immutable name. Restore and export write the exact saved bytes to a **new** file.
Comments, sections, order, date precision, design, locale and settings stay intact.
Set `current_date: '2026-01-15'` under `settings`
to make time-dependent labels reproducible. Without a fixed date they can change on rerender.
Each distinct rendered PDF is archived by SHA-256.

The base install can also save and restore UTF-8 TXT/Markdown and opaque PDF/DOCX
snapshots. Binary diffs show checksums. These snapshots stay in their original format.
There is no automatic conversion. Only native YAML supports rendering.

### Assemble a role-specific résumé from an achievement bank

Keep a portable, private JSON bank of verified experience, projects and achievements.
Use stable IDs, tags and optional evidence notes; a named recipe selects entries and
ordered achievement IDs without duplicating the underlying facts. Evidence is never
included in the assembled résumé or the achievement list.

Run in a private directory (not a public repository):

```bash
swelist resume bank init
# Replace the fictional examples in resume-bank.json with your verified experience.
swelist resume bank list --tag python
swelist resume assemble --recipe backend
swelist resume assemble --recipe backend --output backend.yaml
swelist resume save backend-v1 backend.yaml
swelist resume render backend-v1 backend.pdf
```

The bank/assemble commands need only the base install and no network, tracker database
or keys. `--bank PATH` selects a different JSON file. `bank init` accepts
`--output PATH`; neither it nor assembly overwrites files. Omitting assembly's
`--output` previews the draft on stdout. The output is JSON syntax compatible with
RenderCV YAML; use the optional `resume` extra and `resume save` for official
schema validation and compilation. An assembled draft is not a confirmed submission.

Schema version 1 contains `cv` (name and optional email, location, phone, website, social networks),
`entries` (stable ID, RenderCV section, entry fields and achievements) and
`recipes` (names mapped to ordered entry/achievement selections). Entry fields
use the RenderCV experience, education, named project or label/details forms.
Each achievement contains a globally unique ID, verified text, printable tag labels (up to 80 characters) and optional
private evidence. A recipe must explicitly choose its achievement IDs; duplicates,
unknown IDs and IDs belonging to another entry fail validation. For an entry without
highlights, choose an empty list. The recipe controls section, entry and bullet
order. Edit the starter bank as JSON; never commit your real bank to a public
repository or include employer-confidential evidence. P0 does not infer or rewrite
achievements, generate AI claims, store a second master in SQLite or track submissions.

### Track the file you actually submitted

```bash
swelist tracker add "Example — Developer"
swelist resume link backend "Example — Developer" --company Example
# Only after submitting that file yourself, supply the actual date.
swelist resume record backend "Example — Developer" backend.pdf --company Example --date 2026-01-15
swelist resume history --company Example --submissions
swelist resume history --application "Example — Developer"
# Set submission_id to the matching submission row’s id before recovering.
swelist resume artifact "$submission_id" recovered.pdf
```

Use the exact local tracker name. A link is a plan. Recording a submission requires
an employer, a past or present calendar date, and a byte match to the source or a PDF
rendered by this command for that version. If you modified the PDF externally, save
that file as its own snapshot first. Neither command changes tracker status or applied date.
List and history emit one JSON object per line. History also supports `--version`.

### Portable application archives (development version)

Export one **confirmed** submission, then inspect or restore it offline on another
computer. Use a trusted private archive, not a public repository or third-party service.
The archive is unencrypted and contains the original source and exact submitted bytes.

```bash
# Use a confirmed history ID from resume history --submissions.
swelist resume bundle export 1 receipt.zip --db source.db
swelist resume verify receipt.zip
# Optional: install local Poppler (pdfinfo and pdftotext) first.
# expected.txt contains one verified phrase per line.
swelist resume verify receipt.zip --max-pages 1 --expect-text expected.txt
# Explicitly map to a destination application; create only if requested.
swelist resume bundle import receipt.zip --application "Example — Developer" --create-application --db destination.db
swelist resume history --submissions --db destination.db
# Recover using the destination history ID, not the source database's ID.
swelist resume artifact 1 recovered.pdf --db destination.db
```

Import does not contact an employer, change an existing application's status or
applied date, render a new PDF, or overwrite a version. An explicitly created
tracker record starts at Not started, with no inferred applied date. Existing
applications must match the archive job ID (including absent IDs). Retrying a
portable receipt ID is idempotent; distinct receipts may have identical submitted
bytes. Earlier local receipts get a stable UUID on their first export. Archive
verification needs no tracker. Hashes detect corruption, not authenticity or
proof of employer receipt. Optional PDF page and supplied-text checks are
performed on the exact submitted PDF, not a rerender; they do not measure ATS
quality. Import is for trusted, previously confirmed receipts only.

The v1 interchange format is a ZIP with exactly three uncompressed members:
`manifest.json`, `source.bin`, `submitted.bin`. The filename and SHA-256 of
both byte members are stored in the manifest. The source may be a supported
opaque snapshot; distinct submitted bytes must be the complete PDF of a YAML
version. See [archive schema and examples](docs/resume-archive.md). Never
extract files from an untrusted archive or treat a checksum as a signature.

### Storage and supported inputs

Every command accepts `--db PATH` after the subcommand. The default is the tracker
at `~/.offerplus/applications.db`. Initialization adds four résumé tables once without
changing existing applications. Older tracker commands ignore those tables.
The database contains unencrypted originals, renders and submission history.
Protect its permissions and back up the entire database, since tracker exports omit
résumés. Keep diffs and history private.

YAML must be self-contained UTF-8 up to 256 KiB, 32 levels, 10,000 parse events and
8,192 characters per scalar. Other files and PDFs are limited to 16 MiB. Use built-in
themes, bundled fonts and inline HTTP(S), mailto or tel links. Remove photos, image
references, custom themes, auxiliary design or locale files, YAML directives,
anchors, aliases, explicit tags, raw Typst, math and unsupported markup (literal
double quotes or backslashes in values, hashes outside hex colors and brackets outside
links). Swelist preserves output paths and switches in `settings.render_command`
but removes that block from the temporary rendering copy. The selected PDF path
is the only output. Rendering runs in a private directory with a 30-second timeout.
Check the linked schema if validation fails. The CLI suppresses raw renderer diagnostics
because they can include personal details.

## Prepare for interviews with JobGPT

Install the optional AI dependencies and set `OPENAI_API_KEY` through your secret manager.

```bash
pip install 'swelist[ai]'
swelist jobgpt why-company Atlas --background "I build search tools"
swelist jobgpt behavioral "Describe a difficult project" --resume resume.txt
swelist jobgpt ask "How can I prepare for a recruiter call?" --copy
```

JobGPT sends your question and any supplied company or background details to OpenAI.
With `--resume`, it sends only the first 2,000 characters of the UTF-8 text file.
Review that excerpt for sensitive details before running the command. An unreadable
resume stops the request. Command arguments may remain in shell history.

Use `--copy` to copy the answer to your system clipboard. If the clipboard is
unavailable, the answer remains visible in the terminal.

## Save a listing to OfferPlus

Run `swelist run --role newgrad` or `swelist run --role internship`. Copy the full
`swelist save newgrad:<id>` or `swelist save internship:<id>` command beside a role.

Create a personal key under [Profile](https://www.offerplus.io/profile) → Agent API Keys.
Set `OFFERPLUS_API_KEY` in your environment through your secret manager. Keep the key
private and revoke it from Profile when finished. It also grants access to your applications.

Only an explicit save sends the selected listing's HTTPS URL, company and title to OfferPlus.
It refreshes the public feed, reuses an existing bookmark on retry and prints links to
[Saved Jobs](https://www.offerplus.io/saved-jobs) and ResumeGPT. Saving never applies for
a job or uploads the local tracker. Searches send no analytics to OfferPlus.

## Usage

### Command Line

Basic usage:
```bash
# Show internship positions from last 24 hours (default)
swelist run

# Show new-grad positions from last 24 hours
swelist run --role newgrad

# Show internship positions from last week
swelist run --role internship --timeframe lastweek

# Show internship positions for Toronto
swelist run --role internship --location Toronto

# Show new-grad positions for last month for Boston and New York
swelist run --role newgrad --timeframe lastmonth --location "Boston, New York"
```

### Options

- `--role`: Choose between `internship` (default) or `newgrad` positions
- `--timeframe`: Filter postings by time period: `lastday` (default), `lastweek`, or `lastmonth`
- `--location`: Filter locations by giving single location: `Canada` or multiple locations `"Boston, Toronto, New York"`

### Application Tracker

Track job applications locally with SQLite — no account required:

```bash
# Initialize (once)
swelist tracker init

# Add applications
swelist tracker add "Amazon — SDE, AWS" --status "In progress" --job-id 10414382 --applied-on 2026-05-17

# Update status
swelist tracker update "Amazon — SDE, AWS" --status "Rejected"

# View all
swelist tracker list
swelist tracker list --status "In progress" --company amazon

# Export
swelist tracker export --format json
swelist tracker export --format csv

# Generate HTML dashboard
swelist tracker report
```

### Career Profile

Export your career profile to a professional HTML page:

```bash
# Generate profile from ~/.claude/profile.md
swelist profile report

# Save to custom location
swelist profile report --output=my-profile.html
```

The HTML file includes:
- Personal info (name, email, LinkedIn, location)
- Career profile (target roles, companies, locations, salary)
- Resume preview
- Integration settings

Review the profile, résumé preview and integration settings before sharing a report.

### Agent Integration

`swelist` can be integrated into AI automation workflows to parse job postings and convert them to structured JSON:

```python
import subprocess
import json

# Get job postings
output = subprocess.run(["swelist", "run", "--role", "internship"], capture_output=True, text=True)

# Parse into structured JSON
jobs = []
current_job = {}
for line in output.stdout.splitlines():
    if line.startswith("Company:"):
        current_job = {"company": line.split(":", 1)[1].strip()}
    elif line.startswith("Title:"):
        current_job["title"] = line.split(":", 1)[1].strip()
    elif line.startswith("Location:"):
        current_job["location"] = line.split(":", 1)[1].strip()
    elif line.startswith("Link:"):
        current_job["link"] = line.split(":", 1)[1].strip()
        jobs.append(current_job)

print(json.dumps(jobs, indent=2))
```

This enables use cases like:
- Automated daily job tracking agents
- Integration with AI writing assistants for application workflows
- Real-time job aggregation pipelines

## Example Output

```
Welcome to swelist.com
Swelist · From the makers of OfferPlus
Last updated: Sun Feb 23 13:03:45 2025
Found 1227 tech internships from Summer2027-Internships
Found 103 new-grad tech jobs from New-Grad-Positions
Sign-up below to receive updates when new internships/jobs are added

Found 15 postings in the last day:

Company: Example Tech
Title: Software Engineering Intern
Location: New York, NY
Link: https://example.com/apply
...
```

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

MIT License
