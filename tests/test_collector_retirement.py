# SPDX-License-Identifier: Apache-2.0

"""Guard the retired Collector's exclusion from organization automation."""

import importlib
import json
import shlex
import sys
from pathlib import Path
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
COLLECTOR_REPO = "complytime-collector-components"
ACTIVE_REPO = "complyctl"

sys.path.insert(0, str(ROOT / "scripts"))
sync_targets = importlib.import_module("sync-compliance-targets")
sync_labels = importlib.import_module("sync-labels")


def test_repository_sync_excludes_collector_without_disabling_active_repos() -> None:
    config = yaml.safe_load((ROOT / "sync-config.yml").read_text())

    assert COLLECTOR_REPO in config["exclude_repos"]
    assert ACTIVE_REPO not in config["exclude_repos"]
    assert COLLECTOR_REPO not in config["dependabot"]["overrides"]
    assert ACTIVE_REPO in config["dependabot"]["overrides"]


def test_label_sync_skips_collector_and_preserves_active_repos() -> None:
    policy = json.loads((ROOT / "labels-policy.json").read_text())
    repositories = [{"name": COLLECTOR_REPO}, {"name": ACTIVE_REPO}]

    with patch.object(sync_labels, "gh_paginate", return_value=repositories):
        selected = sync_labels.list_repos(
            "test-token", policy["org"], include=None, exclude=policy["exclude_repos"],
        )

    assert selected == [ACTIVE_REPO]


def test_compliance_sync_does_not_restore_retired_collector() -> None:
    config = yaml.safe_load((ROOT / ".complytime/complytime.yaml").read_text())
    targets = sync_targets.extract_complytime_repos(config)
    assert COLLECTOR_REPO not in targets
    assert ACTIVE_REPO in targets

    workflow_path = ROOT / ".github/workflows/sync_compliance_targets.yml"
    workflow = yaml.safe_load(workflow_path.read_text())
    steps = workflow["jobs"]["sync-targets"]["steps"]
    sync_step = next(step for step in steps if step.get("id") == "sync")
    arguments = shlex.split(sync_step["run"])
    excluded = set(arguments[arguments.index("--exclude") + 1].split(","))
    assert COLLECTOR_REPO in excluded
    assert ACTIVE_REPO not in excluded

    inventory = {COLLECTOR_REPO, ACTIVE_REPO}
    active_targets = {ACTIVE_REPO}
    assert sync_targets.compute_drift(inventory, active_targets) == ({COLLECTOR_REPO}, set())
    assert sync_targets.compute_drift(inventory - excluded, active_targets) == (set(), set())
