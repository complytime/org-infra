# SPDX-License-Identifier: Apache-2.0
"""Read source refs from the actual production checkout steps, not YAML text."""

import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
SOURCE_WORKFLOW = ROOT / ".github/workflows/reusable_compliance.yml"
SOURCE_JOB_ID = "github-branch-protection-scan"
CHECKOUT_ACTION = "actions/checkout"
STABLE_RELEASE_PATTERN = re.compile(r"v\d+\.\d+\.\d+")
SOURCE_REPOSITORIES = json.loads((ROOT / "renovate.json").read_text())["packageRules"][0][
    "matchDepNames"
]
SOURCE_CHECKOUTS = {
    f"source-{repository.split('/')[1]}": repository for repository in SOURCE_REPOSITORIES
}


def _source_steps(content: str) -> list[dict[str, Any]]:
    """Load the intended job's steps, rejecting malformed workflow structures."""
    workflow = yaml.safe_load(content)
    if not isinstance(workflow, dict) or not isinstance(workflow.get("jobs"), dict):
        raise ValueError("Workflow must define jobs")
    job = workflow["jobs"].get(SOURCE_JOB_ID)
    if not isinstance(job, dict) or not isinstance(job.get("steps"), list):
        raise ValueError(f"Missing source checkout steps in job: {SOURCE_JOB_ID}")

    for step in job["steps"]:
        if not isinstance(step, dict):
            raise ValueError("Workflow steps must be mappings")
    return job["steps"]


def _is_checkout(step: dict[str, Any]) -> bool:
    uses = step.get("uses")
    return isinstance(uses, str) and uses.startswith(f"{CHECKOUT_ACTION}@")


def _reject_unexpected_checkout(step: dict[str, Any]) -> None:
    """Permit the implicit caller checkout but no unrecognized source checkout."""
    if not _is_checkout(step):
        return
    inputs = step.get("with", {})
    if not isinstance(inputs, dict):
        raise ValueError(f"Invalid checkout inputs: {step.get('id')}")
    if "repository" in inputs:
        raise ValueError(f"Unexpected source checkout: {inputs['repository']}")


def _checkout_ref(step: dict[str, Any], repository: str) -> str:
    """Validate the action and inputs of one identified production source step."""
    step_id = step["id"]
    if not _is_checkout(step) or not step["uses"].split("@", 1)[1]:
        raise ValueError(f"Source step must use {CHECKOUT_ACTION}: {step_id}")
    inputs = step.get("with", {})
    if not isinstance(inputs, dict):
        raise ValueError(f"Invalid checkout inputs: {step_id}")
    if inputs.get("repository") != repository:
        raise ValueError(f"Unexpected repository for {step_id}: {inputs.get('repository')}")
    ref = inputs.get("ref")
    if not isinstance(ref, str) or STABLE_RELEASE_PATTERN.fullmatch(ref) is None:
        raise ValueError(f"Missing stable release checkout: {repository}")
    return ref


def extract_dependencies(content: str) -> dict[str, str]:
    """Return release refs after validating each intended checkout's YAML structure.

    Raise ValueError for missing, duplicate, unexpected, or invalid source checkouts,
    and yaml.YAMLError for malformed YAML.
    """
    refs = {}
    seen_ids = set()
    for step in _source_steps(content):
        step_id = step.get("id")
        if not isinstance(step_id, str) or step_id not in SOURCE_CHECKOUTS:
            _reject_unexpected_checkout(step)
            continue
        if step_id in seen_ids:
            raise ValueError(f"Duplicate source checkout: {step_id}")
        seen_ids.add(step_id)
        repository = SOURCE_CHECKOUTS[step_id]
        refs[repository.split("/")[1]] = _checkout_ref(step, repository)

    missing = set(SOURCE_CHECKOUTS) - seen_ids
    if missing:
        raise ValueError(f"Missing source checkout steps: {', '.join(sorted(missing))}")
    return refs


def main() -> int:
    """Emit one GitHub Actions output line, or fail without emitting partial refs."""
    try:
        refs = extract_dependencies(SOURCE_WORKFLOW.read_text())
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(f"Cannot read compliance source releases: {error}", file=sys.stderr)
        return 1
    print(f"refs={json.dumps(refs, separators=(',', ':'))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
