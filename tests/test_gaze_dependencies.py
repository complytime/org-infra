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
from typing import Any, Optional

import pytest
import yaml

from tests.conftest import GitHubActionsLoader

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/reusable_crapload_analysis.yml"
HELPER = ROOT / "scripts/gaze-dependency.py"
SMOKE = ROOT / "scripts/smoke-gaze.sh"
INSTALLER = ROOT / "scripts/install-gaze.sh"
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
    assert workflow["on"]["pull_request"] is None
    changes = workflow["jobs"]["changes"]
    paths = next(step for step in changes["steps"] if step.get("id") == "paths")
    for selected_paths in (paths["with"]["files"].splitlines(), workflow["on"]["push"]["paths"]):
        for file in (
            WORKFLOW,
            HELPER,
            SMOKE,
            INSTALLER,
            COMPARISON,
            COMMENT,
            ROOT / "tests/test_crapload_comparison.py",
            Path(__file__),
            DOC,
            ROOT / "gaze-releases.json",
        ):
            assert str(file.relative_to(ROOT)) in selected_paths
    job = workflow["jobs"]["gaze-compatibility"]
    assert job["needs"] == "changes"
    assert "needs" not in changes
    assert changes["permissions"] == {"contents": "read"}
    assert paths["if"] == "github.event_name == 'pull_request'"
    assert changes["outputs"]["relevant"] == "${{ steps.paths.outputs.any_modified }}"
    assert paths["with"]["files"].splitlines() == workflow["on"]["push"]["paths"]
    condition = "github.event_name != 'pull_request' || needs.changes.outputs.relevant == 'true'"
    assert job["if"] == condition
    assert workflow["jobs"]["configuration"]["needs"] == "changes"
    assert workflow["jobs"]["configuration"]["if"] == condition
    assert job["permissions"] == {"contents": "read"}
    assert job["timeout-minutes"] > 0
    assert "${{ secrets." not in json.dumps(job)
    assert job["steps"][-1]["run"] == "make test-gaze"
    for step in job["steps"]:
        if step.get("uses", "").startswith("actions/checkout@"):
            assert step["with"]["persist-credentials"] is False


def test_smoke_and_production_use_the_shared_installer() -> None:
    workflow = yaml.load(WORKFLOW.read_text(), Loader=GitHubActionsLoader)
    install = next(
        step
        for step in workflow["jobs"]["crapload-analysis"]["steps"]
        if step["name"] == "Install Gaze"
    )
    assert 'bash .workflow-scripts/scripts/install-gaze.sh "$GAZE_VERSION"' in install["run"]
    assert 'bash "$script_directory/install-gaze.sh" "$version"' in SMOKE.read_text()
    assert "go install" not in install["run"]
    assert "go install" not in SMOKE.read_text()
    assert install["env"]["GAZE_VERSION"] == "${{ inputs.gaze-version }}"


@pytest.fixture
def installer_environment(tmp_path: Path) -> dict[str, str]:
    binary_dir = tmp_path / "bin"
    binary_dir.mkdir()
    executable(
        binary_dir / "go",
        '#!/bin/sh\nprintf "%s\\n" "$GOTOOLCHAIN" "$GOBIN" "$@" > "$INSTALL_LOG"\n'
        'exit "${INSTALL_STATUS:-0}"\n',
    )
    return {
        **os.environ,
        "PATH": f"{binary_dir}{os.pathsep}{os.environ['PATH']}",
        "GOBIN": str(tmp_path / "gaze-bin"),
        "GOTOOLCHAIN": "local",
        "INSTALL_LOG": str(tmp_path / "installs"),
    }


@pytest.mark.parametrize(
    ("version", "module"),
    [
        ("v1.9.0", "github.com/unbound-force/gaze/cmd/gaze"),
        ("v2.9.0", "github.com/unbound-force/gaze/v2/cmd/gaze"),
        ("v2.10.12", "github.com/unbound-force/gaze/v2/cmd/gaze"),
    ],
)
def test_installer_selects_reviewed_module_and_preserves_gobin(
    installer_environment: dict[str, str], version: str, module: str
) -> None:
    result = subprocess.run(
        ["bash", str(INSTALLER), version],
        env=installer_environment,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert Path(installer_environment["INSTALL_LOG"]).read_text().splitlines() == [
        "auto",
        installer_environment["GOBIN"],
        "install",
        f"{module}@{version}",
    ]


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        [""],
        ["latest"],
        ["v2.9"],
        ["V2.9.0"],
        ["v2.9.0-rc.1"],
        ["v2.9.0+build"],
        ["v2.9.0\n"],
        ["v2.9.0;touch sentinel"],
        ["v2." + "1" * 4096],
        ["v0.9.0"],
        ["v3.0.0"],
        ["v20.0.0"],
        ["v2.9.0", "extra"],
    ],
)
def test_installer_rejects_invalid_or_unreviewed_versions_before_install(
    installer_environment: dict[str, str], arguments: list[str]
) -> None:
    result = subprocess.run(
        ["bash", str(INSTALLER), *arguments],
        env=installer_environment,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode != 0
    assert "stable release tag" in result.stderr or "Unsupported Gaze major" in result.stderr
    assert not Path(installer_environment["INSTALL_LOG"]).exists()
    assert result.stdout == ""


def test_installer_propagates_installation_failure(
    installer_environment: dict[str, str],
) -> None:
    result = subprocess.run(
        ["bash", str(INSTALLER), "v2.9.0"],
        env={**installer_environment, "INSTALL_STATUS": "17"},
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 17
    assert Path(installer_environment["INSTALL_LOG"]).is_file()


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
    assert list(tmp_path.glob("gaze-smoke.*")) == []


@pytest.mark.parametrize("path_gaze", [False, True])
@pytest.mark.parametrize("default_version", [None, "v1.9.0"])
def test_documented_makefile_isolates_versions_and_ignores_path_gaze(
    tmp_path: Path, path_gaze: bool, default_version: Optional[str], helper: ModuleType
) -> None:
    """Execute the actual adoption example, including its command-line override."""
    snippet = re.search(r"```makefile\n(.*?)```", DOC.read_text(), re.DOTALL)
    assert snippet is not None
    production_version = helper.extract_version(WORKFLOW.read_text())
    selected_default = default_version or production_version
    (tmp_path / "Makefile").write_text(
        snippet.group(1).replace(
            f"GAZE_VERSION ?= {production_version}", f"GAZE_VERSION ?= {selected_default}", 1
        )
    )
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
    for override in (None, selected_default, "v1.2.3", "v1.2.3", "v1.4.5", "v2.1.2"):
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
        assert result.stdout.strip() == (override or selected_default)
    major_path = "/v2" if selected_default.startswith("v2.") else ""
    assert install_log.read_text().splitlines() == [
        f"install github.com/unbound-force/gaze{major_path}/cmd/gaze@{selected_default}",
        "install github.com/unbound-force/gaze/cmd/gaze@v1.2.3",
        "install github.com/unbound-force/gaze/cmd/gaze@v1.4.5",
        "install github.com/unbound-force/gaze/v2/cmd/gaze@v2.1.2",
    ]
    assert (tmp_path / ".tools/gaze/v1.2.3/gaze").is_file()
    assert (tmp_path / ".tools/gaze/v1.4.5/gaze").is_file()
    assert (tmp_path / ".tools/gaze/v2.1.2/gaze").is_file()

    for version in ("v3.0.0", "latest", "v2.9.0-rc.1", "v2.9"):
        result = subprocess.run(
            ["make", "--no-print-directory", "-s", "gaze-version", f"GAZE_VERSION={version}"],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert result.returncode != 0
        assert "Select a stable Gaze v1 or v2 release" in result.stderr
    assert len(install_log.read_text().splitlines()) == 4
