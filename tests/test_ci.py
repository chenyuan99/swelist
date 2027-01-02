"""Regression checks for locked installs and the release handoff."""

import re
import shlex
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
CI = (ROOT / ".github/workflows/ci.yml").read_text()
RELEASE = (ROOT / ".github/workflows/python-publish.yml").read_text()


def test_ci_installs_only_hashed_wheels():
    commands = [shlex.split(line) for line in (CI + RELEASE).splitlines() if "pip install" in line]
    assert commands
    for command in commands:
        assert "--require-hashes" in command
        assert command[command.index("--only-binary") + 1] == ":all:"
    local = next(command for command in commands if "$RUNNER_TEMP/wheel.txt" in command)
    assert "--no-index" in local
    assert "--no-deps" in local
    assert "--no-default-groups --no-install-project --extra resume" in CI


def test_minimum_python_matches_lint_and_ci():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert project["project"]["requires-python"] == ">=3.12"
    assert project["tool"]["ruff"]["target-version"] == "py312"
    assert '"3.12"' in next(line for line in CI.splitlines() if "python-version: [" in line)
    assert 'python-version: "3.12"' in RELEASE


def test_locked_wheels_and_build_tools():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    uv = project["tool"]["uv"]
    assert uv["no-build"] is True
    assert uv["no-build-isolation-package"] == ["swelist"]
    bootstrap = (ROOT / ".github/uv.txt").read_text().split()
    assert bootstrap[0] == "uv" + uv["required-version"]
    assert any(re.fullmatch("--hash=sha256:[0-9a-f]{64}", arg) for arg in bootstrap)
    assert project["build-system"]["requires"] == project["dependency-groups"]["build"]
    assert project["build-system"]["requires"] == ["uv_build" + uv["required-version"]]
    assert project["build-system"]["build-backend"] == "uv_build"

    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    assert lock["requires-python"] == project["project"]["requires-python"]
    for package in lock["package"]:
        if package["name"] == "swelist":
            assert package["source"] == {"editable": "."}
            continue
        assert package["source"] == {"registry": "https://pypi.org/simple"}
        assert package["wheels"]
        for wheel in package["wheels"]:
            assert re.fullmatch("sha256:[0-9a-f]{64}", wheel["hash"])


@pytest.mark.parametrize("workflow", [CI, RELEASE], ids=["ci", "release"])
def test_workflows_use_locked_uv(workflow):
    assert "--require-hashes -r .github/uv.txt" in workflow
    assert "uv sync --locked --no-build" in workflow
    assert "uv build --offline --no-build-isolation" in workflow
    for line in workflow.splitlines():
        if line.strip().startswith(("uv sync ", "uv run ", "uv export ")):
            assert "--locked" in shlex.split(line)
        if line.strip().startswith("uv sync "):
            assert "--no-build" in shlex.split(line)


def test_coverage_token_is_confined_to_trusted_reporting():
    before, report = CI.split("\n  coverage:\n")
    report, after = report.split("\n  lint:\n")
    assert "secrets." not in before + after
    assert "pull_request_target" not in CI
    assert "needs: test" in report
    assert "permissions: {}" in report
    assert "github.repository == 'chenyuan99/swelist'" in report
    assert "github.event_name == 'push' && github.ref == 'refs/heads/main'" in report
    assert "github.event_name == 'pull_request'" in report
    assert "github.event.pull_request.head.repo.full_name == github.repository" in report
    assert "github.event.pull_request.user.type == 'User'" in report
    assert "github.actor != 'dependabot[bot]'" in report
    assert "github.event.pull_request.author_association" in report
    assert re.findall(r"uses: (.+?)@", report) == ["actions/download-artifact", "codecov/codecov-action"]
    assert report.count("secrets.") == 1
    assert "token: ${{ secrets.CODECOV_TOKEN }}" in report


def test_coverage_handoff_uses_one_raw_report_and_the_tested_commit():
    test, report = CI.split("\n  coverage:\n")
    assert "path: coverage.xml" in test
    assert "archive: false" in test
    assert "if-no-files-found: error" in test
    assert "name: coverage.xml" in report
    assert "skip-decompress: true" in report
    assert "files: coverage.xml" in report
    assert "disable_search: true" in report
    assert "plugins: noop" in report
    assert "fail_ci_if_error: true" in report
    assert "COVERAGE_SHA: ${{ github.event.pull_request.head.sha || github.sha }}" in report
    assert "override_commit: ${{ env.COVERAGE_SHA }}" in report
    assert "override_pr: ${{ github.event.pull_request.number }}" in report


def test_coverage_indexes_only_the_uploaded_commit_without_checkout():
    report = CI.split("\n  coverage:\n")[1].split("\n  lint:\n")[0]
    before_upload, _ = report.split("uses: codecov/codecov-action@")
    assert re.findall(r"^        (git .+)$", before_upload, re.MULTILINE) == [
        "git init --quiet",
        'git fetch --no-tags --depth=1 --filter=blob:none https://github.com/chenyuan99/swelist.git "$COVERAGE_SHA"',
        'git read-tree "$COVERAGE_SHA"',
        "git ls-files --error-unmatch swelist/__init__.py",
    ]


def test_only_release_publisher_can_request_identity():
    build, publish = RELEASE.split("  pypi-publish:", 1)
    assert "id-token:" not in CI + build
    assert "types: [published]" in build
    assert "id-token: write" in publish
    assert "name: pypi" in publish
    assert "name: release-dists" in build
    assert "name: release-dists" in publish
    assert "needs.release-build.outputs.digest" in publish
    assert publish.index('test "$digest" = "$EXPECTED"') < publish.index("pypa/gh-action-pypi-publish@")
    assert "packages-dir: dist/" in publish
    assert "checkout@" not in publish
    assert "uv build" not in publish
