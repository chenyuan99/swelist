---
name: Swelist — Tech Internship & Job Tracker
description: Find tech jobs, track applications, assemble role-specific résumés from an achievement bank, version résumés offline, render RenderCV PDFs and recover submitted files.
summary: >
  Use swelist to browse software engineering internships and new-graduate
  positions sourced live from SimplifyJobs, filtered by location and
  timeframe. Track every job application you have submitted in a local
  SQLite database — add entries, mark statuses as in progress, rejected,
  or done, add notes, and export your full pipeline as JSON or CSV.
  Reuse verified achievements and named role recipes to assemble résumé drafts.
  Manage résumé versions locally and render PDFs from native RenderCV YAML.
  Includes an AI writing assistant (jobgpt) for generating behavioral
  interview answers in STAR format, compelling "why this company"
  responses, and general career advice. Works offline for tracking;
  no account, API key, or subscription required.
version: 0.1.13
homepage: https://pypi.org/project/swelist/
author: Yuan Chen
repository: https://github.com/chenyuan99/swelist
keywords:
  - internship
  - new-grad
  - job-search
  - job-tracker
  - tech-jobs
  - software-engineering
  - application-tracker
  - sqlite
  - resume-history
  - achievement-bank
  - resume-recipes
  - rendercv
  - career
  - job-listings
  - simplify-jobs
  - job-finder
  - swe-jobs
  - cs-internship
tags:
  - career
  - productivity
  - job-search
category: career
metadata:
  openclaw:
    emoji: "💼"
    requires:
      bins: ["swelist"]
    install:
      - id: uv
        kind: uv
        package: swelist
        bins: ["swelist"]
        label: "Install swelist (uv)"
---

# swelist

`swelist` is a job-seeker CLI for finding software engineering internships and new-grad positions in real time, plus a local SQLite tracker for every application — no account, no API key, no subscription required. It pulls live data from SimplifyJobs, filters by role, location, and timeframe, and pairs with an AI writing assistant (`jobgpt`) for interview prep.

------------------------------------------------------------------------

## When to Use This Skill

Trigger when the user asks to:

- Find or browse internship openings ("show me tech internships this week", "any CS internships remote?")
- Search for new-grad software engineering jobs ("new grad SWE jobs in NYC", "entry-level software engineer positions")
- Filter job listings by location, company, or recency ("jobs in Seattle last 7 days", "remote internships last month")
- Build a reusable achievement/project bank and assemble role-specific résumé recipes
- Tailor a draft by selecting existing verified achievements by stable ID, not inventing claims
- Save, restore, compare or render résumé versions and look up submitted files
- Track a job application locally ("add Amazon SDE intern to my tracker", "log this application")
- Update or check an application status ("mark Stripe offer as done", "set Google to rejected")
- List or export tracked applications ("show all my applications", "export tracker as JSON")
- Get AI interview prep answers ("why do you want to work at Meta?", "STAR answer for conflict question")
- Get general career advice via jobgpt ("how do I negotiate salary?", "tips for my first internship")

Keywords: `achievement bank`, `resume recipe`, `assemble resume`, `tailor resume`, `resume versions`, `RenderCV`, `which résumé did I send`, `find internships`, `new grad jobs`, `job listings`, `job search`, `application tracker`, `track my application`, `update application status`, `swelist`, `job search CLI`, `software engineer jobs`, `tech internship`, `interview prep`, `STAR answer`, `why this company`

------------------------------------------------------------------------

## Tool Identity

-   **Name:** swelist
-   **Type:** Command-Line Interface (CLI)
-   **Language:** Python
-   **Distribution:** PyPI
-   **Execution Model:**
    -   `swelist save <role>:<id>` — writes one bookmark to OfferPlus only on explicit request. Read OFFERPLUS_API_KEY from the environment and never print it. Use the exact identifier from search results.
    -   `swelist run` — stateless, read-only (fetches live data, no local state)
    -   `swelist jobgpt` — stateless (calls OpenAI API, no local state)
    -   `swelist resume bank init` — creates a fictional starter JSON bank at a new path; never overwrites a bank.
    -   `swelist resume bank list` and `swelist resume assemble --recipe NAME` — read local bank, list selected facts or preview deterministic YAML; `--output` writes a new draft only. No tracker changes or external calls.
    -   `swelist resume save VERSION FILE` — saves a local snapshot in the tracker database. Use `swelist resume` for versioning and submission history.
    -   `swelist tracker` — stateful (reads/writes local SQLite at `~/.offerplus/applications.db`)

------------------------------------------------------------------------

## Purpose

`swelist` is a job-seeker CLI with the following subcommand groups:

-   **`swelist run`** — retrieves recently added technology internship and
    new‑graduate job postings from curated public GitHub repositories and
    renders them in a predictable, text-based format.
-   **`swelist jobgpt`** — AI-powered writing assistant for interview prep
    (behavioral answers, "why this company", general career Q&A).
-   **`swelist resume`** — private achievement banks, deterministic role recipes, local résumé versions, RenderCV PDFs and submission history.
-   **`swelist tracker`** — local SQLite application tracker; add, update,
    query, list, and export job applications without any external account.

It is optimized for: automation pipelines, periodic polling agents, and
human-in-the-loop job search workflows.

------------------------------------------------------------------------

## Data Sources

-   SimplifyJobs / Summer2027-Internships
-   SimplifyJobs / New-Grad-Positions

Listing search fetches data live. Local tracker and résumé commands work offline.

------------------------------------------------------------------------

## Installation

Run `swelist resume --help` to check the active executable. Older installations
can lack the command even if a cached skill mentions it. For snapshots, use
`python -m pip install --upgrade 'swelist>=0.1.13'`. For RenderCV 2.8, use
`python -m pip install --upgrade 'swelist[resume]>=0.1.13'` in a Python 3.12+
virtual environment. Recheck help in that environment.

If the release is unavailable, use a fresh checkout of [Swelist main](https://github.com/chenyuan99/swelist/tree/main)
that contains `swelist/resume.py` (and `swelist/resume_bank.py` for recipes). From its root, this Bash fallback installs
the locked build and rendering dependencies and builds the local package.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary :all: --require-hashes -r .github/requirements-ci.txt -r .github/requirements-resume.txt
python -m pip install --no-index --no-deps --no-build-isolation '.[resume]'
python -m pip check
swelist resume --help
```

------------------------------------------------------------------------

## Listing search

``` bash
swelist run [--role ROLE] [--timeframe TIMEFRAME] [--location LOCATION]
```

These flags apply to `swelist run`. Other commands take their own arguments.

------------------------------------------------------------------------

## Parameters

### --role

Controls which category of jobs to retrieve.

  Value        Meaning
  ------------ ----------------------------
  internship   Internship roles (default)
  newgrad      New‑graduate roles

Example:

``` bash
swelist run --role newgrad
swelist run --role internship --timeframe lastweek --location "Seattle, Remote"
```

------------------------------------------------------------------------

### --timeframe

Controls recency filtering.

  Value       Time Window
  ----------- ---------------
  lastday     Last 24 hours
  lastweek    Last 7 days
  lastmonth   Last 30 days

Example:

``` bash
swelist run --timeframe lastweek
swelist run --role newgrad --timeframe lastmonth --location "New York, Boston"
```

------------------------------------------------------------------------

### --location

Filters job postings by geographic location.

  Input                            Meaning
  -------------------------------- --------------------------------------------------
  Single location                  `Canada` or `Toronto`
  Multiple locations (comma-separated) `"Boston, New York, Remote"`
  State code (2-letter)            `CA` matches "San Francisco, CA"

Example:

``` bash
swelist run --location Toronto
swelist run --location "Boston, New York, Remote"
swelist run --role newgrad --timeframe lastweek --location "San Francisco, Remote"
swelist run --role internship --timeframe lastmonth --location CA
```

------------------------------------------------------------------------

## Assemble from a private achievement bank

Use the achievement bank for reusable facts and explicit role recipes instead of
copying a résumé for each role. Run in a private directory. The starter is entirely
fictional; replace it with verified facts rather than retaining example claims.

First capability-check the installed executable: `swelist resume bank --help` and
`swelist resume assemble --help`. Bank/recipe commands are available in Swelist 0.1.13 or later; PyPI 0.1.12 predates them.
A cached or updated skill does not prove availability. If missing, install `swelist>=0.1.13` or use the locked checkout installation above
(with the user's authorization). Recheck help before using them, and do not invent
a successful command result. Basic bank/assemble needs no renderer; save/render
for YAML requires the optional RenderCV extra.

```bash
swelist resume bank init
# Edit resume-bank.json: stable entry/achievement IDs, tags, private evidence and recipes.
swelist resume bank list --tag python
swelist resume assemble --recipe backend
swelist resume assemble --recipe backend --output backend.yaml
```

Pass `--bank PATH` to list/assemble a different bank. Reuse the existing private
bank rather than initializing over it. In schema version 1, `cv` contains stable
profile fields, `entries` contain education, experience, projects or other RenderCV
entry fields, and `recipes` select entry IDs and ordered achievement IDs.
Each achievement belongs to exactly one entry. Reuse its stable ID when improving
wording; never derive identity from the current text or array position.
A recipe must select the owning entry and explicit achievement IDs, with no
duplicates; omit unrelated entries and never copy an employer bullet into a second
project entry. Human-readable tags are exact case-insensitive filters, not IDs.

Inspect relevant achievements only (e.g., filter by tag), resolve the requested
role against verified text, then propose or edit the recipe locally. Do not invent
metrics, experience or evidence, or treat a fictional starter as real facts.
Never paste a full personal bank or its private evidence into chat, external AI
tools, public repositories, prompts or employer forms. Evidence is omitted from
listing and assembly by the CLI but remains in the JSON bank itself.

Preview without `--output`, write only to a new path, and review selected content
before using the existing save/render workflow below. Assembly is deterministic,
local and does not write the tracker or claim a submission. RenderCV validates the
YAML and produces the version for review; don't claim layout or an ATS score from
the bank alone. Save immutable versions before sharing and record the exact artifact
only after a verified employer submission. Do not regenerate a historical artifact.

## Local résumé versions

Check `swelist resume --help` before starting. If the command or renderer is
missing, see [Installation](#installation). The base install stores UTF-8
`.txt` and `.md` files and exact `.pdf` and `.docx` snapshots without conversion.
Importing, saving or rendering native `.yaml` or `.yml` needs the `resume` extra.
Use [self-contained YAML](https://github.com/chenyuan99/swelist/blob/main/README.md#storage-and-supported-inputs)
with built-in themes. Exports keep output settings. Swelist ignores them when rendering.

**Save and plan.** Run both Bash examples in the same shell, starting in an
empty private directory. The example uses synthetic data.
For real work, use the [configured SQLite path](https://github.com/chenyuan99/swelist/blob/main/skills/profile.md#tracker-backend)
on every command and reuse the exact tracker name if the application exists.

```bash
db=demo.db
job="Example — Developer"
swelist resume init --output cv.yaml --db "$db"
swelist resume import base cv.yaml --db "$db"
swelist resume restore base draft.yml --db "$db"
# In your editor, change cv.name in draft.yml to Jordan Example.
swelist resume save tailored draft.yml --db "$db"
swelist resume list --db "$db"
swelist resume diff base tailored --db "$db"
swelist resume export tailored portable.yaml --db "$db"
swelist resume render tailored tailored.pdf --db "$db"
swelist tracker add "$job" --db "$db"
swelist resume link tailored "$job" --company Example --db "$db"
swelist resume history --version tailored --db "$db"
# This next query returns no rows until a submission has been recorded.
swelist resume history --company Example --submissions --db "$db"
```

`import` and `save` create immutable versions. Use a new name for each edit.
`restore` and `export` copy the original bytes. Choose unused paths for every
output. A link is a plan. Rendering and linking never submit anything.

**Record and recover.** Only record after the user confirms the employer,
application, exact file and actual submission date. In this example they sent
`tailored.pdf` on 2026-01-15. The file must match the saved source or a PDF
rendered for that version. Save an externally edited PDF as a separate version first.

```bash
swelist resume record tailored "$job" tailored.pdf --company Example --date 2026-01-15 --db "$db"
submission_id=$(swelist resume history --application "$job" --version tailored --submissions --db "$db" |
  python -c 'import json, sys; print(json.load(sys.stdin)["id"])')
swelist resume artifact "$submission_id" recovered.pdf --db "$db"
cmp tailored.pdf recovered.pdf
```

`list` and `history` emit JSON lines, newest recorded first. Use the full
employer name for `--company` (case-insensitive). The lookup above
expects one confirmed row. For multiple results, match `submitted_on`, `filename`
and `sha256` before choosing its `id`. Never guess an ID or rerender to recover
a submitted file. Neither linking nor recording changes tracker status or
applied date.

After installation this workflow runs offline with no account, API key or upload.
Keep the unencrypted database, outputs, diffs and history private. Back up the
database itself. Tracker exports omit résumé files and submission history.

## tracker subcommand

The local tracker works independently of Gmail and Notion. Use the user’s
chosen database. If configured, read the SQLite path from
`~/.claude/profile.md` and expand it before passing `--db`. The CLI defaults
to `~/.offerplus/applications.db` and does not read the profile.
For Notion sync, use the [application manager](https://github.com/chenyuan99/swelist/blob/main/skills/job-application-manager/SKILL.md#setup-first-time-use).
Links and submissions need a local tracker entry even if you also use Notion.

``` bash
# Use the same DB_PATH throughout.
swelist tracker init   [--db DB_PATH]
swelist tracker add    "<Company — Role>" --status <S> [--job-id <id>] [--applied-on YYYY-MM-DD] [--db DB_PATH]
swelist tracker update "<Company — Role>" --status <S> [--notes <text>] [--db DB_PATH]
swelist tracker get    "<Company — Role>" [--db DB_PATH]     # JSON; exit 1 + null if not found
swelist tracker list   [--status S] [--company C] [--db DB_PATH]
swelist tracker export [--format csv|json] [--db DB_PATH]
```

For a new database, either `swelist tracker init` or `swelist resume init` creates the applications table.

### tracker add output sample

Input: `swelist tracker add "Stripe — Backend Engineer" --status "In progress" --job-id S789 --applied-on 2026-05-18`

```
Added: Stripe — Backend Engineer → In progress
```

Input (duplicate):

```
Skipped (already exists): Stripe — Backend Engineer
```

### tracker update output sample

Input: `swelist tracker update "Amazon — SDE, AWS" --status "Rejected"`

```
Updated: Amazon — SDE, AWS → Rejected
```

Input (not found):

```
Not found: Acme — Engineer
```

### tracker get output sample

Input: `swelist tracker get "Amazon — SDE, AWS"`

```json
{"name": "Amazon — SDE, AWS", "status": "Rejected", "job_id": "10414382", "applied_on": "2026-05-17", "notes": null, "updated_at": "2026-05-18 01:10:00"}
```

Input (not found) — exits with code 1:

```json
null
```

### tracker list output sample

Input: `swelist tracker list`

```
 Application                                    Status        Job ID      Applied       Updated
 Amazon — Software Development Engineer, AWS    In progress   10414382    2026-05-17    2026-05-17 18:30:00
 Amazon — Software Development Engineer         In progress   3146673     2026-04-21    2026-04-21 20:50:00
 Amazon — Software Development Engineer, Playback Team  Rejected  3083065  2025-12-02  2025-12-02 17:20:00

3 application(s)
```

Input: `swelist tracker list --status "In progress" --company amazon`

```
 Application                                    Status        Job ID      Applied       Updated
 Amazon — Software Development Engineer, AWS    In progress   10414382    2026-05-17    2026-05-17 18:30:00
 Amazon — Software Development Engineer         In progress   3146673     2026-04-21    2026-04-21 20:50:00

2 application(s)
```

### tracker export output sample

Input: `swelist tracker export --format json`

```json
[
  {
    "name": "Amazon — Software Development Engineer, AWS",
    "status": "In progress",
    "job_id": "10414382",
    "applied_on": "2026-05-17",
    "notes": null,
    "updated_at": "2026-05-17 18:30:00"
  },
  {
    "name": "Amazon — Software Development Engineer, Playback Team",
    "status": "Rejected",
    "job_id": "3083065",
    "applied_on": "2025-12-02",
    "notes": null,
    "updated_at": "2025-12-02 17:20:00"
  }
]
```

Input: `swelist tracker export --format csv`

```
name,status,job_id,applied_on,notes,updated_at
Amazon — Software Development Engineer,In progress,3146673,2026-04-21,,2026-04-21 20:50:00
Amazon — Software Development Engineer Playback Team,Rejected,3083065,2025-12-02,,2025-12-02 17:20:00
```

------------------------------------------------------------------------

## Output Contract for `swelist run`

-   Output is written to **STDOUT**
-   Format is **human- and agent-readable plain text**
-   No JSON or structured serialization

### Job Posting Fields

Each job entry contains:

-   Company (string)
-   Title (string)
-   Location (string) — may be a single string or a list
-   Link (URL)

### Realistic output sample

Input: `swelist run --role internship --timeframe lastweek --location "Seattle, Remote"`

```
Welcome to swelist.com
Last updated: Sun May 17 18:42:01 2026
Found 1284 tech internships from Summer2027-Internships
Found 892 new-grad tech jobs from New-Grad-Positions
Sign-up below to receive updates when new internships/jobs are added

Found 3 postings for location 'Seattle, Remote' in TimeFilter.lastweek

Company: Amazon
Title: Software Development Engineer Intern
locations: ['Seattle, WA', 'Remote']
Link: https://www.amazon.jobs/en/jobs/2345678

Company: Microsoft
Title: Software Engineering Intern
locations: ['Redmond, WA', 'Remote']
Link: https://jobs.careers.microsoft.com/us/en/job/1234567

Company: Stripe
Title: Software Engineer, Intern
locations: ['Remote']
Link: https://stripe.com/jobs/listing/software-engineer-intern/9876543
```

### Empty-result output

When no postings match the filters:

```
# No jobs in the selected timeframe:
No postings found in TimeFilter.lastday

# Jobs exist but none match the location:
No postings found for location 'Austin' in TimeFilter.lastday
```

Agents should treat either message as a zero-result signal and not retry with the same flags.

------------------------------------------------------------------------

## Execution Guarantees for `swelist run`

-   No side effects
-   No persistent storage
-   Safe for repeated execution
-   No authentication required

------------------------------------------------------------------------

## Error Behavior for `swelist run`

-   Network issues may raise runtime errors or result in empty output
-   Invalid flags produce CLI usage errors
-   Zero matching jobs produces valid empty result output

------------------------------------------------------------------------

## Environment Requirements for `swelist run`

-   Tested with Python 3.9–3.12
-   Internet access
-   Supported on macOS, Linux, Windows

------------------------------------------------------------------------

## Agent-Oriented Use Cases for `swelist run`

-   Daily polling for new internship postings
-   Weekly new‑grad job aggregation
-   Feeding results into ranking, scoring, or alerting agents
-   Execution via cron, CI pipelines, or autonomous agents
-   Parsing job postings into structured JSON for downstream processing
-   Integration with AI agents for automated job application workflows

------------------------------------------------------------------------

## Known Limitations for `swelist run`

-   No built‑in alerting
-   No local caching
-   No deduplication beyond source data
-   No JSON output format

------------------------------------------------------------------------

## Safety & Compliance for `swelist run`

-   Uses only public data
-   No user tracking
-   No credential usage
-   No scraping of private systems

------------------------------------------------------------------------

## Versioning for `swelist run`

Behavior may evolve with upstream data sources. CLI flags are considered
stable within a major version.

------------------------------------------------------------------------

# jobgpt

This document defines the operational capabilities, invocation contract,
and usage semantics of the `jobgpt` command for AI-powered job application
assistance.

------------------------------------------------------------------------

## Tool Identity

-   **Name:** jobgpt
-   **Type:** Command-Line Interface (CLI)
-   **Language:** Python
-   **Distribution:** Part of swelist package
-   **Execution Model:** Stateless, AI-powered writing assistant

------------------------------------------------------------------------

## Purpose

`jobgpt` is an AI writing assistant that helps job seekers prepare for
interviews and job applications by generating compelling answers and career
advice.

It is optimized for: - Interview preparation - Application materials - Career
guidance

------------------------------------------------------------------------

## Subcommands

### ask

Ask any career or job-search question.

``` bash
swelist jobgpt ask "Your question here"
```

**Parameters:**

-   **question** (positional, required): Any job-search or career question

**Options:**

-   `--model`: OpenAI model to use (default: `gpt-4o`)
-   `--copy`: Copy output to clipboard (flag)

**Example:**

``` bash
swelist jobgpt ask "What should I focus on in my first internship?"
swelist jobgpt ask "How do I negotiate salary?" --copy
```

**Sample output:**

```
╭─ Career Advice ────────────────────────────────────────────────────╮
│                                                                     │
│  Focus on three things in your first internship:                   │
│                                                                     │
│  1. **Shipping something real** — even a small feature that goes   │
│     to production teaches you more than any tutorial.              │
│  2. **Building relationships** — your intern cohort and your       │
│     manager are your longest-lasting professional network.         │
│  3. **Asking good questions** — juniors who ask precise, well-     │
│     researched questions are remembered positively.                │
│                                                                     │
╰─────────────────────────────────────────────────────────────────────╯
```

------------------------------------------------------------------------

### why-company

Generate a compelling answer to "Why do you want to work at [Company]?"

``` bash
swelist jobgpt why-company "Company Name" --background "Your background"
```

**Parameters:**

-   **company** (positional, required): Company name

**Options:**

-   `--background`: Your background summary (optional, recommended)
-   `--model`: OpenAI model to use (default: `gpt-4o`)
-   `--copy`: Copy output to clipboard (flag)

**Example:**

``` bash
swelist jobgpt why-company "Example" --background "I build Python tools"
swelist jobgpt why-company "Example" --background "I build payments APIs" --copy
```

------------------------------------------------------------------------

### behavioral

Generate a STAR-format answer to a behavioral interview question. Only pass
`--resume` if the user explicitly wants to send a text excerpt to OpenAI.
Never automatically attach local résumé files or submission history.

``` bash
swelist jobgpt behavioral "Question here" [--resume path/to/resume.txt]
```

**Parameters:**

-   **question** (positional, required): The behavioral interview question

**Options:**

-   `--resume`: Send up to the first 2,000 characters of a UTF-8 resume file to OpenAI (optional)
-   `--model`: OpenAI model to use (default: `gpt-4o`)
-   `--copy`: Copy output to clipboard (flag)

**Example:**

``` bash
swelist jobgpt behavioral "Tell me about a time you dealt with conflict on a team"
swelist jobgpt behavioral "Describe your biggest failure and how you learned from it" --resume resume.txt --copy
```

**Sample output:**

```
╭─ STAR Answer ───────────────────────────────────────────────────────╮
│                                                                      │
│  **Situation:** During my internship at Acme, our team disagreed    │
│  on the API design for a new service — two engineers wanted REST,   │
│  one pushed for GraphQL.                                            │
│                                                                      │
│  **Task:** As the engineer writing the initial spec, I needed to    │
│  drive us to a decision before our sprint planning the next day.    │
│                                                                      │
│  **Action:** I drafted a one-page trade-off doc comparing latency,  │
│  client complexity, and team familiarity for both options, then     │
│  scheduled a 30-minute sync. I proposed REST with a versioning      │
│  convention that addressed the GraphQL advocate's flexibility       │
│  concerns.                                                          │
│                                                                      │
│  **Result:** We reached consensus in 20 minutes. The service        │
│  shipped on time and has had zero breaking-change incidents in      │
│  six months.                                                        │
│                                                                      │
╰──────────────────────────────────────────────────────────────────────╯
```

------------------------------------------------------------------------

## Output Contract

-   Output is written to **STDOUT**
-   Format is **human-readable markdown** with rich text formatting
-   Organized in clear panels with proper section headers
-   Optimized for reading and copying to clipboard

------------------------------------------------------------------------

## Execution Guarantees

-   Requires OpenAI API key (set via `OPENAI_API_KEY` environment variable)
-   No persistent storage
-   Safe for repeated execution

------------------------------------------------------------------------

## Error Behavior

-   Missing `OPENAI_API_KEY` environment variable produces clear error message
-   Unreadable resumes stop the command before it contacts OpenAI
-   OpenAI request failures and empty responses produce a short error and a nonzero exit code
-   Clipboard failures leave the answer visible and produce a warning

------------------------------------------------------------------------

## Environment Requirements

-   Tested with Python 3.9–3.12
-   Install the optional dependencies with `pip install 'swelist[ai]'`
-   OpenAI API key (`OPENAI_API_KEY`)
-   Internet access for API calls
-   Supported on macOS, Linux, Windows

------------------------------------------------------------------------

## Agent-Oriented Use Cases

-   Preprocessing candidate data for interview coaching bots
-   Generating interview preparation materials at scale
-   Feeding career advice into autonomous career planning agents
-   Integration with resume builders and application workflows

------------------------------------------------------------------------

## Known Limitations

-   Requires OpenAI API key and internet connection
-   Responses vary based on model capability
-   No local caching of responses
-   No built-in follow-up question handling

------------------------------------------------------------------------

## Safety & Compliance

-   Uses only public OpenAI API
-   No data persistence
-   No credential sharing or exposure
-   Respects OpenAI usage policies

------------------------------------------------------------------------

End of document.
