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

Install dependencies only for the area you are changing. The [CI workflow](.github/workflows/ci.yml) uses Python 3.12 and installs dependencies from locked, hashed wheels.

## Work on Python code

Create and activate a virtual environment, then install the requirements for the code you are changing.

```sh
python3.12 -m venv venv
source venv/bin/activate
python -m pip install --only-binary :all: --require-hashes -r .github/requirements-ci.txt
```

For the full résumé rendering and archive tests, CI also installs the following dependencies on Ubuntu 24.04. This lock file targets Linux x86-64.

```sh
python -m pip install --only-binary :all: --require-hashes -r .github/requirements-resume.txt
```

Run the relevant Python tests with `pytest`. CI checks dependencies, runs the full suite with coverage and compiles the Python files.

```sh
python -m pip check
python -m pytest --cov-report=xml
python -m compileall -q swelist tests
```

If a check fails, include the failure and its context in the pull request.

## Work on the documentation site

The static site lives under `docs/`. Run `python -m pytest tests/test_landing.py` to check the landing page and its command examples.

## Pull requests

1. Rebase or merge the current `main` branch before requesting review, and resolve conflicts locally.
2. Keep changes scoped and use a clear title, such as `fix: handle expired sessions` or `chore(deps): update package`.
3. Explain what changed, why it changed, and the commands or manual steps used to verify it.
4. Link related issues and add screenshots for visual changes when useful.
5. Confirm generated files are intentional and remove local build output or unrelated edits.
6. Respond to review feedback and ensure required CI checks pass before merging.

Follow the [pull request checks](AGENTS.md#pull-request-checks) for hosted SonarQube analysis and required CI checks.

## Style and safety

- Follow the conventions already used in the touched directory.
- Prefer small, readable changes with useful error handling.
- Include tests or a clear verification procedure for behavior changes.
- Protect user data and do not run changes against production data during local development.
- Do not commit dependency or generated-file changes unrelated to your contribution.
