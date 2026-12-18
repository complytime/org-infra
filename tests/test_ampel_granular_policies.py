# SPDX-License-Identifier: Apache-2.0
"""Execute every additional canonical hygiene policy, not generated substitutes."""

import copy
import json
import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.test_ampel_security_hygiene import (
    FIXTURES,
    PROVIDER_TIMEOUT_SECONDS,
    ROOT,
    SUBJECT_HASH,
    evaluate,
    host_probe,
    require_ampel,
    synthetic_gemara,
)

CONTRACT = yaml.safe_load((FIXTURES / "granular-contracts.yaml").read_text())
POLICY_DIR = ROOT / "compliance/ampel/security-hygiene"
COMBINATIONS = [
    (identity, platform)
    for identity, contract in CONTRACT["policies"].items()
    for platform in contract["platforms"]
]
LIFECYCLE = [
    pair
    for pair in COMBINATIONS
    if CONTRACT["policies"][pair[0]]["family"] in {"age", "inactivity", "expiration"}
]
MEMBERS = [pair for pair in COMBINATIONS if CONTRACT["policies"][pair[0]]["family"] == "mfa"]


def policy_for(identity: str) -> dict[str, Any]:
    """Read the canonical file on every invocation so tests cannot mask policy drift."""
    return json.loads((POLICY_DIR / f"{identity}.json").read_text())


def statement_for(identity: str, platform: str, healthy: bool = True) -> dict[str, Any]:
    """Provide explicit local facts; normalized fields are not claimed as native APIs."""
    contract = CONTRACT["policies"][identity]
    data = {
        "collection": {
            **copy.deepcopy(CONTRACT["collection"]),
            **copy.deepcopy(contract.get("collection", {})),
        },
        "evaluation_time": CONTRACT["evaluation_time"],
        "values": copy.deepcopy(contract["valid" if healthy else "invalid"]),
    }
    if "baseline" in contract:
        data["baseline"] = copy.deepcopy(contract["baseline"])
    return {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [
            {
                "name": f"https://{platform}.com/example/synthetic",
                "digest": {"sha256": SUBJECT_HASH.removeprefix("sha256:")},
            }
        ],
        "predicateType": (f"{CONTRACT['predicate_prefix']}/{platform}/{contract['predicate']}/v1"),
        "predicate": data,
    }


def assert_status(
    identity: str, statement: dict[str, Any], expected: str, directory: Path
) -> None:
    """Assert both the actual result and canonical policy correlation."""
    result = evaluate(require_ampel(), directory, policy_for(identity), statement)
    assert result["status"].upper() == expected, result
    assert result["results"][0]["policy"]["id"] == identity


def timestamp_before(days: int, seconds: int = 0) -> str:
    """Return deterministic UTC boundary facts rather than depending on wall time."""
    instant = datetime.fromisoformat(CONTRACT["evaluation_time"].replace("Z", "+00:00"))
    return (instant - timedelta(days=days, seconds=seconds)).isoformat().replace("+00:00", "Z")


@pytest.mark.ampel
@pytest.mark.parametrize(("identity", "platform"), COMBINATIONS)
@pytest.mark.parametrize("healthy", [True, False])
def test_canonical_policy_positive_and_negative(
    identity: str, platform: str, healthy: bool, tmp_path: Path
) -> None:
    assert_status(
        identity,
        statement_for(identity, platform, healthy),
        "PASS" if healthy else "FAIL",
        tmp_path,
    )


@pytest.mark.ampel
@pytest.mark.parametrize(("identity", "platform"), COMBINATIONS)
@pytest.mark.parametrize(
    "failure",
    [
        "denied",
        "redacted",
        "stale",
        "truncated",
        "missing",
        "http-error",
        "pagination",
        "collection-type",
        "collection-absent",
        "values-absent",
        "values-type",
    ],
)
def test_canonical_policy_rejects_insufficient_evidence(
    identity: str, platform: str, failure: str, tmp_path: Path
) -> None:
    statement = statement_for(identity, platform)
    data = statement["predicate"]
    if failure in {"denied", "redacted", "stale", "truncated", "missing"}:
        data["collection"]["quality"] = failure
    elif failure == "http-error":
        data["collection"]["http_status"] = 403
    elif failure == "pagination":
        data["collection"]["pagination_complete"] = False
    elif failure == "collection-type":
        data["collection"] = "complete"
    elif failure == "collection-absent":
        del data["collection"]
    elif failure == "values-absent":
        del data["values"]
    else:
        data["values"] = "not-an-inventory"
    assert_status(identity, statement, "FAIL", tmp_path)


@pytest.mark.ampel
@pytest.mark.parametrize(("identity", "platform"), COMBINATIONS)
def test_canonical_policy_unrelated_predicate_is_not_compliance(
    identity: str, platform: str, tmp_path: Path
) -> None:
    statement = statement_for(identity, platform)
    statement["predicateType"] = "https://example.invalid/unrelated/v1"
    assert_status(identity, statement, "SKIP", tmp_path)


@pytest.mark.ampel
@pytest.mark.parametrize(("identity", "platform"), COMBINATIONS)
def test_canonical_policy_rejects_conflicting_snapshots(
    identity: str, platform: str, tmp_path: Path
) -> None:
    statement = statement_for(identity, platform)
    conflicting = statement_for(identity, platform, False)
    result = evaluate(require_ampel(), tmp_path, policy_for(identity), statement, (conflicting,))
    assert result["status"].upper() == "FAIL", result


@pytest.mark.ampel
@pytest.mark.parametrize(("identity", "platform"), COMBINATIONS)
def test_complete_empty_inventory_is_valid(identity: str, platform: str, tmp_path: Path) -> None:
    statement = statement_for(identity, platform)
    if CONTRACT["policies"][identity]["family"] == "job-token":
        statement["predicate"]["values"].update(
            {"projects": [], "groups": [], "effective_permissions": []}
        )
    else:
        statement["predicate"]["values"] = []
    assert_status(identity, statement, "PASS", tmp_path)


@pytest.mark.ampel
@pytest.mark.parametrize(("identity", "platform"), LIFECYCLE)
@pytest.mark.parametrize(
    "failure",
    [
        "missing-time",
        "future",
        "missing-state",
        "wrong-state-type",
        "unknown-source",
        "wrong-record-type",
    ],
)
def test_lifecycle_missing_and_inconsistent_facts(
    identity: str, platform: str, failure: str, tmp_path: Path
) -> None:
    statement = statement_for(identity, platform)
    data = statement["predicate"]
    record = data["values"][0]
    family = CONTRACT["policies"][identity]["family"]
    field = {"age": "created_at", "inactivity": "last_used_at", "expiration": "expires_at"}[family]
    state = "enabled" if "deploy-key" in identity else "active"
    if failure == "missing-time":
        del record[field]
    elif failure == "future":
        # Future expiry is valid; at/past expiry is not.
        record[field] = timestamp_before(1 if family == "expiration" else -1)
    elif failure == "missing-state":
        del record[state]
    elif failure == "wrong-state-type":
        record[state] = "false"
    elif failure == "unknown-source":
        if family == "inactivity":
            record["usage_state"] = "unknown"
        else:
            record[f"{field}_source"] = "secret-storage"
    else:
        data["values"] = [True]
    assert_status(identity, statement, "FAIL", tmp_path)


@pytest.mark.ampel
@pytest.mark.parametrize(("identity", "platform"), LIFECYCLE)
def test_disabled_credentials_do_not_require_lifecycle_fields(
    identity: str, platform: str, tmp_path: Path
) -> None:
    statement = statement_for(identity, platform)
    record = {"enabled": False} if "deploy-key" in identity else {"active": False, "revoked": True}
    statement["predicate"]["values"] = [record]
    assert_status(identity, statement, "PASS", tmp_path)


@pytest.mark.ampel
@pytest.mark.parametrize(
    ("identity", "platform"),
    [pair for pair in LIFECYCLE if CONTRACT["policies"][pair[0]]["family"] == "inactivity"],
)
@pytest.mark.parametrize(
    ("age_days", "seconds", "state", "expected"),
    [
        (30, 0, "never-used", "PASS"),
        (30, 1, "never-used", "FAIL"),
        (0, 0, "unknown", "FAIL"),
        (-1, 0, "never-used", "FAIL"),
    ],
)
def test_never_used_grace_requires_positive_evidence(
    identity: str,
    platform: str,
    age_days: int,
    seconds: int,
    state: str,
    expected: str,
    tmp_path: Path,
) -> None:
    statement = statement_for(identity, platform)
    record = statement["predicate"]["values"][0]
    record.update(
        {
            "usage_state": state,
            "last_used_at": None,
            "created_at": timestamp_before(age_days, seconds),
            "created_at_source": "registration" if "deploy-key" in identity else "issuer",
        }
    )
    assert_status(identity, statement, expected, tmp_path)


@pytest.mark.ampel
@pytest.mark.parametrize(("identity", "platform"), LIFECYCLE)
def test_malformed_timestamp_cannot_be_a_pass(
    identity: str, platform: str, tmp_path: Path
) -> None:
    statement = statement_for(identity, platform)
    family = CONTRACT["policies"][identity]["family"]
    field = {"age": "created_at", "inactivity": "last_used_at", "expiration": "expires_at"}[family]
    statement["predicate"]["values"][0][field] = "2026-99-99T00:00:00Z"
    with pytest.raises(RuntimeError, match="Ampel execution failed|invalid Ampel evaluation"):
        evaluate(require_ampel(), tmp_path, policy_for(identity), statement)


@pytest.mark.ampel
@pytest.mark.parametrize(("identity", "platform"), LIFECYCLE)
@pytest.mark.parametrize(
    "case",
    [
        "evaluation-absent",
        "evaluation-zone",
        "expired-active",
        "future-created",
        "use-before-created",
    ],
)
def test_lifecycle_consistency_is_required_independently_of_threshold(
    identity: str, platform: str, case: str, tmp_path: Path
) -> None:
    statement = statement_for(identity, platform)
    data = statement["predicate"]
    record = data["values"][0]
    if case == "evaluation-absent":
        del data["evaluation_time"]
    elif case == "evaluation-zone":
        data["evaluation_time"] = "2026-12-17T00:00:00"
    elif case == "expired-active":
        if "deploy-key" in identity:
            # Deploy keys have no required expiry; their registration/use must be coherent.
            record["last_used_at"] = timestamp_before(-1)
        else:
            record["expires_at"] = timestamp_before(1)
    elif case == "future-created":
        record["created_at"] = timestamp_before(-1)
    else:
        record.update({"created_at": timestamp_before(1), "last_used_at": timestamp_before(2)})
    assert_status(identity, statement, "FAIL", tmp_path)


@pytest.mark.ampel
@pytest.mark.parametrize(("identity", "platform"), LIFECYCLE)
def test_invalid_evaluation_instant_is_rejected_even_for_empty_inventory(
    identity: str, platform: str, tmp_path: Path
) -> None:
    statement = statement_for(identity, platform)
    statement["predicate"].update({"values": [], "evaluation_time": "2026-99-99T00:00:00Z"})
    with pytest.raises(RuntimeError, match="Ampel execution failed|invalid Ampel evaluation"):
        evaluate(require_ampel(), tmp_path, policy_for(identity), statement)


@pytest.mark.ampel
@pytest.mark.parametrize(
    ("identity", "platform"), [pair for pair in LIFECYCLE if "deploy-key" not in pair[0]]
)
def test_active_revoked_token_is_inconsistent(
    identity: str, platform: str, tmp_path: Path
) -> None:
    statement = statement_for(identity, platform)
    statement["predicate"]["values"][0]["revoked"] = True
    assert_status(identity, statement, "FAIL", tmp_path)


@pytest.mark.ampel
@pytest.mark.parametrize("platform", ["github", "gitlab"])
@pytest.mark.parametrize("value", [None, "2026-12-18", False])
def test_unknown_nonexpiring_or_unresolved_date_only_expiry_never_passes(
    platform: str, value: Any, tmp_path: Path
) -> None:
    identity = "require-token-expiration"
    statement = statement_for(identity, platform)
    statement["predicate"]["values"][0]["expires_at"] = value
    assert_status(identity, statement, "FAIL", tmp_path)


@pytest.mark.ampel
@pytest.mark.parametrize(
    ("identity", "platform"),
    [pair for pair in LIFECYCLE if CONTRACT["policies"][pair[0]]["family"] == "inactivity"],
)
@pytest.mark.parametrize(
    "case", ["null-known", "never-with-use", "string-state", "missing-source"]
)
def test_inactivity_unknown_and_contradictory_use_cannot_pass(
    identity: str, platform: str, case: str, tmp_path: Path
) -> None:
    statement = statement_for(identity, platform)
    record = statement["predicate"]["values"][0]
    if case == "null-known":
        record["last_used_at"] = None
    elif case == "never-with-use":
        record["usage_state"] = "never-used"
        record["created_at"] = timestamp_before(0)
        record["created_at_source"] = "registration" if "deploy-key" in identity else "issuer"
    elif case == "string-state":
        record["usage_state"] = True
    else:
        record.update(
            {"usage_state": "never-used", "last_used_at": None, "created_at": timestamp_before(0)}
        )
    assert_status(identity, statement, "FAIL", tmp_path)


@pytest.mark.ampel
@pytest.mark.parametrize(
    ("identity", "platform"),
    [pair for pair in COMBINATIONS if CONTRACT["policies"][pair[0]]["family"] != "job-token"],
)
def test_one_bad_record_cannot_hide_among_healthy_records(
    identity: str, platform: str, tmp_path: Path
) -> None:
    statement = statement_for(identity, platform)
    statement["predicate"]["values"].extend(
        copy.deepcopy(CONTRACT["policies"][identity]["invalid"])
    )
    assert_status(identity, statement, "FAIL", tmp_path)


@pytest.mark.ampel
@pytest.mark.parametrize(("identity", "platform"), MEMBERS)
@pytest.mark.parametrize(
    "case",
    [
        "bot",
        "application",
        "unknown",
        "service-account",
        "enforcement-only",
        "sso-only",
        "wrong-field",
        "partial",
    ],
)
def test_member_mfa_scope_and_identity_rules(
    identity: str, platform: str, case: str, tmp_path: Path
) -> None:
    statement = statement_for(identity, platform)
    data = statement["predicate"]
    field = "mfa_enabled" if platform == "github" else "two_factor_enabled"
    if case in {"bot", "application", "unknown"}:
        data["values"] = [{"identity_type": case}]
    elif case == "service-account":
        data["values"] = [{"identity_type": "human", "login": "service-bot", field: False}]
    elif case == "partial":
        data["collection"]["access_sources"]["inherited"] = False
    else:
        del data["values"][0][field]
        data["values"][0][
            {
                "enforcement-only": "mfa_enforced",
                "sso-only": "sso",
                "wrong-field": "two_factor_enabled" if platform == "github" else "mfa_enabled",
            }[case]
        ] = True
    assert_status(
        identity, statement, "PASS" if case in {"bot", "application"} else "FAIL", tmp_path
    )


@pytest.mark.ampel
@pytest.mark.parametrize(
    "case",
    [
        "workflow-write",
        "job-write",
        "oidc",
        "read-all",
        "defaults-only",
        "reusable-missing",
        "malformed",
        "deny-all",
    ],
)
def test_workflow_effective_permissions_not_defaults(case: str, tmp_path: Path) -> None:
    identity = "restrict-workflow-token-permissions-github"
    statement = statement_for(identity, "github")
    data = statement["predicate"]
    if case == "defaults-only":
        data["collection"]["coverage"] = {"defaults": True}
    elif case == "reusable-missing":
        data["collection"]["coverage"]["reusable_workflows"] = False
    else:
        permissions = {
            "workflow-write": {"contents": "write"},
            "job-write": {"packages": "write"},
            "oidc": {"id-token": "write"},
            "read-all": {"contents": "read", "issues": "read"},
            "malformed": {"contents": True},
            "deny-all": {},
        }[case]
        data["values"].append(
            {"workflow": "synthetic.yml", "job": "override", "permissions": permissions}
        )
    assert_status(
        identity, statement, "PASS" if case in {"read-all", "deny-all"} else "FAIL", tmp_path
    )


@pytest.mark.ampel
@pytest.mark.parametrize(
    "case",
    [
        "disabled",
        "group",
        "scope",
        "missing-baseline",
        "unattributed-baseline",
        "partial",
        "id-type",
    ],
)
def test_gitlab_effective_job_token_grants_against_authorized_baseline(
    case: str, tmp_path: Path
) -> None:
    identity = "restrict-ci-job-token-access-gitlab"
    statement = statement_for(identity, "gitlab")
    data = statement["predicate"]
    if case == "disabled":
        data["values"]["enabled"] = False
    elif case == "group":
        data["values"]["groups"].append({"id": 999})
    elif case == "scope":
        data["values"]["effective_permissions"].append("WRITE_REPOSITORIES")
    elif case == "missing-baseline":
        del data["baseline"]
    elif case == "unattributed-baseline":
        data["baseline"]["reference"] = ""
    elif case == "partial":
        data["collection"]["effective_scope_complete"] = False
    else:
        data["values"]["projects"][0]["target_project_id"] = "101"
    assert_status(identity, statement, "FAIL", tmp_path)


@pytest.mark.ampel
@pytest.mark.parametrize(("identity", "platform"), COMBINATIONS)
@pytest.mark.parametrize("healthy", [True, False])
def test_canonical_policies_through_pinned_host_provider(
    host_probe: Path, identity: str, platform: str, healthy: bool, tmp_path: Path
) -> None:
    """Require each actual policy ID and outcome to survive Generate/Scan/report."""
    executable = require_ampel()
    # Isolate the selected canonical file without inventing a replacement policy.
    staged = tmp_path / "policies"
    staged.mkdir()
    (staged / f"{identity}.json").write_bytes((POLICY_DIR / f"{identity}.json").read_bytes())
    synthetic_gemara(tmp_path, (identity,))
    evidence = tmp_path / "evidence.intoto.json"
    statement = statement_for(identity, platform, healthy)
    evidence.write_text(json.dumps(statement))
    result = subprocess.run(
        [
            str(host_probe),
            str(staged),
            str(evidence),
            statement["subject"][0]["name"],
            "complete",
            str(tmp_path),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=PROVIDER_TIMEOUT_SECONDS,
        env={**os.environ, "PATH": str(Path(executable).parent) + os.pathsep + os.environ["PATH"]},
    )
    assert result.returncode == 0, f"{result.stderr}\n{result.stdout}"
    report = json.loads(result.stdout)
    assessments = report["Response"]["Assessments"]
    assert [item["RequirementID"] for item in assessments] == [identity]
    assert assessments[0]["Evidence"]
    log = json.loads((tmp_path / report["LogPath"]).read_text())
    assert log["result"] == ("Passed" if healthy else "Failed"), log


def test_all_ten_hygiene_policies_have_actual_behavioral_contracts() -> None:
    expected = set(CONTRACT["policies"]) | {"require-read-only-deploy-keys"}
    assert {path.stem for path in POLICY_DIR.glob("*.json")} == expected
    assert len(expected) == 10
    for identity, contract in CONTRACT["policies"].items():
        policy = policy_for(identity)
        assert policy["id"] == identity
        assert set(policy["tenets"][0]["predicates"]["types"]) == {
            f"{CONTRACT['predicate_prefix']}/{platform}/{contract['predicate']}/v1"
            for platform in contract["platforms"]
        }
