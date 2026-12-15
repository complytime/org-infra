# SPDX-License-Identifier: Apache-2.0
"""Execute the CRAP workflow's comparison and enforcement shell with fixture reports."""

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.conftest import GitHubActionsLoader

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = PROJECT_ROOT / ".github/workflows/reusable_crapload_analysis.yml"
COMPARISON_SCRIPT = PROJECT_ROOT / "scripts/compare-crapload.sh"
SUMMARY = {"crapload": 2, "gaze_crapload": 1}
INVALID_COMPARISONS = [
    {},
    {"comparison": None},
    {"comparison": {}},
    {"comparison": {"passed": None}},
    {"comparison": {"passed": "true"}},
    {"comparison": {"passed": "false"}},
    {"comparison": {"passed": 0}},
    {"comparison": {"passed": 1}},
    {"comparison": {"passed": {}}},
    {"comparison": {"passed": []}},
    {"comparison": []},
    {"comparison": "true"},
]


@pytest.mark.parametrize("has_baseline", ["", "yes", "TRUE"])
def test_comparison_consumer_rejects_invalid_baseline_presence(
    tmp_path: Path, has_baseline: str
) -> None:
    output_path = tmp_path / "github-output"
    result = subprocess.run(
        ["bash", str(COMPARISON_SCRIPT), str(tmp_path / "unused.json"), has_baseline],
        env={**os.environ, "GITHUB_OUTPUT": str(output_path)},
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert result.returncode != 0
    assert "Baseline presence must be" in result.stderr
    assert not output_path.exists()


@pytest.fixture
def workflow() -> dict[str, Any]:
    """Load the production shell and output mappings rather than copying their logic."""
    return yaml.load(WORKFLOW_PATH.read_text(encoding="utf-8"), Loader=GitHubActionsLoader)


def _run_step(
    workflow: dict[str, Any],
    step_name: str,
    directory: Path,
    environment: dict[str, str],
) -> subprocess.CompletedProcess[str]:
    """Run a workflow step with its fixed temporary paths isolated to this test."""
    steps = workflow["jobs"]["crapload-analysis"]["steps"]
    step = next(step for step in steps if step["name"] == step_name)
    shell = step["run"].replace("/tmp/", f"{directory}/")
    shell = shell.replace(".workflow-scripts/scripts/", f"{PROJECT_ROOT}/scripts/")
    return subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", shell],
        cwd=directory,
        env={**os.environ, **environment},
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


def _compare(
    workflow: dict[str, Any],
    directory: Path,
    report: str,
    *,
    baseline_content: str | None = "{}",
    gaze_exit_code: int = 0,
) -> tuple[subprocess.CompletedProcess[str], dict[str, str]]:
    """Stub only Gaze, then execute the actual comparison with Bash and jq."""
    baseline = directory / "baseline.json"
    if baseline_content is not None:
        baseline.write_text(baseline_content, encoding="utf-8")
    report_path = directory / "report.json"
    report_path.write_text(report, encoding="utf-8")
    output_path = directory / "github-output"
    output_path.touch()
    gaze = directory / "gaze"
    gaze.write_text(
        '#!/usr/bin/env bash\ncat "$GAZE_REPORT"\nexit "$GAZE_EXIT_CODE"\n',
        encoding="utf-8",
    )
    gaze.chmod(0o755)
    result = _run_step(
        workflow,
        "Compare against baseline",
        directory,
        {
            "PATH": f"{directory}{os.pathsep}{os.environ['PATH']}",
            "BASELINE": str(baseline),
            "PKGS": "./...",
            "COVERPROFILE": "coverage.out",
            "GAZE_VERSION": "fixture",
            "GITHUB_OUTPUT": str(output_path),
            "GAZE_REPORT": str(report_path),
            "GAZE_EXIT_CODE": str(gaze_exit_code),
        },
    )
    outputs = dict(line.split("=", 1) for line in output_path.read_text().splitlines())
    return result, outputs


@pytest.mark.parametrize(
    ("passed", "gaze_exit_code", "expected_status", "enforcement_exit_code"),
    [(True, 0, "pass", 0), (False, 1, "fail", 1), (False, 0, "fail", 1)],
)
def test_boolean_comparison_reaches_outputs_and_enforcement(
    workflow: dict[str, Any],
    tmp_path: Path,
    passed: bool,
    gaze_exit_code: int,
    expected_status: str,
    enforcement_exit_code: int,
) -> None:
    """A comparison failure must survive Gaze's exit suppression and fail the gate."""
    report = {
        "summary": SUMMARY,
        "comparison": {
            "passed": passed,
            "regressions": 0,
            "improvements": 2,
            "new_violations": 0 if passed else 1,
        },
    }
    result, outputs = _compare(
        workflow, tmp_path, json.dumps(report), gaze_exit_code=gaze_exit_code
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert outputs == {
        "status": expected_status,
        "crapload_count": "2",
        "gaze_crapload_count": "1",
        "regressions_count": "0",
        "improvements_count": "2",
    }
    job = workflow["jobs"]["crapload-analysis"]
    assert job["outputs"]["status"] == "${{ steps.compare.outputs.status }}"
    assert workflow["on"]["workflow_call"]["outputs"]["status"]["value"] == (
        "${{ jobs.crapload-analysis.outputs.status }}"
    )
    enforcement_step = next(step for step in job["steps"] if step["name"] == "Enforce threshold")
    assert enforcement_step["env"]["STATUS"] == "${{ steps.compare.outputs.status }}"
    enforcement = _run_step(workflow, "Enforce threshold", tmp_path, {"STATUS": outputs["status"]})
    assert enforcement.returncode == enforcement_exit_code
    assert ("CRAP load check passed." in enforcement.stdout) is passed
    assert ("::error::CRAP load check failed." in enforcement.stdout) is not passed


@pytest.mark.parametrize("comparison", INVALID_COMPARISONS)
def test_baseline_requires_boolean_comparison(
    workflow: dict[str, Any], tmp_path: Path, comparison: dict[str, Any]
) -> None:
    """Missing or malformed comparison status must never produce a passing output."""
    report = {"summary": SUMMARY, **comparison}
    result, outputs = _compare(workflow, tmp_path, json.dumps(report))

    assert result.returncode != 0
    assert "::error::" in result.stdout
    assert "boolean comparison.passed" in result.stdout
    assert outputs == {}


@pytest.mark.parametrize("report", ["", "not json", "{}", '{"summary": null}'])
def test_invalid_report_fails_before_outputs(
    workflow: dict[str, Any], tmp_path: Path, report: str
) -> None:
    """Preserve the existing invalid-report guard independently of comparison validation."""
    result, outputs = _compare(workflow, tmp_path, report, gaze_exit_code=1)

    assert result.returncode != 0
    assert "gaze crap produced invalid or empty JSON output." in result.stdout
    assert outputs == {}


@pytest.mark.parametrize("baseline_content", [None, ""])
@pytest.mark.parametrize("comparison", [{}, {"comparison": {"passed": False}}])
def test_no_baseline_preserves_informational_pass(
    workflow: dict[str, Any],
    tmp_path: Path,
    baseline_content: str | None,
    comparison: dict[str, Any],
) -> None:
    """Absent and empty baselines retain the existing non-enforcing policy."""
    result, outputs = _compare(
        workflow,
        tmp_path,
        json.dumps({"summary": SUMMARY, **comparison}),
        baseline_content=baseline_content,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert outputs["status"] == "pass"
    assert outputs["regressions_count"] == "0"
    assert outputs["improvements_count"] == "0"
