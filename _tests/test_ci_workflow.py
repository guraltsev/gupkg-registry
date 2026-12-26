"""Cover the CI workflow's safety properties: Windows runner, read-only token, no secrets, no publishing.

Behavior covered: ``.github/workflows/validate.yml`` runs on ``windows-latest``, grants only
``contents: read``, uses no secret, never checks out with stored credentials, uses no
``pull_request_target`` trigger, never commits or pushes, and runs the package checker, the registry
rules and the registry's own tests (which include the tracker tests) with gupkg's code taken from ``GUPKG_REPO``.
Real: the workflow file, read as text (no YAML library is needed or assumed). Out of scope: running
it on GitHub.
"""

from __future__ import annotations

import re

import pytest

from _tests.conftest import REGISTRY_ROOT

WORKFLOW = (REGISTRY_ROOT / ".github" / "workflows" / "validate.yml").read_text(encoding="utf-8")


def test_the_workflow_runs_on_a_windows_runner() -> None:
    """Every job runs on ``windows-latest`` and no other runner is named."""
    assert re.findall(r"(?m)^\s*runs-on:\s*(\S+)", WORKFLOW) == ["windows-latest"]


def test_the_token_is_read_only() -> None:
    """The only permission is ``contents: read`` and nothing grants write access."""
    assert re.search(r"(?m)^permissions:\n  contents: read\n", WORKFLOW)
    assert not re.search(r":\s*write\b", WORKFLOW)


@pytest.mark.parametrize(
    "forbidden",
    [
        pytest.param(r"secrets\.", id="secrets"),
        pytest.param(r"pull_request_target", id="pull_request_target"),
        pytest.param(r"git\s+(push|commit)", id="git-push-or-commit"),
        pytest.param(r"--auto-push", id="auto-push"),
        pytest.param(r"GITHUB_TOKEN", id="token-variable"),
    ],
)
def test_the_workflow_never_uses(forbidden: str) -> None:
    """The workflow contains no secret, no privileged trigger and no way to publish."""
    assert not re.search(forbidden, WORKFLOW)


def test_every_checkout_drops_its_credentials() -> None:
    """Each ``actions/checkout`` step sets ``persist-credentials: false``."""
    assert WORKFLOW.count("actions/checkout@") == WORKFLOW.count("persist-credentials: false") >= 2


def test_the_workflow_runs_every_check_the_issue_requires() -> None:
    """Package checker over all packages, the registry rules and the registry tests (which include the trackers) all run."""
    for command in ("_tools/pkg_check.py --all", "_tools/registry_tool.py validate", "pytest -q _tests"):
        assert command in WORKFLOW


def test_the_workflow_runs_no_test_of_gupkg_and_tells_each_step_that_runs_gupkg_code_where_it_is() -> None:
    """The tests all live in this repository; the gupkg checkout supplies code only, and every step that runs Python from this repository gets `GUPKG_REPO`."""
    assert "gupkg/tests" not in WORKFLOW
    steps = re.split(r"(?m)^      - name: ", WORKFLOW)[1:]
    running_gupkg_code = [step for step in steps if re.search(r"(?m)^        run: python (_tools/|-m pytest)", step)]

    assert len(running_gupkg_code) >= 3
    assert [step.splitlines()[0] for step in running_gupkg_code if "GUPKG_REPO: ${{ github.workspace }}/_gupkg" not in step] == []


def _run_blocks() -> list[str]:
    """Return the body of every ``run:`` step of the workflow (a one-line value or the indented block under ``run: |``)."""
    lines = WORKFLOW.splitlines()
    blocks: list[str] = []
    for index, line in enumerate(lines):
        match = re.match(r"^(\s*)run:\s*(.*)$", line)
        if not match:
            continue
        indent, rest = len(match.group(1)), match.group(2)
        if rest and rest not in ("|", ">", "|-", ">-"):
            blocks.append(rest)
            continue
        body: list[str] = []
        for following in lines[index + 1:]:
            if following.strip() and len(following) - len(following.lstrip()) <= indent:
                break
            body.append(following)
        blocks.append("\n".join(body))
    return blocks


def test_no_expression_is_interpolated_into_a_script() -> None:
    """A ``${{ ... }}`` inside a ``run:`` body would let an input become code; values reach scripts through ``env:`` only."""
    blocks = _run_blocks()

    assert len(blocks) >= 5
    assert [block for block in blocks if "${{" in block] == []
    assert "$env:GUPKG_REF" in "\n".join(blocks)


def test_it_runs_for_the_default_branch_and_pull_requests_only_and_by_hand() -> None:
    """A pull request branch is not validated twice: pushes are limited to ``main``, pull requests and manual runs have their own triggers."""
    assert re.search(r"(?m)^  push:\n    branches: \[main\]\n", WORKFLOW)
    assert re.search(r"(?m)^  pull_request:\n", WORKFLOW) and re.search(r"(?m)^  workflow_dispatch:\n", WORKFLOW)


def test_the_checkout_of_the_checker_takes_a_ref_and_explains_a_failure() -> None:
    """The ref is an input (default ``main``); a failed checkout of it ends in a message that says what to do."""
    assert "gupkg_ref:" in WORKFLOW and "default: main" in WORKFLOW
    assert "ref: ${{ inputs.gupkg_ref || 'main' }}" in WORKFLOW
    assert "continue-on-error: true" in WORKFLOW and "Could not check out" in WORKFLOW


def test_the_actions_are_pinned_by_full_version_tag_and_pip_is_cached() -> None:
    """Every action names an exact version (not a moving major tag) and the Python setup caches pip."""
    uses = re.findall(r"(?m)^\s*uses:\s*(\S+)", WORKFLOW)
    assert uses and all(re.fullmatch(r"[\w./-]+@v\d+\.\d+\.\d+", name) for name in uses), uses
    assert "cache: pip" in WORKFLOW
