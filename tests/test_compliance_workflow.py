# SPDX-License-Identifier: Apache-2.0
"""Run the compliance workflow's production scripts without live scanning."""

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.conftest import GitHubActionsLoader

WORKFLOW_PATH = Path(__file__).resolve().parents[1] / ".github/workflows/reusable_compliance.yml"
SCAN_STEP = "Scan branch protection rules"
SUMMARY_STEP = "Publish report to GitHub Step Summary"
EVALUATION_STEP = "Evaluate compliance results"
VERDICT_STEP = "Compliance scan verdict"
PASSING_LOG = """\
target:
  name: example/repository
result: Passed
evaluations:
  - name: branch-protection
    result: Passed
"""
FAILING_LOG = PASSING_LOG.replace("Passed", "Failed")


@pytest.fixture
def steps() -> list[dict[str, Any]]:
    """Load the actual reusable workflow, rather than copying its scripts."""
    workflow = yaml.load(WORKFLOW_PATH.read_text(), Loader=GitHubActionsLoader)
    return workflow["jobs"]["github-branch-protection-scan"]["steps"]


def run_step(
    steps: list[dict[str, Any]],
    name: str,
    workspace: Path,
    environment: dict[str, str],
) -> subprocess.CompletedProcess[str]:
    """Execute a production run block with the runner's Bash error handling."""
    step = next(step for step in steps if step["name"] == name)
    return subprocess.run(
        ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", step["run"]],
        cwd=workspace,
        env={
            **os.environ,
            "PATH": f"{Path(sys.executable).parent}:{os.environ.get('PATH', '')}",
            **environment,
        },
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def read_outputs(path: Path) -> dict[str, str]:
    """Read simulated step outputs, including an absent output file."""
    if not path.exists():
        return {}
    return dict(line.split("=", 1) for line in path.read_text().splitlines())


@pytest.mark.parametrize(
    ("scan_exit", "compliance_result", "expected_exit"),
    [
        ("0", "pass", 0),
        ("0", "fail", 1),
        ("1", "pass", 1),
        ("2", "fail", 1),
        ("127", "pass", 1),
        ("", "pass", 1),
        (None, "pass", 1),
        ("invalid", "pass", 1),
        ("0", "none", 1),
        ("0", "invalid", 1),
        ("0", "", 1),
        ("0", "unexpected", 1),
    ],
)
def test_verdict_requires_successful_execution_and_acceptable_policy_results(
    steps: list[dict[str, Any]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    scan_exit: str | None,
    compliance_result: str,
    expected_exit: int,
) -> None:
    """Partial passing evidence and missing scan status must never pass."""
    monkeypatch.delenv("SCAN_EXIT_CODE", raising=False)
    environment = {"COMPLIANCE_RESULT": compliance_result}
    if scan_exit is not None:
        environment["SCAN_EXIT_CODE"] = scan_exit

    result = run_step(steps, VERDICT_STEP, tmp_path, environment)

    assert result.returncode == expected_exit, result.stdout + result.stderr
    if expected_exit:
        assert "::error::" in result.stdout
        assert "Compliance checks passed" not in result.stdout
    else:
        assert "Compliance checks passed" in result.stdout


@pytest.mark.parametrize(
    ("scan_exit", "logs", "policy_result", "expected_exit", "summary_text"),
    [
        (0, [PASSING_LOG], "pass", 0, "Passed"),
        (0, [FAILING_LOG], "fail", 1, "Failed"),
        (0, [PASSING_LOG.replace("Passed", "NotApplicable")], "pass", 0, "NotApplicable"),
        (0, [PASSING_LOG, FAILING_LOG], "fail", 1, "Failed"),
        (1, [PASSING_LOG], "pass", 1, "Operational error"),
        (2, [FAILING_LOG], "fail", 1, "Operational error"),
        (1, [], "none", 1, "No Gemara evaluation logs"),
        (0, [], "none", 1, "No Gemara evaluation logs"),
        (0, ["result: ["], "invalid", 1, "Invalid evaluation log"),
        (0, [""], "invalid", 1, "Invalid evaluation log"),
        (0, ["- Passed\n"], "invalid", 1, "Invalid evaluation log"),
        (0, ["{}\n"], "invalid", 1, "Invalid evaluation log"),
        (0, ["result: Unknown\n"], "invalid", 1, "Invalid evaluation log"),
        (0, ["result: [Passed]\n"], "invalid", 1, "Invalid evaluation log"),
        (0, [PASSING_LOG, "result: ["], "invalid", 1, "Invalid evaluation log"),
        (0, ["result: [", PASSING_LOG], "invalid", 1, "Invalid evaluation log"),
        (0, ["result: [", FAILING_LOG], "invalid", 1, "Invalid evaluation log"),
    ],
)
def test_stub_scan_publishes_evidence_before_final_verdict(
    steps: list[dict[str, Any]],
    tmp_path: Path,
    scan_exit: int,
    logs: list[str],
    policy_result: str,
    expected_exit: int,
    summary_text: str,
) -> None:
    """Drive scan, summary, evaluation, and verdict using real workflow blocks."""
    scanner = tmp_path / "bin/complyctl"
    scanner.parent.mkdir()
    scanner.write_text(
        f"#!{sys.executable}\n"
        "from pathlib import Path\n"
        "scan_dir = Path('.complytime/scan')\n"
        "scan_dir.mkdir(parents=True)\n"
        f"for index, log in enumerate({logs!r}):\n"
        "    (scan_dir / f'evaluation-log-{index}.yaml').write_text(log)\n"
        f"raise SystemExit({scan_exit})\n"
    )
    scanner.chmod(0o755)
    scan_output = tmp_path / "scan-output"
    compliance_output = tmp_path / "compliance-output"
    summary = tmp_path / "step-summary"

    scan = run_step(
        steps,
        SCAN_STEP,
        tmp_path,
        {"GITHUB_OUTPUT": str(scan_output), "POLICY_ID": "ampel-bp", "GITHUB_TOKEN": ""},
    )
    assert scan.returncode == 0, scan.stdout + scan.stderr
    assert read_outputs(scan_output) == {"exit_code": str(scan_exit)}

    publication = run_step(
        steps,
        SUMMARY_STEP,
        tmp_path,
        {"GITHUB_STEP_SUMMARY": str(summary), "SCAN_EXIT_CODE": str(scan_exit)},
    )
    assert publication.returncode == 0, publication.stdout + publication.stderr
    summary_content = summary.read_text()
    assert summary_text in summary_content
    assert "**Scan execution:**" in summary_content
    if scan_exit:
        assert "partial" in summary_content
    else:
        assert "**Scan execution:** Completed successfully" in summary_content
    if PASSING_LOG in logs:
        assert "example/repository" in summary_content

    evaluation = run_step(
        steps, EVALUATION_STEP, tmp_path, {"GITHUB_OUTPUT": str(compliance_output)}
    )
    assert evaluation.returncode == 0, evaluation.stdout + evaluation.stderr
    assert read_outputs(compliance_output) == {"compliance_result": policy_result}

    verdict = run_step(
        steps,
        VERDICT_STEP,
        tmp_path,
        {"SCAN_EXIT_CODE": str(scan_exit), "COMPLIANCE_RESULT": policy_result},
    )
    assert verdict.returncode == expected_exit, verdict.stdout + verdict.stderr
    if scan_exit:
        assert "Scan operational failure" in verdict.stdout
    elif policy_result == "fail":
        assert "Compliance checks failed" in verdict.stdout
    elif policy_result == "invalid":
        assert "Invalid compliance evidence" in verdict.stdout
    elif policy_result == "none":
        assert "No compliance results found" in verdict.stdout
    # Publishing and evaluation must not consume the raw evidence.
    assert len(list((tmp_path / ".complytime/scan").glob("evaluation-log-*.yaml"))) == len(logs)


def test_summary_identifies_missing_scan_status(
    steps: list[dict[str, Any]], tmp_path: Path
) -> None:
    """Even passing logs must not disguise a missing execution status."""
    scan_dir = tmp_path / ".complytime/scan"
    scan_dir.mkdir(parents=True)
    (scan_dir / "evaluation-log-example.yaml").write_text(PASSING_LOG)
    summary = tmp_path / "step-summary"

    result = run_step(
        steps, SUMMARY_STEP, tmp_path, {"GITHUB_STEP_SUMMARY": str(summary), "SCAN_EXIT_CODE": ""}
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "Missing or invalid scan status" in summary.read_text()
    assert "example/repository" in summary.read_text()


def test_unreadable_log_is_invalid_evidence(steps: list[dict[str, Any]], tmp_path: Path) -> None:
    """An unreadable file must not let another target's passing log establish success."""
    scan_dir = tmp_path / ".complytime/scan"
    scan_dir.mkdir(parents=True)
    (scan_dir / "evaluation-log-missing.yaml").symlink_to(scan_dir / "missing.yaml")
    (scan_dir / "evaluation-log-passing.yaml").write_text(PASSING_LOG)
    summary = tmp_path / "step-summary"
    output = tmp_path / "compliance-output"

    publication = run_step(
        steps, SUMMARY_STEP, tmp_path, {"GITHUB_STEP_SUMMARY": str(summary), "SCAN_EXIT_CODE": "0"}
    )
    evaluation = run_step(steps, EVALUATION_STEP, tmp_path, {"GITHUB_OUTPUT": str(output)})

    assert publication.returncode == 0, publication.stdout + publication.stderr
    assert "Invalid evaluation log" in summary.read_text()
    assert "example/repository" in summary.read_text()
    assert evaluation.returncode == 0, evaluation.stdout + evaluation.stderr
    assert read_outputs(output) == {"compliance_result": "invalid"}
    assert "::error::Invalid evaluation log" in evaluation.stdout


def test_evidence_steps_always_run_before_verdict(steps: list[dict[str, Any]]) -> None:
    """GitHub must attempt all publications even if scan or log parsing fails."""
    scan_index = next(index for index, step in enumerate(steps) if step.get("id") == "scan")
    verdict_index = next(index for index, step in enumerate(steps) if step["name"] == VERDICT_STEP)
    assert verdict_index == len(steps) - 1
    for step in steps[scan_index + 1 :]:
        assert step["if"] == "always()", step["name"]

    upload_steps = [step for step in steps if "actions/upload-artifact@" in step.get("uses", "")]
    assert {step["with"]["name"] for step in upload_steps} == {
        "compliance-scan-reports",
        "ampel-intoto-attestations",
        "snappy-intoto-attestations",
        "gemara-evaluation-logs",
    }
    for step in upload_steps:
        assert scan_index < steps.index(step) < verdict_index
        assert step["with"]["if-no-files-found"] == "warn"

    summary_step = next(step for step in steps if step["name"] == SUMMARY_STEP)
    assert summary_step["env"]["SCAN_EXIT_CODE"] == "${{ steps.scan.outputs.exit_code }}"
    assert steps[verdict_index]["env"] == {
        "SCAN_EXIT_CODE": "${{ steps.scan.outputs.exit_code }}",
        "COMPLIANCE_RESULT": "${{ steps.compliance.outputs.compliance_result }}",
    }
    evaluation_step = next(step for step in steps if step["name"] == EVALUATION_STEP)
    assert evaluation_step["id"] == "compliance"
