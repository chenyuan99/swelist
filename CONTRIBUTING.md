# Contributing to Swelist

Thanks for helping improve Swelist. These instructions cover the main areas of the repository; some features have additional setup requirements described in the [README](README.md).

## Before you start

- Check existing issues and pull requests for related work.
- For a substantial change, open an issue first to discuss the approach.
- Keep each pull request focused and describe user-visible changes, relevant risks, and how you verified them.
- Never commit credentials, access tokens, private user data, or local environment files. Use the applicable `.env.example` file where available.

## Get the code

```sh
git clone https://github.com/chenyuan99/swelist.git
cd swelist
git checkout -b your-change
```

## Work on Python code

Swelist requires Python 3.12 or newer. Use 3.12 to match [CI](.github/workflows/ci.yml). Install Node.js for the offline redirect tests. You don't need API keys. Leave `OPENAI_API_KEY` unset and omit the `ai` extra for offline work.

Use uv 0.14.0. If needed, install the pinned, hash-checked uv wheel in a separate bootstrap environment. These examples use a Unix shell.

```sh
python3.12 -m venv venv
venv/bin/python -m pip install --only-binary :all: --require-hashes -r .github/uv.txt
export PATH="$PWD/venv/bin:$PATH"
```

From the repository root, sync the editable package and development tools into `.venv`. Ruff 0.17.8 checks style, imports, complexity and formatting. Run both checks before pushing.

```sh
uv sync --locked --python 3.12
uv pip check --python .venv/bin/python
uv run --locked ruff check
uv run --locked ruff format --check
uv run --locked python -m compileall -q swelist tests
uv run --locked python -m pytest --cov-report=xml
```

To apply formatting locally, run `uv run --locked ruff format` and review the diff. CI checks formatting without rewriting files.

For the full résumé rendering and archive tests, CI uses Python 3.12 on Ubuntu 24.04 x86-64. Keep the extra and PDF test group on the sync and test commands.

```sh
uv sync --locked --extra resume --group pdf
uv pip check --python .venv/bin/python
uv run --locked --extra resume --group pdf python -m pytest --cov-report=xml
```

### Build and validate distributions

Use a clean `dist/` directory. The default `uv build` builds the sdist first, then the wheel from that sdist. Build offline with the synced backend so no second dependency resolution occurs.

```sh
uv sync --locked
uv build --offline --no-build-isolation
uv run --locked --offline python -m twine check dist/*
```

The PEP 517 backend is `uv_build`, pinned to the same version as uv. The build group locks its wheel for tools that use the PEP 517 interface directly. CI tests the installed wheel outside the checkout with only runtime and résumé dependencies.

### Update dependencies

After changing dependencies or bumping the package version in `pyproject.toml`, run `uv lock`. Keep the build group aligned with `build-system.requires`. Review and commit `uv.lock`. Normal sync and run commands use `--locked` so stale locks fail. Dependency builds are disabled to require wheels. Keep the uv version and bootstrap hashes in `.github/uv.txt` in sync with `tool.uv.required-version`.

The existing Swelist skill uses two pip files for its source-install fallback. Regenerate both from the lock after dependency changes. CI checks these exports for drift.

```sh
uv export --locked --only-group build > .github/requirements-ci.txt
uv export --locked --no-default-groups --no-emit-project --extra resume > .github/requirements-resume.txt
```

If a check fails, include the failure and its context in the pull request.

## Work on the documentation site

The static site lives under `docs/`. Run `uv run --locked python -m pytest tests/test_landing.py` to check the landing page and its command examples.

## Pull requests

1. Rebase or merge the current `main` branch before requesting review, and resolve conflicts locally.
2. Keep changes scoped and use a clear title, such as `fix: handle expired sessions` or `chore(deps): update package`.
3. Explain what changed, why it changed, and the commands or manual steps used to verify it.
4. Link related issues and add screenshots for visual changes when useful.
5. Confirm generated files are intentional and remove local build output or unrelated edits.
6. Respond to review feedback and ensure required CI checks pass before merging.

A push to `main` that changes `skills/**`, including a documentation edit, triggers the [ClawHub workflow](.github/workflows/publish-skills.yml). It runs `clawhub sync --all --bump patch` across all discovered skills independently of CI. Review the publication scope before merging.

Follow the [pull request checks](AGENTS.md#pull-request-checks) for hosted SonarQube analysis and required CI checks.

## Style and safety

- Follow the conventions already used in the touched directory.
- Prefer small, readable changes with useful error handling.
- Include tests or a clear verification procedure for behavior changes.
- Protect user data and do not run changes against production data during local development.
- Do not commit dependency or generated-file changes unrelated to your contribution.
