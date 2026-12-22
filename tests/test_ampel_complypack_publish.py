# SPDX-License-Identifier: Apache-2.0
"""Exercise selection and fail-closed content resolution before registry access."""

import fnmatch
import importlib.util
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

from tests.conftest import GitHubActionsLoader

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github/workflows"
SPEC = importlib.util.spec_from_file_location(
    "pack_selection", ROOT / "scripts/assemble-ampel-complypack.py"
)
assert SPEC and SPEC.loader
ASSEMBLY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ASSEMBLY)


def workflow(name: str) -> dict:
    """Load a workflow with GitHub Actions boolean semantics."""
    return yaml.load((WORKFLOWS / name).read_text(), Loader=GitHubActionsLoader)


def resolve_content(tmp_path: Path, **overrides: str) -> subprocess.CompletedProcess:
    """Execute the production pre-registry resolution step without network access."""
    data = workflow("reusable_publish_complypack.yml")
    step = next(s for s in data["jobs"]["publish"]["steps"] if s.get("id") == "content")
    environment = {
        **os.environ,
        "AMPEL_PACK": "",
        "CONTENT_PATH": str(tmp_path),
        "IMAGE_NAME": "complytime/complypack-ampel-branch-protection",
        "COMPLYPACK_ID": "io.complytime.ampel-branch-protection",
        "EVALUATOR_ID": "ampel",
        "RUNNER_TEMP": str(tmp_path),
        "GITHUB_OUTPUT": str(tmp_path / "outputs"),
        **overrides,
    }
    return subprocess.run(
        ["bash", "-e", "-c", step["run"]],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.mark.parametrize(
    ("paths", "expected"),
    [
        (
            ["compliance/ampel/branch-protection/a.json"],
            {"branch-protection", "repository-security"},
        ),
        (
            ["compliance/ampel/security-hygiene/a.json"],
            {"security-hygiene", "repository-security"},
        ),
        (["Makefile"], set()),
        (["scripts/assemble-ampel-complypack.py"], set(ASSEMBLY.PACK_DOMAINS)),
        (["tests/test_ampel_complypack_publish.py"], set()),
        (["README.md"], set()),
        (["compliance/ampel/branch-protection/README.md"], set()),
        (["compliance/ampel/security-hygiene/README.md"], set()),
        (["compliance/ampel/security-hygiene/nested/not-canonical.json"], set()),
        (
            ["compliance/ampel/security-hygiene/a.json", "Makefile"],
            {"security-hygiene", "repository-security"},
        ),
    ],
)
def test_affected_domain_selection(paths: list[str], expected: set[str]) -> None:
    matrix = ASSEMBLY.publication_matrix("all", paths)
    assert {entry["ampel_pack"] for entry in matrix["include"]} == expected
    for entry in matrix["include"]:
        assert entry == ASSEMBLY.metadata(entry["ampel_pack"])


@pytest.mark.parametrize("pack", [*ASSEMBLY.PACK_DOMAINS, "all"])
def test_explicit_dispatch_selection(pack: str) -> None:
    entries = ASSEMBLY.publication_matrix(pack)["include"]
    expected = set(ASSEMBLY.PACK_DOMAINS) if pack == "all" else {pack}
    assert {entry["ampel_pack"] for entry in entries} == expected


def test_generic_content_path_still_resolves(tmp_path: Path) -> None:
    result = resolve_content(tmp_path)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "outputs").read_text() == f"path={tmp_path}\n"


def test_selected_branch_pack_is_assembled(tmp_path: Path) -> None:
    result = resolve_content(tmp_path, AMPEL_PACK="branch-protection", CONTENT_PATH="")
    assert result.returncode == 0, result.stderr
    output = tmp_path / "ampel-content"
    assert len(list(output.rglob("*.json"))) == 5
    assert (tmp_path / "outputs").read_text() == f"path={output}\n"


@pytest.mark.parametrize(
    "overrides",
    [
        {"AMPEL_PACK": "unknown"},
        {"AMPEL_PACK": "security-hygiene"},
        {"AMPEL_PACK": "repository-security"},
        {"AMPEL_PACK": "branch-protection", "IMAGE_NAME": "other/image"},
        {"AMPEL_PACK": "branch-protection", "COMPLYPACK_ID": "wrong"},
        {"AMPEL_PACK": "branch-protection", "EVALUATOR_ID": "opa"},
        {"CONTENT_PATH": ""},
        {"CONTENT_PATH": "missing"},
        {"CONTENT_PATH": "bad\npath"},
    ],
)
def test_invalid_selection_or_identity_cannot_resolve(
    overrides: dict[str, str], tmp_path: Path
) -> None:
    result = resolve_content(tmp_path, **overrides)
    assert result.returncode != 0
    assert not (tmp_path / "outputs").exists()
    assert not (tmp_path / "ampel-content").exists()


def test_validation_precedes_any_registry_mutation() -> None:
    data = workflow("reusable_publish_complypack.yml")
    steps = data["jobs"]["publish"]["steps"]
    positions = {step["name"]: i for i, step in enumerate(steps)}
    assert positions["Resolve and validate content"] < positions["Validate selected Ampel content"]
    assert positions["Validate selected Ampel content"] < positions["Log in to GHCR"]
    assert positions["Log in to GHCR"] < positions["Pack and push complypack artifact"]
    gate = steps[positions["Validate selected Ampel content"]]
    assert gate["if"] == "inputs.ampel_pack != ''"
    assert "make test-ampel" in gate["run"]
    pack = steps[positions["Pack and push complypack artifact"]]
    assert pack["env"]["CONTENT_PATH"] == "${{ steps.content.outputs.path }}"
    sbom = steps[positions["Generate SBOM"]]
    assert sbom["with"]["path"] == pack["env"]["CONTENT_PATH"]


def test_release_chains_isolate_each_matrix_digest_and_destination() -> None:
    caller = workflow("ci_publish_complypack.yml")
    assert (
        caller["on"]["workflow_dispatch"]["inputs"]["ampel_pack"]["default"] == "branch-protection"
    )
    matrix_job = caller["jobs"]["release-packs"]
    assert matrix_job["strategy"]["fail-fast"] is False
    assert matrix_job["uses"] == "./.github/workflows/reusable_publish_ampel_pack.yml"
    assert matrix_job["with"]["image_name"] == "${{ matrix.image_name }}"
    assert "concurrency" not in caller
    chain = workflow("reusable_publish_ampel_pack.yml")
    assert "inputs.ampel_pack" in chain["concurrency"]["group"]
    assert chain["jobs"]["publish"]["if"] == "needs.readiness.outputs.ready == 'true'"
    sign = chain["jobs"]["sign"]["with"]
    assert sign["digest"] == "${{ needs.publish.outputs.digest }}"
    assert sign["image_name"] == "${{ needs.publish.outputs.image }}"
    promote = chain["jobs"]["promote"]
    assert "workflow_dispatch" in promote["if"] and "inputs.promote_quay" in promote["if"]
    assert "needs.sign.result == 'success'" in promote["if"]
    assert promote["with"]["source_image"] == promote["with"]["dest_image"]
    assert promote["with"]["fail_if_dest_exists"] is True
    assert promote["with"]["source_tag"] == "${{ needs.publish.outputs.tag }}"


def test_publication_filters_match_assembly_and_release_dependencies() -> None:
    caller = workflow("ci_publish_complypack.yml")
    patterns = caller["on"]["push"]["paths"]
    validate = workflow("ci_test_ampel.yml")["on"]["pull_request"]["paths"]
    assert set(patterns) == {
        "compliance/ampel/branch-protection/*.json",
        "compliance/ampel/security-hygiene/*.json",
        *ASSEMBLY.PUBLICATION_PATHS,
    }
    for path in ASSEMBLY.PUBLICATION_PATHS:
        assert any(fnmatch.fnmatch(path, pattern) for pattern in validate), path
        entries = ASSEMBLY.publication_matrix("all", [path])["include"]
        assert {entry["ampel_pack"] for entry in entries} == set(ASSEMBLY.PACK_DOMAINS)


@pytest.mark.parametrize("domain", ["branch-protection", "security-hygiene"])
def test_policy_content_triggers_validation_and_publication(domain: str) -> None:
    path = f"compliance/ampel/{domain}/policy.json"
    for name, event in (
        ("ci_publish_complypack.yml", "push"),
        ("ci_test_ampel.yml", "pull_request"),
    ):
        patterns = workflow(name)["on"][event]["paths"]
        assert any(fnmatch.fnmatch(path, pattern) for pattern in patterns), (name, path)


@pytest.mark.parametrize(
    "path",
    [
        "Makefile",
        "requirements.txt",
        "pytest.ini",
        "ruff.toml",
        ".yamllint.yml",
        "tests/conftest.py",
        "tests/test_ampel_complypack_publish.py",
        "tests/test_ampel_granular_policies.py",
        "tests/test_lint_policies.py",
        "tests/fixtures/ampel-security-hygiene/deploy-key-contracts.yaml",
        "tests/fixtures/ampel-security-hygiene/granular-contracts.yaml",
        ".github/workflows/ci_test_ampel.yml",
        ".github/workflows/reusable_compliance.yml",
        "docs/AMPEL_SECURITY_HYGIENE.md",
        "docs/AMPEL_POLICY_INPUTS.md",
        "openspec/changes/ampel-security-hygiene/design.md",
    ],
)
def test_validation_dependencies_run_tests_without_triggering_publication(path: str) -> None:
    publish = workflow("ci_publish_complypack.yml")["on"]["push"]["paths"]
    validate = workflow("ci_test_ampel.yml")["on"]["pull_request"]["paths"]
    assert not any(fnmatch.fnmatch(path, pattern) for pattern in publish), path
    assert any(fnmatch.fnmatch(path, pattern) for pattern in validate), path
    assert ASSEMBLY.publication_matrix("all", [path]) == {"include": []}


def test_new_pack_release_is_blocked_even_if_files_are_added() -> None:
    for pack in ("security-hygiene", "repository-security"):
        with pytest.raises(ValueError, match="release blocked"):
            ASSEMBLY.require_release_ready(pack)
    ASSEMBLY.require_release_ready("branch-protection")


def test_all_action_pins_and_permissions() -> None:
    for name in (
        "ci_publish_complypack.yml",
        "reusable_publish_complypack.yml",
        "reusable_publish_ampel_pack.yml",
        "ci_test_ampel.yml",
    ):
        data = workflow(name)
        assert all(value == "none" for value in data["permissions"].values())
        for job in data["jobs"].values():
            assert "write-all" not in job.get("permissions", {})
            for step in job.get("steps", []):
                uses = step.get("uses")
                if uses and not uses.startswith("./"):
                    assert re.fullmatch(r"[^@]+@[a-f0-9]{40}", uses), uses
