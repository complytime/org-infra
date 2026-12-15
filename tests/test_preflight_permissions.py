# SPDX-License-Identifier: Apache-2.0
"""Exercise the permission boundary and the actual checkout-free tag script."""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

import pytest
import yaml

from tests.conftest import GitHubActionsLoader

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github/workflows/reusable_release_preflight.yml"
VALIDATED_COMMIT = "a" * 40
OTHER_COMMIT = "b" * 40
TAG_OBJECT = "c" * 40
RELEASE_TAG = "v1.2.3"
REPOSITORY = "example/project"

MOCK_GH = r"""
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
with Path(os.environ["GH_CALL_LOG"]).open("a") as stream:
    stream.write(json.dumps(args) + "\n")
state = json.loads(os.environ["GH_MOCK_STATE"])
endpoint = args[1]
repo = "repos/example/project"
if args[0] != "api":
    raise SystemExit("unexpected CLI command")
if endpoint.startswith(repo + "/git/matching-refs/tags/"):
    if state.get("lookup_failure"):
        raise SystemExit("lookup unavailable")
    ref = state.get("ref")
    refs = [] if ref is None else [{
        "ref": "refs/tags/" + os.environ["RELEASE_TAG"],
        "object": ref,
    }]
    # A prefix match must never be mistaken for the exact tag.
    refs.append({"ref": "refs/tags/" + os.environ["RELEASE_TAG"] + "0",
                 "object": {"type": "commit", "sha": "b" * 40}})
    if state.get("duplicate"):
        refs.append(refs[0])
    print(json.dumps(refs))
elif endpoint.startswith(repo + "/git/tags/"):
    if state.get("peel_failure"):
        raise SystemExit("peel unavailable")
    target = state.get("tag_targets", {}).get(endpoint.rsplit("/", 1)[-1])
    print(json.dumps(target or state.get("peeled", {"type": "commit", "sha": "a" * 40})))
elif endpoint == repo + "/git/tags":
    if state.get("tag_failure"):
        raise SystemExit("tag object refused")
    print(state.get("tag_object", "c" * 40))
elif endpoint == repo + "/git/refs":
    if state.get("ref_failure"):
        raise SystemExit("ref creation refused")
    print("{}")
else:
    raise SystemExit("unexpected endpoint: " + endpoint)
"""


@pytest.fixture
def workflow() -> dict[str, Any]:
    return yaml.load(WORKFLOW_PATH.read_text(), Loader=GitHubActionsLoader)


def test_preflight_permission_boundary(workflow: dict[str, Any]) -> None:
    assert workflow["permissions"] == {}
    assert workflow["concurrency"] == {
        "group": "release-${{ github.repository }}",
        "cancel-in-progress": False,
    }
    jobs = workflow["jobs"]
    assert set(jobs) == {"preflight", "create_tag"}
    assert jobs["preflight"]["permissions"] == {"contents": "read", "checks": "read"}
    assert jobs["create_tag"]["permissions"] == {"contents": "write"}
    assert jobs["create_tag"]["needs"] == "preflight"
    assert "if" not in jobs["create_tag"]  # Default success() blocks a failed validation.
    assert "concurrency" not in jobs["preflight"]
    assert "concurrency" not in jobs["create_tag"]
    assert all(job["timeout-minutes"] == 10 for job in jobs.values())


def test_preflight_handoff_and_public_outputs(workflow: dict[str, Any]) -> None:
    jobs = workflow["jobs"]
    assert jobs["preflight"]["outputs"] == {
        "tag": "${{ inputs.tag }}",
        "head_sha": "${{ steps.check_tag.outputs.head_sha }}",
        "tag_exists_at_head": "${{ steps.check_tag.outputs.tag_exists_at_head }}",
    }
    steps = jobs["create_tag"]["steps"]
    assert len(steps) == 1
    assert "uses" not in steps[0]
    assert steps[0]["env"]["HEAD_SHA"] == "${{ needs.preflight.outputs.head_sha }}"
    assert steps[0]["env"]["RELEASE_TAG"] == "${{ needs.preflight.outputs.tag }}"
    assert steps[0]["env"]["TAG_EXISTS_AT_HEAD"] == (
        "${{ needs.preflight.outputs.tag_exists_at_head }}"
    )
    public = workflow["on"]["workflow_call"]["outputs"]
    for name in ("tag", "tag_created"):
        assert public[name]["value"] == "${{ jobs.create_tag.outputs." + name + " }}"
        assert jobs["create_tag"]["outputs"][name] == (
            "${{ steps.create_tag.outputs." + name + " }}"
        )
    for step in jobs["preflight"]["steps"]:
        assert "tag_push_token" not in json.dumps(step)


def test_permission_regressions_run_in_ci() -> None:
    ci_path = ROOT / ".github/workflows/ci_test_preflight.yml"
    ci = yaml.load(ci_path.read_text(), Loader=GitHubActionsLoader)
    for event in ("push", "pull_request"):
        assert {
            ".github/workflows/ci_dependencies.yml",
            ".github/workflows/reusable_release_preflight.yml",
            ".github/workflows/reusable_deps_reviewer.yml",
            ".github/workflows/reusable_dependabot_reviewer.yml",
            "tests/test_dependencies_workflow.py",
            "tests/test_preflight_permissions.py",
            "tests/test_preflight_token.sh",
            "tests/test_preflight_check_discovery.sh",
        } <= set(ci["on"][event]["paths"])
    commands = {
        step["run"] for step in ci["jobs"]["test-preflight-token"]["steps"] if "run" in step
    }
    assert "make test" in commands
    assert "bash tests/test_preflight_token.sh" in commands
    assert "bash tests/test_preflight_check_discovery.sh" in commands
    job = ci["jobs"]["test-preflight-token"]
    assert job["timeout-minutes"] == 10
    setup = next(step for step in job["steps"] if step.get("name") == "Set up Node")
    assert setup["uses"] == "actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce"
    assert setup["with"]["node-version"] == "24"


@pytest.fixture
def publish(
    workflow: dict[str, Any],
    tmp_path: Path,
) -> Callable[..., tuple[subprocess.CompletedProcess[str], list[list[str]], dict[str, str]]]:
    """Run the workflow script with an isolated CLI and capture all mutations."""
    mock = tmp_path / "gh"
    mock.write_text(f"#!{sys.executable}\n" + MOCK_GH)
    mock.chmod(0o755)
    script = tmp_path / "publish.sh"
    script.write_text(workflow["jobs"]["create_tag"]["steps"][0]["run"])
    call_log = tmp_path / "calls.jsonl"
    output = tmp_path / "output"

    def run(
        state: dict[str, Any] | None = None,
        **overrides: str,
    ) -> tuple[subprocess.CompletedProcess[str], list[list[str]], dict[str, str]]:
        env = {
            **os.environ,
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "GH_CALL_LOG": str(call_log),
            "GH_MOCK_STATE": json.dumps(state or {}),
            "GH_TOKEN": "test-placeholder",
            "GH_REPO": REPOSITORY,
            "RELEASE_TAG": RELEASE_TAG,
            "HEAD_SHA": VALIDATED_COMMIT,
            "TAG_EXISTS_AT_HEAD": "false",
            "GITHUB_OUTPUT": str(output),
            **overrides,
        }
        completed = subprocess.run(
            ["bash", str(script)],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
        )
        calls = (
            [json.loads(line) for line in call_log.read_text().splitlines()]
            if call_log.exists()
            else []
        )
        outputs = (
            dict(line.split("=", 1) for line in output.read_text().splitlines())
            if output.exists()
            else {}
        )
        return completed, calls, outputs

    return run


def test_publish_uses_validated_commit_without_checkout(publish: Callable[..., Any]) -> None:
    completed, calls, outputs = publish()
    assert completed.returncode == 0, completed.stderr
    assert len(calls) == 3
    assert calls[0][1] == f"repos/{REPOSITORY}/git/matching-refs/tags/{RELEASE_TAG}"
    assert calls[1][1] == f"repos/{REPOSITORY}/git/tags"
    assert f"object={VALIDATED_COMMIT}" in calls[1]
    assert "type=commit" in calls[1]
    assert f"tag={RELEASE_TAG}" in calls[1]
    assert calls[2][1] == f"repos/{REPOSITORY}/git/refs"
    assert f"sha={TAG_OBJECT}" in calls[2]
    assert f"ref=refs/tags/{RELEASE_TAG}" in calls[2]
    assert "force" not in " ".join(calls[2]).lower()
    assert outputs == {"tag": RELEASE_TAG, "tag_created": "true"}


@pytest.mark.parametrize("ref_type", ["commit", "tag"])
@pytest.mark.parametrize("previously_existed", ["true", "false"])
def test_publish_existing_tag_is_idempotent(
    publish: Callable[..., Any],
    ref_type: str,
    previously_existed: str,
) -> None:
    ref = {
        "type": ref_type,
        "sha": VALIDATED_COMMIT if ref_type == "commit" else TAG_OBJECT,
    }
    completed, calls, outputs = publish(
        {"ref": ref},
        TAG_EXISTS_AT_HEAD=previously_existed,
    )
    assert completed.returncode == 0, completed.stderr
    assert len(calls) == (2 if ref_type == "tag" else 1)
    assert all(call[1] != f"repos/{REPOSITORY}/git/refs" for call in calls)
    assert outputs == {"tag": RELEASE_TAG, "tag_created": "false"}


@pytest.mark.parametrize(
    "state,previously_existed,message",
    [
        ({"ref": {"type": "commit", "sha": OTHER_COMMIT}}, "false", "conflicts"),
        (
            {
                "ref": {"type": "tag", "sha": TAG_OBJECT},
                "peeled": {"type": "commit", "sha": OTHER_COMMIT},
            },
            "true",
            "conflicts",
        ),
        ({"ref": {"type": "tree", "sha": OTHER_COMMIT}}, "true", "conflicts"),
        (
            {"ref": {"type": "commit", "sha": VALIDATED_COMMIT}, "duplicate": True},
            "true",
            "multiple exact tag refs",
        ),
        ({}, "true", "disappeared"),
        ({"lookup_failure": True}, "false", "lookup unavailable"),
        (
            {"ref": {"type": "tag", "sha": TAG_OBJECT}, "peel_failure": True},
            "true",
            "peel unavailable",
        ),
        ({"tag_failure": True}, "false", "Failed to create tag object"),
        ({"tag_object": ""}, "false", "Invalid annotated tag object"),
        ({"ref_failure": True}, "false", "Failed to create tag ref"),
    ],
)
def test_publish_refuses_failure_without_outputs(
    publish: Callable[..., Any],
    state: dict[str, Any],
    previously_existed: str,
    message: str,
) -> None:
    completed, calls, outputs = publish(state, TAG_EXISTS_AT_HEAD=previously_existed)
    assert completed.returncode != 0
    assert message in completed.stdout + completed.stderr
    assert outputs == {}
    assert all(not any("PATCH" in arg or "--force" in arg for arg in call) for call in calls)
    if not state.get("ref_failure"):
        assert all(call[1] != f"repos/{REPOSITORY}/git/refs" for call in calls)


@pytest.mark.parametrize(
    "overrides",
    [
        {"HEAD_SHA": ""},
        {"HEAD_SHA": "main"},
        {"HEAD_SHA": "a" * 39},
        {"RELEASE_TAG": ""},
        {"RELEASE_TAG": "v1.2.3;touch injected"},
        {"RELEASE_TAG": "v1.2.3+metadata"},
        {"TAG_EXISTS_AT_HEAD": ""},
        {"TAG_EXISTS_AT_HEAD": "maybe"},
    ],
)
def test_publish_rejects_invalid_handoff_before_api(
    publish: Callable[..., Any],
    overrides: dict[str, str],
) -> None:
    completed, calls, outputs = publish(**overrides)
    assert completed.returncode != 0
    assert "Invalid validated tag handoff" in completed.stdout
    assert calls == []
    assert outputs == {}


def test_publish_allowed_prerelease(publish: Callable[..., Any]) -> None:
    completed, calls, outputs = publish(RELEASE_TAG="v1.2.3-rc.1")
    assert completed.returncode == 0, completed.stderr
    assert "tag=v1.2.3-rc.1" in calls[1]
    assert outputs == {"tag": "v1.2.3-rc.1", "tag_created": "true"}


def test_publish_nested_annotated_rerun(publish: Callable[..., Any]) -> None:
    inner_tag = "d" * 40
    completed, calls, outputs = publish(
        {
            "ref": {"type": "tag", "sha": TAG_OBJECT},
            "tag_targets": {
                TAG_OBJECT: {"type": "tag", "sha": inner_tag},
                inner_tag: {"type": "commit", "sha": VALIDATED_COMMIT},
            },
        },
        TAG_EXISTS_AT_HEAD="true",
    )
    assert completed.returncode == 0, completed.stderr
    assert [call[1] for call in calls[1:]] == [
        f"repos/{REPOSITORY}/git/tags/{TAG_OBJECT}",
        f"repos/{REPOSITORY}/git/tags/{inner_tag}",
    ]
    assert outputs == {"tag": RELEASE_TAG, "tag_created": "false"}
