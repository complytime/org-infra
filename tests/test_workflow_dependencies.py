# SPDX-License-Identifier: Apache-2.0
"""Exercise source-update workflow contracts and the production report filter."""

import copy
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

from tests.conftest import GitHubActionsLoader

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
TEST_WORKFLOW = "ci_test_workflow_dependencies.yml"
DEPENDENCY_SCRIPT = ROOT / "scripts" / "compliance-dependencies.py"


@pytest.fixture(scope="module")
def dependency_helper() -> ModuleType:
    """Import the production parser without running its CLI entry point."""
    spec = importlib.util.spec_from_file_location("compliance_dependencies", DEPENDENCY_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def source_workflow() -> dict[str, Any]:
    """Keep production refs authoritative instead of pinning test copies."""
    return load_workflow("reusable_compliance.yml")


def source_steps(workflow: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the intended production job's steps for focused mutations."""
    return workflow["jobs"]["github-branch-protection-scan"]["steps"]


def test_structural_extraction_matches_actual_checkout_refs(
    dependency_helper: ModuleType, source_workflow: dict[str, Any]
) -> None:
    refs = dependency_helper.extract_dependencies(yaml.safe_dump(source_workflow))
    expected = {
        step["with"]["repository"].split("/")[1]: step["with"]["ref"]
        for step in source_steps(source_workflow)
        if step.get("id") in dependency_helper.SOURCE_CHECKOUTS
    }
    assert refs == expected
    assert set(refs) == {"complyctl", "complytime-providers"}


def test_regex_and_structural_extractors_agree_on_production_refs(
    dependency_helper: ModuleType,
) -> None:
    """Run the actual JS regex, not a Python translation of its syntax."""
    program = """
const fs = require('node:fs');
const config = require('./renovate.json');
const pattern = new RegExp(config.customManagers[0].matchStrings[0], 'g');
const text = fs.readFileSync('.github/workflows/reusable_compliance.yml', 'utf8');
console.log(JSON.stringify([...text.matchAll(pattern)].map(({groups}) => groups)));
"""
    result = subprocess.run(
        ["node", "-e", program], cwd=ROOT, capture_output=True, text=True, check=True, timeout=10
    )
    matches = json.loads(result.stdout)
    expected = dependency_helper.extract_dependencies(
        (WORKFLOWS / "reusable_compliance.yml").read_text()
    )
    assert len(matches) == len(expected)
    assert {match["depName"].split("/")[1]: match["currentValue"] for match in matches} == expected


@pytest.mark.parametrize("location", ["env", "other-job"])
def test_decoy_pairs_cannot_replace_a_real_checkout(
    dependency_helper: ModuleType, source_workflow: dict[str, Any], location: str
) -> None:
    """Regression: raw regex previously accepted these unrelated YAML pairs."""
    step = next(
        step for step in source_steps(source_workflow) if step.get("id") == "source-complyctl"
    )
    original = copy.deepcopy(step)
    step["with"]["repository"] = "unrelated/complyctl"
    if location == "env":
        source_workflow["env"] = {
            "DECOY": f"repository: complytime/complyctl\nref: {original['with']['ref']}\n"
        }
    else:
        source_workflow["jobs"]["decoy"] = {"runs-on": "ubuntu-latest", "steps": [original]}
    with pytest.raises(ValueError, match="Unexpected repository for source-complyctl"):
        dependency_helper.extract_dependencies(yaml.safe_dump(source_workflow))


@pytest.mark.parametrize(
    "ref", ["main", "latest", "${{ inputs.ref }}", "v1.2.3-rc.1", "v1.2", "a" * 40, None, 123]
)
def test_structural_extraction_rejects_invalid_refs(
    dependency_helper: ModuleType, source_workflow: dict[str, Any], ref: Any
) -> None:
    source_steps(source_workflow)[0]["with"]["ref"] = ref
    with pytest.raises(ValueError, match="Missing stable release checkout"):
        dependency_helper.extract_dependencies(yaml.safe_dump(source_workflow))


@pytest.mark.parametrize(
    ("mutation", "error"),
    [
        ("missing", "Missing source checkout steps"),
        ("duplicate-id", "Duplicate source checkout"),
        ("duplicate-repository", "Unexpected source checkout"),
        ("unexpected-repository", "Unexpected source checkout"),
        ("wrong-action", "Source step must use actions/checkout"),
        ("empty-action-ref", "Source step must use actions/checkout"),
        ("invalid-inputs", "Invalid checkout inputs"),
    ],
)
def test_structural_extraction_rejects_invalid_source_steps(
    dependency_helper: ModuleType,
    source_workflow: dict[str, Any],
    mutation: str,
    error: str,
) -> None:
    steps = source_steps(source_workflow)
    source = steps[0]
    if mutation == "missing":
        steps.remove(source)
    elif mutation == "duplicate-id":
        steps.append(copy.deepcopy(source))
    elif mutation == "duplicate-repository":
        duplicate = copy.deepcopy(source)
        duplicate.pop("id")
        steps.append(duplicate)
    elif mutation == "unexpected-repository":
        steps.append(
            {"uses": source["uses"], "with": {"repository": "unrelated/repo", "ref": "main"}}
        )
    elif mutation == "wrong-action":
        source["uses"] = "unrelated/action@v1"
    elif mutation == "empty-action-ref":
        source["uses"] = "actions/checkout@"
    else:
        source["with"] = "not a mapping"
    with pytest.raises(ValueError, match=error):
        dependency_helper.extract_dependencies(yaml.safe_dump(source_workflow))


@pytest.mark.parametrize(
    ("content", "error"),
    [
        ("{}", "Workflow must define jobs"),
        ("jobs: {}", "Missing source checkout steps"),
        ("jobs:\n  github-branch-protection-scan:\n    steps: [null]", "steps must be mappings"),
    ],
)
def test_structural_extraction_rejects_incomplete_workflows(
    dependency_helper: ModuleType, content: str, error: str
) -> None:
    with pytest.raises(ValueError, match=error):
        dependency_helper.extract_dependencies(content)


def test_structural_extraction_rejects_malformed_yaml(dependency_helper: ModuleType) -> None:
    with pytest.raises(yaml.YAMLError):
        dependency_helper.extract_dependencies("jobs: [")


def test_structural_extraction_ignores_unrelated_yaml_data(
    dependency_helper: ModuleType, source_workflow: dict[str, Any]
) -> None:
    expected = dependency_helper.extract_dependencies(yaml.safe_dump(source_workflow))
    source_workflow["env"] = {"TEXT": "repository: unrelated/repo\nref: main\n"}
    assert dependency_helper.extract_dependencies(yaml.safe_dump(source_workflow)) == expected


def test_dependency_cli_outputs_only_verified_refs(dependency_helper: ModuleType) -> None:
    result = subprocess.run(
        [sys.executable, str(DEPENDENCY_SCRIPT)],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    assert result.stderr == ""
    assert len(result.stdout.splitlines()) == 1
    assert result.stdout.startswith("refs=")
    assert json.loads(
        result.stdout.removeprefix("refs=")
    ) == dependency_helper.extract_dependencies(
        (WORKFLOWS / "reusable_compliance.yml").read_text()
    )


def test_dependency_cli_fails_without_partial_output(
    dependency_helper: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    invalid = tmp_path / "workflow.yml"
    invalid.write_text("jobs: {}")
    monkeypatch.setattr(dependency_helper, "SOURCE_WORKFLOW", invalid)
    assert dependency_helper.main() == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Cannot read compliance source releases" in captured.err


def load_workflow(name: str) -> dict[str, Any]:
    """Read workflow YAML with the same boolean semantics as GitHub Actions."""
    return yaml.load((WORKFLOWS / name).read_text(), Loader=GitHubActionsLoader)


def test_source_run_uses_repository_scoped_workflow_write_permission() -> None:
    """Only org-infra's matrix entry can request workflow edits."""
    job = load_workflow("ci_renovate.yml")["jobs"]["renovate"]
    entries = {entry["target"]: entry for entry in job["strategy"]["matrix"]["include"]}
    assert entries["go-toolchains"]["workflows-permission"] == ""
    assert entries["go-toolchains"]["autodiscover"] == "true"
    assert entries["workflow-sources"]["repositories"] == "org-infra"
    assert entries["workflow-sources"]["workflows-permission"] == "write"
    assert entries["workflow-sources"]["autodiscover"] == "false"
    assert json.loads(entries["workflow-sources"]["renovate-repositories"]) == [
        "complytime/org-infra"
    ]
    token_step = next(step for step in job["steps"] if step.get("id") == "generate-token")
    assert token_step["with"]["repositories"] == "${{ matrix.repositories }}"
    assert token_step["with"]["permission-workflows"] == "${{ matrix.workflows-permission }}"
    runner = next(step for step in job["steps"] if step["name"] == "Run Renovate")
    assert runner["env"]["RENOVATE_AUTODISCOVER"] == "${{ matrix.autodiscover }}"
    assert runner["env"]["RENOVATE_REPOSITORIES"] == "${{ matrix.renovate-repositories }}"
    upload = next(step for step in job["steps"] if step["name"] == "Upload Renovate report")
    assert upload["with"]["name"] == "renovate-report-${{ matrix.target }}"


def test_compatibility_checks_run_on_source_and_config_pull_requests() -> None:
    workflow = load_workflow(TEST_WORKFLOW)
    assert "pull_request_target" not in workflow["on"]
    assert workflow["permissions"] == {}
    assert workflow["on"]["pull_request"] is None
    changes = workflow["jobs"]["changes"]
    selection = next(step for step in changes["steps"] if step.get("id") == "paths")
    for paths in (selection["with"]["files"].splitlines(), workflow["on"]["push"]["paths"]):
        for path in (
            ".github/workflows/reusable_compliance.yml",
            "renovate.json",
            ".github/workflows/ci_renovate.yml",
            f".github/workflows/{TEST_WORKFLOW}",
        ):
            assert path in paths
    for job in workflow["jobs"].values():
        assert job["permissions"] == {"contents": "read"}
        assert job["timeout-minutes"] > 0
        assert "${{ secrets." not in json.dumps(job)
        for step in job["steps"]:
            if step.get("uses", "").startswith("actions/checkout@"):
                assert step["with"]["persist-credentials"] is False


def test_compatibility_checks_use_production_refs_and_no_scan() -> None:
    job = load_workflow(TEST_WORKFLOW)["jobs"]["compatibility"]
    steps = {step["name"]: step for step in job["steps"]}
    assert steps["Set up Python dependencies"]["run"] == "make venv"
    assert list(steps).index("Set up Python dependencies") < list(steps).index(
        "Read production source refs"
    )
    assert steps["Read production source refs"]["run"].startswith(
        ".venv/bin/python3 scripts/compliance-dependencies.py"
    )
    for name in ("Checkout complyctl source", "Checkout complytime-providers"):
        assert "fromJSON(steps.sources.outputs.refs)" in steps[name]["with"]["ref"]
    assert steps["Build complyctl"]["run"] == "make build"
    assert steps["Build ampel provider"]["run"] == "make build-ampel-provider"
    smoke = steps["Smoke-test provider discovery and handshake"]
    assert "timeout 60 _complyctl/bin/complyctl providers > providers.txt" in smoke["run"]
    assert "grep -Eq" in smoke["run"]
    assert "healthy" in smoke["run"]
    assert "complyctl scan" not in json.dumps(job)
    assert smoke["env"]["HOME"].startswith("${{ runner.temp }}")
    assert "XDG_DATA_HOME" in smoke["env"]


@pytest.mark.parametrize(
    ("output", "expected_status"),
    [
        ("ampel  complyctl-provider-ampel  healthy  0.2.1  none", 0),
        ("ampel  complyctl-provider-ampel  unhealthy  0.2.1  none", 1),
        ("ampel  complyctl-provider-ampel  ERROR", 1),
        ("opa  complyctl-provider-opa  healthy  0.3.0  none", 1),
        ("No scanning providers found", 1),
    ],
)
def test_smoke_check_requires_the_ampel_provider_to_be_healthy(
    tmp_path: Path, output: str, expected_status: int
) -> None:
    """Execute the production smoke check with a controlled CLI response."""
    job = load_workflow(TEST_WORKFLOW)["jobs"]["compatibility"]
    smoke = next(
        step
        for step in job["steps"]
        if step["name"] == "Smoke-test provider discovery and handshake"
    )
    provider_dir = tmp_path / "_providers" / "bin"
    provider_dir.mkdir(parents=True)
    (provider_dir / "complyctl-provider-ampel").write_text("test provider")
    cli = tmp_path / "_complyctl" / "bin" / "complyctl"
    cli.parent.mkdir(parents=True)
    cli.write_text('#!/bin/sh\nprintf "%s\\n" "$PROVIDER_OUTPUT"\n')
    cli.chmod(0o755)
    result = subprocess.run(
        ["bash", "-c", smoke["run"]],
        cwd=tmp_path,
        env={
            **os.environ,
            "HOME": str(tmp_path / "home"),
            "XDG_DATA_HOME": str(tmp_path / "home" / ".local" / "share"),
            "XDG_CACHE_HOME": str(tmp_path / "home" / ".cache"),
            "PROVIDER_OUTPUT": output,
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == expected_status, result.stderr
    assert output in result.stdout


@pytest.mark.parametrize(
    ("package_files", "branches", "expected_deps", "expected_status"),
    [
        (
            {
                "gomod": [
                    {"deps": [{"depName": "go", "depType": "golang", "currentValue": "1.26.1"}]}
                ]
            },
            [],
            1,
            "✅ Up to date",
        ),
        (
            {
                "regex": [
                    {
                        "deps": [
                            {"depName": "complytime/complyctl"},
                            {"depName": "complytime/complytime-providers"},
                        ]
                    }
                ]
            },
            [],
            2,
            "✅ Up to date",
        ),
        ({"regex": [{"deps": [{}, {}]}]}, [{"branchName": "renovate/test"}], 2, "⚠️ Updates"),
        ({}, [], 0, "Skipped (no managed files)"),
    ],
)
def test_report_counts_all_managers(
    package_files: dict[str, Any],
    branches: list[dict[str, Any]],
    expected_deps: int,
    expected_status: str,
) -> None:
    """Run the actual jq filter, not a Python mirror of its logic."""
    steps = load_workflow("ci_renovate.yml")["jobs"]["renovate"]["steps"]
    summary = next(step["run"] for step in steps if step["name"] == "Generate job summary")
    match = re.search(r"jq -r '(.*?)' \"\$REPORT\"", summary, re.DOTALL)
    assert match is not None
    report = {
        "repositories": {
            "complytime/example": {"packageFiles": package_files, "branches": branches}
        }
    }
    result = subprocess.run(
        ["jq", "-r", match.group(1)],
        input=json.dumps(report),
        capture_output=True,
        text=True,
        check=True,
    )
    columns = [column.strip() for column in result.stdout.strip().strip("|").split("|")]
    assert columns[0] == "complytime/example"
    assert columns[1] == ("1.26.1" if "gomod" in package_files else "-")
    assert int(columns[2]) == expected_deps
    assert int(columns[3]) == len(branches)
    assert columns[4] == expected_status
