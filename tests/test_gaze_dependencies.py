# SPDX-License-Identifier: Apache-2.0
"""Exercise the production Gaze pin, compatibility smoke, and adoption example."""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

from tests.conftest import GitHubActionsLoader

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/reusable_crapload_analysis.yml"
HELPER = ROOT / "scripts/gaze-dependency.py"
SMOKE = ROOT / "scripts/smoke-gaze.sh"
COMPARISON = ROOT / "scripts/compare-crapload.sh"
COMMENT = ROOT / "scripts/generate-crapload-comment.sh"
CI = ROOT / ".github/workflows/ci_test_workflow_dependencies.yml"
DOC = ROOT / "docs/WORKFLOW_DEPENDENCIES.md"


@pytest.fixture(scope="module")
def helper() -> ModuleType:
    spec = importlib.util.spec_from_file_location("gaze_dependency", HELPER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_structural_and_regex_extraction_agree(helper: ModuleType) -> None:
    program = """
const fs = require('node:fs');
const manager = require('./renovate.json').customManagers
  .find(m => m.depNameTemplate === 'unbound-force/gaze');
const content = fs.readFileSync('.github/workflows/reusable_crapload_analysis.yml', 'utf8');
console.log(JSON.stringify([...content.matchAll(new RegExp(manager.matchStrings[0], 'g'))]
  .map(m => m.groups.currentValue)));
"""
    result = subprocess.run(
        ["node", "-e", program], cwd=ROOT, capture_output=True, text=True, check=True, timeout=10
    )
    assert json.loads(result.stdout) == [helper.extract_version(WORKFLOW.read_text())]


@pytest.mark.parametrize("version", ["v1.2.3", "v2.8.0", "v10.20.30"])
def test_parser_accepts_stable_releases(helper: ModuleType, version: str) -> None:
    workflow = yaml.load(WORKFLOW.read_text(), Loader=GitHubActionsLoader)
    workflow["on"]["workflow_call"]["inputs"]["gaze-version"]["default"] = version
    assert helper.extract_version(yaml.safe_dump(workflow)) == version


@pytest.mark.parametrize(
    "version", ["latest", "v1.2", "v1.2.3-rc.1", "${{ inputs.version }}", None, 123, {}]
)
def test_parser_refuses_unmanaged_values(helper: ModuleType, version: Any) -> None:
    workflow = yaml.load(WORKFLOW.read_text(), Loader=GitHubActionsLoader)
    workflow["on"]["workflow_call"]["inputs"]["gaze-version"]["default"] = version
    with pytest.raises(ValueError):
        helper.extract_version(yaml.safe_dump(workflow))


@pytest.mark.parametrize("content", ["", "{}", "[]", "on: scalar", "on:\n  workflow_call: []"])
def test_parser_refuses_missing_inputs(helper: ModuleType, content: str) -> None:
    with pytest.raises(ValueError):
        helper.extract_version(content)


def test_parser_does_not_accept_a_decoy_default(helper: ModuleType) -> None:
    workflow = yaml.load(WORKFLOW.read_text(), Loader=GitHubActionsLoader)
    del workflow["on"]["workflow_call"]["inputs"]["gaze-version"]
    workflow["env"] = {"default": "v9.9.9"}
    with pytest.raises(ValueError):
        helper.extract_version(yaml.safe_dump(workflow))
    with pytest.raises(yaml.YAMLError):
        helper.extract_version("on: [")


def test_cli_prints_only_the_production_version(helper: ModuleType) -> None:
    result = subprocess.run(
        [sys.executable, str(HELPER)], capture_output=True, text=True, check=True, timeout=10
    )
    assert result.stdout == helper.extract_version(WORKFLOW.read_text()) + "\n"
    assert result.stderr == ""


def test_cli_reports_failure_without_partial_output(
    helper: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    monkeypatch.setattr(helper, "WORKFLOW", tmp_path / "missing.yml")
    assert helper.main() == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Cannot read production Gaze release" in captured.err


def test_ci_covers_the_production_pin_and_uses_no_secrets_or_write_token() -> None:
    workflow = yaml.load(CI.read_text(), Loader=GitHubActionsLoader)
    for event in ("pull_request", "push"):
        for file in (
            WORKFLOW,
            HELPER,
            SMOKE,
            COMPARISON,
            COMMENT,
            ROOT / "tests/test_crapload_comparison.py",
            Path(__file__),
            DOC,
            ROOT / "gaze-releases.json",
        ):
            assert str(file.relative_to(ROOT)) in workflow["on"][event]["paths"]
    job = workflow["jobs"]["gaze-compatibility"]
    assert job["needs"] == "configuration"
    assert job["permissions"] == {"contents": "read"}
    assert job["timeout-minutes"] > 0
    assert "${{ secrets." not in json.dumps(job)
    assert job["steps"][-1]["run"] == "make test-gaze"
    for step in job["steps"]:
        if step.get("uses", "").startswith("actions/checkout@"):
            assert step["with"]["persist-credentials"] is False


def test_smoke_installs_the_same_module_path_as_production() -> None:
    workflow = yaml.load(WORKFLOW.read_text(), Loader=GitHubActionsLoader)
    install = next(
        step
        for step in workflow["jobs"]["crapload-analysis"]["steps"]
        if step["name"] == "Install Gaze"
    )
    pattern = r'go install "([^"@]+)@'
    assert re.findall(pattern, install["run"]) == re.findall(pattern, SMOKE.read_text())
    assert install["env"]["GAZE_VERSION"] == "${{ inputs.gaze-version }}"


def executable(path: Path, content: str) -> None:
    path.write_text(content)
    path.chmod(0o755)


@pytest.mark.parametrize(
    ("overrides", "success"),
    [
        ({}, True),
        ({"REPORT": "{}"}, False),
        ({"BASELINE": '{"summary":{},"scores":[]}'}, False),
        ({"COMPARISON": '{"summary":{},"comparison":{"passed":false}}'}, False),
        ({"REGRESSION": '{"summary":{},"comparison":{"passed":true}}'}, False),
        ({"COMPARISON": '{"comparison":{"passed":true}}'}, False),
        ({"REGRESSION": '{"comparison":{"passed":false}}'}, False),
        (
            {
                "COMPARISON": json.dumps(
                    {"summary": {"avg_complexity": "invalid"}, "comparison": {"passed": True}}
                )
            },
            False,
        ),
        (
            {
                "REGRESSION": json.dumps(
                    {"summary": {"avg_complexity": "invalid"}, "comparison": {"passed": False}}
                )
            },
            False,
        ),
        (
            {
                "BASELINE": json.dumps(
                    {"summary": {"avg_complexity": "invalid"}, "scores": [{"crap": 1}]}
                )
            },
            False,
        ),
        ({"REGRESSION_STATUS": "0"}, False),
        ({"REGRESSION_STATUS": "2"}, False),
        ({"INSTALL_STATUS": "1"}, False),
    ],
)
def test_smoke_exercises_json_and_exit_contracts_without_using_path_gaze(
    tmp_path: Path, overrides: dict[str, str], success: bool
) -> None:
    """Stub external executables, not the production smoke's assertions."""
    binary_dir = tmp_path / "bin"
    binary_dir.mkdir()
    fake_gaze = tmp_path / "fake-gaze"
    executable(
        fake_gaze,
        """#!/usr/bin/env bash
set -eu
case "$*" in
  report*) printf '%s\\n' "$REPORT" ;;
  *--baseline=strict-baseline.json*)
    printf '%s\\n' "$REGRESSION"; exit "$REGRESSION_STATUS" ;;
  *--baseline=baseline.json*) printf '%s\\n' "$COMPARISON" ;;
  crap*) printf '%s\\n' "$BASELINE" ;;
  *) exit 99 ;;
esac
""",
    )
    executable(
        binary_dir / "go",
        """#!/usr/bin/env bash
set -eu
case "$1" in
  install)
    printf '%s\\n' "$*" >> "$INSTALL_LOG"
    if [ "${INSTALL_STATUS:-0}" != 0 ]; then exit "$INSTALL_STATUS"; fi
    cp "$FAKE_GAZE" "$GOBIN/gaze" ;;
  mod) ;;
  test) touch coverage.out ;;
  *) exit 99 ;;
esac
""",
    )
    executable(binary_dir / "gaze", "#!/bin/sh\nexit 99\n")
    install_log = tmp_path / "installs"
    environment = {
        **os.environ,
        "PATH": f"{binary_dir}{os.pathsep}{os.environ['PATH']}",
        "TMPDIR": str(tmp_path),
        "FAKE_GAZE": str(fake_gaze),
        "INSTALL_LOG": str(install_log),
        "REPORT": '{"crap":{"summary":{}}}',
        "BASELINE": '{"summary":{},"scores":[{"crap":1,"gaze_crap":1}]}',
        "COMPARISON": '{"summary":{},"scores":[],"comparison":{"passed":true}}',
        "REGRESSION": '{"summary":{},"scores":[],"comparison":{"passed":false}}',
        "REGRESSION_STATUS": "1",
        **overrides,
    }
    result = subprocess.run(
        ["bash", str(SMOKE), "v1.2.3"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert (result.returncode == 0) is success, result.stdout + result.stderr
    if success:
        assert "production outputs and comments passed" in result.stdout
    assert install_log.read_text().strip().endswith("/cmd/gaze@v1.2.3")
    assert list(tmp_path.glob("gaze-smoke.*")) == []


def test_smoke_rejects_invalid_release_before_installation(tmp_path: Path) -> None:
    result = subprocess.run(
        ["bash", str(SMOKE), "latest"], cwd=tmp_path, capture_output=True, text=True, timeout=10
    )
    assert result.returncode != 0
    assert "stable release tag" in result.stderr


@pytest.mark.parametrize("path_gaze", [False, True])
def test_documented_makefile_isolates_versions_and_ignores_path_gaze(
    tmp_path: Path, path_gaze: bool, helper: ModuleType
) -> None:
    """Execute the actual adoption example, including its command-line override."""
    snippet = re.search(r"```makefile\n(.*?)```", DOC.read_text(), re.DOTALL)
    assert snippet is not None
    (tmp_path / "Makefile").write_text(snippet.group(1))
    binary_dir = tmp_path / "bin"
    binary_dir.mkdir()
    for name in ("make", "bash", "mkdir", "chmod"):
        path = shutil.which(name)
        assert path is not None
        (binary_dir / name).symlink_to(path)
    install_log = tmp_path / "installs"
    if path_gaze:
        executable(binary_dir / "gaze", "#!/bin/sh\nexit 99\n")
    executable(
        binary_dir / "go",
        """#!/usr/bin/env bash
set -eu
printf '%s\\n' "$*" >> "$INSTALL_LOG"
printf '#!/bin/sh\\necho "%s"\\n' "${2##*@}" > "$GOBIN/gaze"
chmod +x "$GOBIN/gaze"
""",
    )
    environment = {
        **os.environ,
        "PATH": str(binary_dir),
        "INSTALL_LOG": str(install_log),
    }
    assert (shutil.which("gaze", path=environment["PATH"]) is not None) is path_gaze
    production_version = helper.extract_version(WORKFLOW.read_text())
    for override in (None, production_version, "v1.2.3", "v1.2.3", "v1.4.5"):
        arguments = ["make", "--no-print-directory", "-s", "gaze-version"]
        if override is not None:
            arguments.append(f"GAZE_VERSION={override}")
        result = subprocess.run(
            arguments,
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        assert result.stdout.strip() == (override or production_version)
    assert len(install_log.read_text().splitlines()) == 3
    assert (tmp_path / ".tools/gaze/v1.2.3/gaze").is_file()
    assert (tmp_path / ".tools/gaze/v1.4.5/gaze").is_file()
