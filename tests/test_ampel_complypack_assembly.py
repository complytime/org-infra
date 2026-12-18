# SPDX-License-Identifier: Apache-2.0
"""Exact-byte and failure-path tests for canonical Ampel pack assembly."""

import importlib.util
import json
import re
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/assemble-ampel-complypack.py"
SPEC = importlib.util.spec_from_file_location("ampel_assembly", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
ASSEMBLY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ASSEMBLY)


def create_policy(root: Path, domain: str, filename: str, identity: str) -> Path:
    """Create test-local canonical content, preserving intentional source bytes."""
    path = root / "compliance/ampel" / domain / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "id": identity,
                "when": {"expression": "true"},
                "tenets": [{"id": "01", "code": "true"}],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return path


@pytest.fixture
def source_tree(tmp_path: Path) -> Path:
    root = tmp_path / "source"
    create_policy(root, "branch-protection", "shared.json", "branch-check")
    create_policy(root, "security-hygiene", "shared.json", "hygiene-check")
    for domain in ("branch-protection", "security-hygiene"):
        (root / "compliance/ampel" / domain / "README.md").write_text("not a policy\n")
    fixture = root / "tests/fixtures/ignored.json"
    fixture.parent.mkdir(parents=True)
    fixture.write_text('{"id":"not-a-policy"}\n')
    return root


@pytest.mark.parametrize("selection", tuple(ASSEMBLY.PACK_DOMAINS))
def test_assembly_preserves_exact_sources(
    selection: str, source_tree: Path, tmp_path: Path
) -> None:
    output = tmp_path / "stage"
    result = ASSEMBLY.assemble(source_tree, selection, output)
    expected = {Path(domain) / "shared.json" for domain in ASSEMBLY.PACK_DOMAINS[selection]}
    assert {path.relative_to(output) for path in output.rglob("*") if path.is_file()} == expected
    assert set(result["policies"]) == {str(path) for path in expected}
    identities = []
    for relative in expected:
        assert (output / relative).read_bytes() == (
            source_tree / "compliance/ampel" / relative
        ).read_bytes()
        identities.append(json.loads((output / relative).read_bytes())["id"])
    assert len(identities) == len(set(identities))
    assert result["complypack_id"] == f"io.complytime.ampel-{selection}"
    assert result["image_name"] == f"complytime/complypack-ampel-{selection}"
    assert result["evaluator_id"] == "ampel"


def test_unknown_selection_fails(source_tree: Path, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown Ampel pack"):
        ASSEMBLY.assemble(source_tree, "unknown", tmp_path / "stage")
    assert not (tmp_path / "stage").exists()


def test_duplicate_ids_fail_before_staging(source_tree: Path, tmp_path: Path) -> None:
    create_policy(source_tree, "security-hygiene", "shared.json", "branch-check")
    with pytest.raises(ValueError, match="duplicate policy ID.*shared.json"):
        ASSEMBLY.assemble(source_tree, "repository-security", tmp_path / "stage")
    assert not (tmp_path / "stage").exists()


def test_caller_owned_directory_is_preserved(source_tree: Path, tmp_path: Path) -> None:
    output = tmp_path / "owned"
    output.mkdir()
    sentinel = output / "user-work.txt"
    sentinel.write_text("preserve me")
    with pytest.raises(ValueError, match="refusing reuse"):
        ASSEMBLY.assemble(source_tree, "branch-protection", output)
    assert sentinel.read_text() == "preserve me"


def test_canonical_output_is_rejected(source_tree: Path) -> None:
    with pytest.raises(ValueError, match="overlap canonical"):
        ASSEMBLY.assemble(
            source_tree,
            "branch-protection",
            source_tree / "compliance/ampel/branch-protection/stage",
        )


@pytest.mark.parametrize("symlink_kind", ["policy", "domain", "source-parent", "output-parent"])
def test_symlinks_are_rejected(symlink_kind: str, source_tree: Path, tmp_path: Path) -> None:
    output = tmp_path / "stage"
    directory = source_tree / "compliance/ampel"
    if symlink_kind == "policy":
        (directory / "branch-protection/link.json").symlink_to(
            directory / "security-hygiene/shared.json"
        )
    elif symlink_kind == "domain":
        other = tmp_path / "linked-source"
        (directory / "branch-protection").rename(other)
        (directory / "branch-protection").symlink_to(other, target_is_directory=True)
    elif symlink_kind == "source-parent":
        other = tmp_path / "linked-source"
        directory.rename(other)
        directory.symlink_to(other, target_is_directory=True)
    else:
        parent = tmp_path / "linked-parent"
        parent.symlink_to(source_tree, target_is_directory=True)
        output = parent / "stage"
    with pytest.raises(ValueError, match="symlink"):
        ASSEMBLY.assemble(source_tree, "branch-protection", output)
    assert not output.exists()


def test_missing_hygiene_does_not_produce_incomplete_union(tmp_path: Path) -> None:
    create_policy(tmp_path, "branch-protection", "one.json", "one")
    with pytest.raises(ValueError, match="missing.*canonical domain"):
        ASSEMBLY.assemble(tmp_path, "repository-security", tmp_path / "stage")
    assert not (tmp_path / "stage").exists()


def test_empty_hygiene_does_not_produce_empty_pack(tmp_path: Path) -> None:
    (tmp_path / "compliance/ampel/security-hygiene").mkdir(parents=True)
    with pytest.raises(ValueError, match="no policies"):
        ASSEMBLY.assemble(tmp_path, "security-hygiene", tmp_path / "stage")
    assert not (tmp_path / "stage").exists()


@pytest.mark.parametrize("selection", tuple(ASSEMBLY.PACK_DOMAINS))
def test_actual_policy_inventory_assembles_without_enabling_release(
    selection: str, tmp_path: Path
) -> None:
    output = tmp_path / "stage"
    result = ASSEMBLY.assemble(ROOT, selection, output)
    expected = {
        path.relative_to(ROOT / "compliance/ampel")
        for domain in ASSEMBLY.PACK_DOMAINS[selection]
        for path in (ROOT / "compliance/ampel" / domain).glob("*.json")
    }
    assert (
        len(expected)
        == {"branch-protection": 5, "security-hygiene": 10, "repository-security": 15}[selection]
    )
    assert set(result["policies"]) == {str(path) for path in expected}
    for relative in expected:
        assert (output / relative).read_bytes() == (
            ROOT / "compliance/ampel" / relative
        ).read_bytes()
    assert result["release_ready"] is (selection == "branch-protection")


@pytest.mark.parametrize("contents", ['{"id":', '{"id":"bad"}', '{"id":false}'])
def test_malformed_policy_fails(contents: str, source_tree: Path, tmp_path: Path) -> None:
    path = source_tree / "compliance/ampel/branch-protection/shared.json"
    path.write_text(contents)
    with pytest.raises(ValueError, match="invalid policy"):
        ASSEMBLY.assemble(source_tree, "branch-protection", tmp_path / "stage")


def test_cli_metadata_preserves_existing_identity() -> None:
    result = subprocess.run(
        ["python3", str(SCRIPT), "--pack", "branch-protection", "--metadata"],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    assert json.loads(result.stdout) == {
        "ampel_pack": "branch-protection",
        "domains": ["branch-protection"],
        "complypack_id": "io.complytime.ampel-branch-protection",
        "image_name": "complytime/complypack-ampel-branch-protection",
        "evaluator_id": "ampel",
        "release_ready": True,
    }


def test_cli_invalid_selection_fails_before_output(tmp_path: Path) -> None:
    output = tmp_path / "stage"
    result = subprocess.run(
        ["python3", str(SCRIPT), "--pack", "bad", "--output", str(output)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode != 0
    assert "invalid choice" in result.stderr
    assert not output.exists()


def test_cli_changed_paths_come_from_stdin_not_arbitrary_files() -> None:
    result = subprocess.run(
        ["python3", str(SCRIPT), "--pack", "all", "--matrix", "--changed-files-stdin"],
        input="compliance/ampel/security-hygiene/require-token-max-age.json\n",
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    assert [item["ampel_pack"] for item in json.loads(result.stdout)["include"]] == [
        "security-hygiene",
        "repository-security",
    ]


@pytest.mark.parametrize(
    "arguments",
    [
        ["--matrix", "--changed-files", "/etc/passwd"],
        ["--metadata", "--changed-files-stdin"],
    ],
)
def test_cli_rejects_path_input_and_stdin_in_wrong_mode(arguments: list[str]) -> None:
    result = subprocess.run(
        ["python3", str(SCRIPT), "--pack", "all", *arguments],
        input="",
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode != 0
    assert result.stdout == ""


def test_documentation_previews_are_parseable_proposed_fragments() -> None:
    document = (ROOT / "docs/AMPEL_SECURITY_HYGIENE.md").read_text(encoding="utf-8")
    fragments = re.findall(r"```yaml\n(.*?)```", document, re.DOTALL)
    assert len(fragments) == 2
    for fragment, selection in zip(fragments, ("security-hygiene", "repository-security")):
        parsed = yaml.safe_load(fragment)
        assert set(parsed) == {"policies", "complypacks"}
        assert parsed["policies"][0]["id"] == selection
        assert parsed["complypacks"][0]["url"] == (
            f"quay.io/{ASSEMBLY.metadata(selection)['image_name']}:v1.0.0"
        )
    assert "partial configuration fragments are not runnable deployments" in document
    assert "illustrative, not published releases" in document
