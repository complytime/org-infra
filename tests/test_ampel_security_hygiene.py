# SPDX-License-Identifier: Apache-2.0
"""Actual policy tests and harness probes; offline validation is not deployment."""

import copy
import importlib.util
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/ampel-security-hygiene"
TIMEOUT_SECONDS = 60
PROVIDER_TIMEOUT_SECONDS = 120
SUBJECT_HASH = "sha256:" + "a" * 64
QUALITIES = {"complete", "denied", "redacted", "stale", "truncated", "missing"}
USAGE_STATES = {"known", "unknown", "never-used", "not-applicable"}
RESULTS = {"PASS", "FAIL", "SKIP"}
PLATFORMS = ("github", "gitlab")
BUILD_TIMEOUT_SECONDS = 240


def load_contracts(path: Path) -> dict[str, Any]:
    """Load test contracts, rejecting malformed scope, times, cases, or results."""
    try:
        contract = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(contract, dict) or contract.get("schema_version") != 1:
            raise ValueError("expected contract schema_version 1")
        if contract["readiness"] != "fixture-only":
            raise ValueError("probe contract must remain fixture-only")
        instant = contract["evaluation_time"]
        if not isinstance(instant, str) or not instant.endswith("Z"):
            raise ValueError("evaluation_time must be an explicit UTC string")
        datetime.fromisoformat(instant.replace("Z", "+00:00"))
        if set(contract["scope"]) != set(PLATFORMS):
            raise ValueError("both platform scopes are required")
        for platform, scope in contract["scope"].items():
            if not isinstance(scope, str) or not scope.startswith(f"https://{platform}.com/"):
                raise ValueError("invalid synthetic target scope")
        if not contract["predicate_type"].startswith("https://example.invalid/"):
            raise ValueError("probe predicate must use example.invalid")
        if not (ROOT / contract["baseline"]["reference"]).is_file():
            raise ValueError("baseline reference is missing")
        cases = contract["cases"]
        if not isinstance(cases, list) or not cases:
            raise ValueError("expected non-empty cases")
        identities = set()
        for case in cases:
            if not isinstance(case["id"], str) or not case["id"]:
                raise ValueError("case ID must be non-empty")
            if case["id"] in identities:
                raise ValueError("duplicate case ID")
            identities.add(case["id"])
            if case["quality"] not in QUALITIES or case["usage"] not in USAGE_STATES:
                raise ValueError("unknown evidence quality or usage state")
            if case["expected"] not in RESULTS or not isinstance(case["values"], list):
                raise ValueError("invalid expected result or values")
    except (OSError, KeyError, TypeError, AttributeError, ValueError, yaml.YAMLError) as error:
        raise ValueError(f"invalid evidence contract {path}: {error}") from error
    return contract


def require_ampel(binary: str = "ampel") -> str:
    """Require the Makefile-pinned evaluator; missing/mismatched tools are failures."""
    executable = shutil.which(binary)
    if executable is None:
        raise RuntimeError(f"Ampel is required; executable not found: {binary}")
    version = re.search(
        r"^AMPEL_VERSION := (v[0-9.]+)$", (ROOT / "Makefile").read_text(), re.MULTILINE
    )
    if version is None:
        raise RuntimeError("Makefile must define one pinned AMPEL_VERSION")
    result = subprocess.run(
        [executable, "version"], capture_output=True, text=True, timeout=TIMEOUT_SECONDS
    )
    if result.returncode or not re.search(
        rf"GitVersion:\s+{re.escape(version[1])}(?:\s|$)", result.stdout
    ):
        raise RuntimeError(f"expected Ampel {version[1]}: {result.stdout} {result.stderr}")
    return executable


def probe_policy(predicate_type: str) -> dict[str, Any]:
    """Build a test-only evidence-quality probe, not a native deploy-key policy."""
    return {
        "id": "synthetic-hygiene-probe",
        "when": {"expression": f"predicates.exists(p, p.predicate_type == '{predicate_type}')"},
        "meta": {"description": "Test-only evidence quality and read-only probe"},
        "tenets": [
            {
                "id": "01",
                "code": (
                    "predicates.size() == 1 && "
                    "predicates[0].data.quality == 'complete' && "
                    "type(predicates[0].data.values) == list && "
                    "predicates[0].data.values.all(k, "
                    "has(k.read_only) && type(k.read_only) == bool && k.read_only)"
                ),
                "predicates": {"types": [predicate_type]},
                "assessment": {"message": "Synthetic contract satisfied"},
                "error": {"message": "Synthetic evidence insufficient or write-enabled"},
            }
        ],
    }


def evaluate(
    executable: str,
    directory: Path,
    policy: dict[str, Any],
    statement: dict[str, Any],
    extra_statements: tuple[dict[str, Any], ...] = (),
) -> dict[str, Any]:
    """Run real CEL evaluation; reject operational failure or malformed output."""
    policy_path = directory / "probe-policy.json"
    evidence_path = directory / "probe-evidence.intoto.json"
    result_path = directory / "probe-results.intoto.json"
    policy_path.write_text(json.dumps(policy), encoding="utf-8")
    evidence_path.write_text(json.dumps(statement), encoding="utf-8")
    extra_arguments = []
    for index, extra in enumerate(extra_statements):
        path = directory / f"extra-evidence-{index}.intoto.json"
        path.write_text(json.dumps(extra), encoding="utf-8")
        extra_arguments.extend(["--attestation", str(path)])
    result = subprocess.run(
        [
            executable,
            "verify",
            "--subject-hash",
            SUBJECT_HASH,
            "--policy",
            str(policy_path),
            "--policy-verify=false",
            "--attestation",
            str(evidence_path),
            "--attest-results",
            "--results-path",
            str(result_path),
            "--allow-skip",
            "--exit-code=false",
            "--context-env=false",
            *extra_arguments,
        ],
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        env={**os.environ, "NO_COLOR": "1"},
    )
    if result.returncode:
        raise RuntimeError(f"Ampel execution failed: {result.stderr}\n{result.stdout}")
    try:
        output = json.loads(result_path.read_text(encoding="utf-8"))
        predicate = output["predicate"]
        if predicate.get("error"):
            raise ValueError(f"evaluator error: {predicate['error']}")
        if predicate["status"].upper() not in RESULTS or not predicate["results"]:
            raise ValueError("missing evaluation status/results")
        for policy_result in predicate["results"]:
            for tenet in policy_result.get("eval_results", []):
                if "CEL evaluation error" in tenet.get("error", {}).get("message", ""):
                    raise ValueError(f"evaluator error: {tenet['error']}")
                if tenet["status"].upper() not in RESULTS:
                    raise ValueError(f"unexpected tenet result: {tenet}")
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise RuntimeError(f"invalid Ampel evaluation output: {error}") from error
    return predicate


def statement_for(contract: dict[str, Any], case: dict[str, Any], platform: str) -> dict[str, Any]:
    """Wrap synthetic facts in an unsigned in-toto statement for local testing."""
    return {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": contract["scope"][platform], "digest": {"sha256": "a" * 64}}],
        "predicateType": case.get("predicate_type", contract["predicate_type"]),
        "predicate": {
            "platform": platform,
            "scope": contract["scope"][platform],
            "evaluation_time": contract["evaluation_time"],
            "quality": case["quality"],
            "usage": case["usage"],
            "values": case["values"],
        },
    }


CONTRACT = load_contracts(FIXTURES / "evidence-contracts.yaml")
DEPLOY_KEYS = yaml.safe_load((FIXTURES / "deploy-key-contracts.yaml").read_text())
DEPLOY_KEY_POLICY = ROOT / "compliance/ampel/security-hygiene" / f"{DEPLOY_KEYS['policy_id']}.json"


@pytest.mark.ampel
@pytest.mark.parametrize("platform", PLATFORMS)
@pytest.mark.parametrize("healthy", [True, False])
@pytest.mark.parametrize(
    "policy_path",
    sorted((ROOT / "compliance/ampel/branch-protection").glob("*.json")),
    ids=lambda path: path.stem,
)
def test_existing_branch_policy_behavior(
    policy_path: Path, platform: str, healthy: bool, tmp_path: Path
) -> None:
    """Evaluate actual release content before the existing pack can be pushed."""
    policy = json.loads(policy_path.read_text())
    predicate_type = next(
        value for value in policy["tenets"][0]["predicates"]["types"] if f"/{platform}/" in value
    )
    if platform == "github":
        values = (
            [
                {"type": "non_fast_forward"},
                {
                    "type": "pull_request",
                    "parameters": {
                        "require_code_owner_review": True,
                        "required_approving_review_count": 1,
                        "dismiss_stale_reviews_on_push": True,
                        "require_last_push_approval": True,
                    },
                },
            ]
            if healthy
            else []
        )
    else:
        values = {
            "allow_force_push": not healthy,
            "code_owner_approval_required": healthy,
            "push_access_levels": [] if healthy else [{"access_level": 40}],
            "merge_access_levels": [{"access_level": 40}],
            "approvals_before_merge": int(healthy),
            "reset_approvals_on_push": healthy,
            "merge_requests_disable_committers_approval": healthy,
        }
    statement = statement_for(CONTRACT, CONTRACT["cases"][0], platform)
    statement["predicateType"] = predicate_type
    statement["predicate"]["values"] = values
    result = evaluate(require_ampel(), tmp_path, policy, statement)
    assert result["status"].upper() == ("PASS" if healthy else "FAIL"), result


def production_pins() -> dict[str, str]:
    """Read the existing structural dependency extractor instead of duplicating pins."""
    spec = importlib.util.spec_from_file_location(
        "compliance_source_pins", ROOT / "scripts/compliance-dependencies.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.extract_dependencies(module.SOURCE_WORKFLOW.read_text())


@pytest.fixture(scope="session")
def host_probe(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Compile a test-local bridge to the exact production host/provider releases."""
    pins = production_pins()
    directory = tmp_path_factory.mktemp("ampel-host-probe")
    (directory / "go.mod").write_text(
        "module github.com/complytime/complyctl/ampel-integration-poc\n\n"
        "go 1.26.10\n\nrequire (\n"
        f"github.com/complytime/complyctl {pins['complyctl']}\n"
        f"github.com/complytime/complytime-providers {pins['complytime-providers']}\n)\n",
        encoding="utf-8",
    )
    shutil.copyfile(FIXTURES / "host-probe.go", directory / "main.go")
    binary = directory / "host-probe"
    result = subprocess.run(
        ["go", "build", "-mod=mod", "-o", str(binary), "."],
        cwd=directory,
        capture_output=True,
        text=True,
        timeout=BUILD_TIMEOUT_SECONDS,
        env={**os.environ, "GOWORK": "off", "GOFLAGS": ""},
    )
    assert result.returncode == 0, result.stderr
    return binary


def synthetic_gemara(
    directory: Path,
    requirements: tuple[str, ...] = ("synthetic-hygiene-probe", "synthetic-required"),
) -> None:
    """Create schema-valid local catalog/plans without downstream Gemara adoption."""
    actor = {"id": "synthetic", "name": "Synthetic Test", "type": "Software Assisted"}
    metadata = {
        "id": "synthetic",
        "gemara-version": "1.2.0",
        "description": "Synthetic integration test only",
        "author": actor,
    }
    catalog = {
        "title": "Synthetic Controls",
        "metadata": {
            **metadata,
            "type": "ControlCatalog",
            "applicability-groups": [
                {"id": "synthetic", "title": "Synthetic", "description": "Synthetic targets only"}
            ],
        },
        "groups": [{"id": "synthetic", "title": "Synthetic", "description": "Test-only controls"}],
        "controls": [
            {
                "id": identity,
                "title": identity,
                "objective": "Test evidence coverage",
                "group": "synthetic",
                "state": "Active",
                "assessment-requirements": [
                    {
                        "id": identity,
                        "text": "Required synthetic evidence",
                        "state": "Active",
                        "applicability": ["synthetic"],
                    }
                ],
            }
            for identity in requirements
        ],
    }
    policy = {
        "title": "Synthetic Policy",
        "metadata": {
            **metadata,
            "type": "Policy",
            "mapping-references": [
                {
                    "id": "synthetic",
                    "title": "Synthetic",
                    "version": "1.0.0",
                    "description": "Test-only",
                }
            ],
        },
        "contacts": {
            "responsible": [{"name": "Synthetic Owner"}],
            "accountable": [{"name": "Synthetic Auditor"}],
        },
        "scope": {"in": {"technologies": ["GitHub", "GitLab"]}},
        "imports": {"catalogs": [{"reference-id": "synthetic"}]},
        "adherence": {
            "evaluation-methods": [
                {
                    "id": "ampel-test",
                    "type": "Behavioral",
                    "mode": "Automated",
                    "description": "Local test",
                    "executor": {"id": "ampel", "name": "AMPEL", "type": "Software"},
                }
            ],
            "assessment-plans": [
                {
                    "id": "assess-" + identity,
                    "requirement-id": identity,
                    "frequency": "daily",
                    "evaluation-methods": [
                        {
                            "id": "ampel-test",
                            "type": "Behavioral",
                            "mode": "Automated",
                            "executor": {"id": "ampel", "name": "AMPEL", "type": "Software"},
                        }
                    ],
                }
                for identity in requirements
            ],
        },
    }
    for kind, data in (("ControlCatalog", catalog), ("Policy", policy)):
        (directory / f"{kind}.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")


@pytest.mark.ampel
@pytest.mark.parametrize("platform", PLATFORMS)
@pytest.mark.parametrize(
    "mode", ["complete", "fail", "missing-field", "absent-required", "wrong-platform", "omit"]
)
def test_production_host_provider_integration(
    host_probe: Path, platform: str, mode: str, tmp_path: Path
) -> None:
    """Use real resolver/generate/scan/report code; characterize, never bless, gaps."""
    executable = require_ampel()
    spec = importlib.util.spec_from_file_location(
        "integration_assembly", ROOT / "scripts/assemble-ampel-complypack.py"
    )
    assert spec and spec.loader
    assembly = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(assembly)
    # Test-only domains exercise production union assembly, not a released hygiene pack.
    sources = tmp_path / "source"
    policies = []
    for identity in ("synthetic-hygiene-probe", "synthetic-required"):
        policy = probe_policy(CONTRACT["predicate_type"])
        policy["id"] = identity
        if identity == "synthetic-required" and mode in ("absent-required", "wrong-platform"):
            suffix = (
                "/absent"
                if mode == "absent-required"
                else f"/{'gitlab' if platform == 'github' else 'github'}"
            )
            required_type = CONTRACT["predicate_type"] + suffix
            policy["tenets"][0]["predicates"]["types"] = [required_type]
            policy["when"]["expression"] = (
                f"predicates.exists(p, p.predicate_type == '{required_type}')"
            )
        policies.append(policy)
    for domain, policy in zip(("branch-protection", "security-hygiene"), policies):
        path = sources / "compliance/ampel" / domain / f"{policy['id']}.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(policy), encoding="utf-8")
    staged = tmp_path / "staged"
    assembly.assemble(sources, "repository-security", staged)
    case = copy.deepcopy(CONTRACT["cases"][0])
    if mode == "fail":
        case["values"][0]["read_only"] = False
    elif mode == "missing-field":
        del case["values"][0]["read_only"]
    evidence = tmp_path / "evidence.intoto.json"
    evidence.write_text(json.dumps(statement_for(CONTRACT, case, platform)), encoding="utf-8")
    synthetic_gemara(tmp_path)
    result = subprocess.run(
        [
            str(host_probe),
            str(staged),
            str(evidence),
            CONTRACT["scope"][platform],
            mode,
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
    log = json.loads((tmp_path / report["LogPath"]).read_text())
    assessments = report["Response"]["Assessments"]
    assert {item["RequirementID"] for item in assessments} == {
        "synthetic-hygiene-probe",
        "synthetic-required",
    }
    assert all(item["Evidence"] for item in assessments)
    for item in assessments:
        for evidence_item in item["Evidence"]:
            source = evidence_item["Source"]
            assert (tmp_path / source["Coordinate"]).is_file()
            assert source["Digest"], source
    assert log["result"] == ("Failed" if mode in ("fail", "missing-field") else "Passed"), log
    if mode == "omit":
        required = next(
            item for item in assessments if item["RequirementID"] == "synthetic-required"
        )
        assert required["Steps"][0]["Message"] == "all checks passed"
    if mode in ("absent-required", "wrong-platform"):
        assert any(item["result"] == "Not Applicable" for item in log["evaluations"]), log


def credential_probe(kind: str) -> dict[str, Any]:
    """Executable proposed baselines only; no verified native collection is implied."""
    policy = probe_policy(CONTRACT["predicate_type"])
    now = "timestamp(predicates[0].data.evaluation_time)"
    age = f"duration('{CONTRACT['baseline']['max_age_days'] * 24}h')"
    inactivity = f"duration('{CONTRACT['baseline']['max_inactivity_days'] * 24}h')"

    def recent(field: str, limit: str) -> str:
        return (
            f"has(k.{field}) && type(k.{field}) == string && "
            f"timestamp(k.{field}) <= {now} && {now} - timestamp(k.{field}) <= {limit}"
        )

    expressions = {
        "age": recent("created_at", age),
        "inactivity": (
            f"({recent('last_used_at', inactivity)}) || "
            "(has(k.never_used) && k.never_used == true && "
            "(!has(k.last_used_at) || k.last_used_at == null) && "
            f"({recent('created_at', inactivity)}))"
        ),
        "expiration": (
            f"has(k.expires_at) && type(k.expires_at) == string && timestamp(k.expires_at) > {now}"
        ),
    }
    policy["tenets"][0]["code"] = (
        "predicates.size() == 1 && predicates[0].data.quality == 'complete' && "
        "predicates[0].data.values.all(k, has(k.active) && type(k.active) == bool && "
        f"(!k.active || ({expressions[kind]})))"
    )
    return policy


def credential_cases() -> list:
    """Generate raw, reproducible timestamp facts around the recorded UTC instant."""
    now = datetime.fromisoformat(CONTRACT["evaluation_time"].replace("Z", "+00:00"))

    def stamp(days: int, seconds: int = 0) -> str:
        return (now - timedelta(days=days, seconds=seconds)).isoformat().replace("+00:00", "Z")

    age = CONTRACT["baseline"]["max_age_days"]
    inactive = CONTRACT["baseline"]["max_inactivity_days"]
    return [
        ("age-exact", "age", {"active": True, "created_at": stamp(age)}, "PASS"),
        ("age-older", "age", {"active": True, "created_at": stamp(age, 1)}, "FAIL"),
        ("age-future", "age", {"active": True, "created_at": stamp(-1)}, "FAIL"),
        ("age-malformed", "age", {"active": True, "created_at": "invalid"}, "ERROR"),
        ("age-storage-only", "age", {"active": True, "updated_at": stamp(0)}, "FAIL"),
        ("age-grant-only", "age", {"active": True, "access_granted_at": stamp(0)}, "FAIL"),
        ("age-inactive", "age", {"active": False}, "PASS"),
        ("usage-exact", "inactivity", {"active": True, "last_used_at": stamp(inactive)}, "PASS"),
        (
            "usage-stale",
            "inactivity",
            {"active": True, "last_used_at": stamp(inactive, 1)},
            "FAIL",
        ),
        ("usage-future", "inactivity", {"active": True, "last_used_at": stamp(-1)}, "FAIL"),
        ("usage-null", "inactivity", {"active": True, "last_used_at": None}, "FAIL"),
        ("usage-unknown", "inactivity", {"active": True}, "FAIL"),
        (
            "never-used-grace",
            "inactivity",
            {"active": True, "never_used": True, "created_at": stamp(inactive)},
            "PASS",
        ),
        (
            "never-used-old",
            "inactivity",
            {"active": True, "never_used": True, "created_at": stamp(inactive, 1)},
            "FAIL",
        ),
        (
            "never-used-inconsistent",
            "inactivity",
            {
                "active": True,
                "never_used": True,
                "last_used_at": "invalid",
                "created_at": stamp(0),
            },
            "ERROR",
        ),
        ("usage-inactive", "inactivity", {"active": False}, "PASS"),
        ("finite-expiry", "expiration", {"active": True, "expires_at": stamp(-1)}, "PASS"),
        ("non-expiring", "expiration", {"active": True, "expires_at": None}, "FAIL"),
        ("hidden-expiry", "expiration", {"active": True}, "FAIL"),
        (
            "date-only-unverified",
            "expiration",
            {"active": True, "expires_at": "2026-12-18"},
            "ERROR",
        ),
        ("active-expired", "expiration", {"active": True, "expires_at": stamp(0)}, "FAIL"),
        ("inactive-expired", "expiration", {"active": False, "expires_at": stamp(1)}, "PASS"),
    ]


@pytest.mark.ampel
@pytest.mark.parametrize("platform", PLATFORMS)
@pytest.mark.parametrize(
    ("case_id", "kind", "facts", "expected"), credential_cases(), ids=lambda value: str(value)
)
def test_proposed_credential_boundaries(
    case_id: str, kind: str, facts: dict, expected: str, platform: str, tmp_path: Path
) -> None:
    """Test proposed time semantics without advertising unsupported issuer contracts."""
    case = {**CONTRACT["cases"][0], "values": [{"id": "synthetic", **facts}]}
    statement = statement_for(CONTRACT, case, platform)
    if expected == "ERROR":
        with pytest.raises(RuntimeError, match="Ampel execution failed|invalid Ampel evaluation"):
            evaluate(require_ampel(), tmp_path, credential_probe(kind), statement)
    else:
        result = evaluate(require_ampel(), tmp_path, credential_probe(kind), statement)
        assert result["status"].upper() == expected, (case_id, result)


@pytest.mark.ampel
@pytest.mark.parametrize("platform", PLATFORMS)
@pytest.mark.parametrize("case", DEPLOY_KEYS["cases"], ids=lambda case: case["id"])
def test_actual_read_only_deploy_key_policy(
    platform: str, case: dict[str, Any], tmp_path: Path
) -> None:
    """Execute canonical JSON, retaining native fields within the local v1 contract."""
    policy = json.loads(DEPLOY_KEY_POLICY.read_text())
    statement = deploy_key_statement(platform, case[platform])
    result = evaluate(require_ampel(), tmp_path, policy, statement)
    assert result["status"].upper() == case["expected"], result
    assert result["results"][0]["policy"]["id"] == DEPLOY_KEYS["policy_id"]


@pytest.mark.ampel
@pytest.mark.parametrize("platform", PLATFORMS)
@pytest.mark.parametrize("case", DEPLOY_KEYS["cases"][:2], ids=lambda case: case["id"])
def test_actual_deploy_key_policy_through_pinned_host_provider(
    host_probe: Path, platform: str, case: dict[str, Any], tmp_path: Path
) -> None:
    """Correlate the actual assembled policy ID through Generate/Scan and reporting."""
    executable = require_ampel()
    spec = importlib.util.spec_from_file_location(
        "actual_policy_assembly", ROOT / "scripts/assemble-ampel-complypack.py"
    )
    assert spec and spec.loader
    assembly = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(assembly)
    staged = tmp_path / "staged"
    assembly.assemble(ROOT, "security-hygiene", staged)
    synthetic_gemara(tmp_path, (DEPLOY_KEYS["policy_id"],))
    evidence = tmp_path / "evidence.intoto.json"
    evidence.write_text(json.dumps(deploy_key_statement(platform, case[platform])))
    result = subprocess.run(
        [
            str(host_probe),
            str(staged),
            str(evidence),
            CONTRACT["scope"][platform],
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
    assert [item["RequirementID"] for item in assessments] == [DEPLOY_KEYS["policy_id"]]
    assert assessments[0]["Evidence"]
    log = json.loads((tmp_path / report["LogPath"]).read_text())
    assert log["result"] == {"PASS": "Passed", "FAIL": "Failed"}[case["expected"]], log


def deploy_key_statement(platform: str, values: Any) -> dict[str, Any]:
    """Build a local contract envelope; it is not a built-in Snappy attestation."""
    statement = statement_for(CONTRACT, CONTRACT["cases"][0], platform)
    statement["predicateType"] = DEPLOY_KEYS["platforms"][platform]["predicate_type"]
    statement["predicate"] = {
        "collection": copy.deepcopy(DEPLOY_KEYS["collection"]),
        "values": values,
    }
    return statement


@pytest.mark.ampel
@pytest.mark.parametrize("platform", PLATFORMS)
@pytest.mark.parametrize(
    "failure",
    [
        "denied",
        "redacted",
        "stale",
        "truncated",
        "missing",
        "http-denied",
        "http-error",
        "pagination-incomplete",
        "pagination-unknown",
        "malformed-collection",
        "missing-collection",
        "missing-values",
        "wrong-platform-shape",
        "malformed-enabled",
    ],
)
def test_actual_deploy_key_policy_rejects_insufficient_evidence(
    platform: str, failure: str, tmp_path: Path
) -> None:
    """Received but insufficient evidence must fail, even with no visible violations."""
    statement = deploy_key_statement(platform, [])
    data = statement["predicate"]
    if failure in QUALITIES:
        data["collection"]["quality"] = failure
    elif failure == "http-denied":
        data["collection"]["http_status"] = 403
    elif failure == "http-error":
        data["collection"]["http_status"] = 500
    elif failure == "pagination-incomplete":
        data["collection"]["pagination_complete"] = False
    elif failure == "pagination-unknown":
        del data["collection"]["pagination_complete"]
    elif failure == "malformed-collection":
        data["collection"] = "complete"
    elif failure == "missing-collection":
        del data["collection"]
    elif failure == "missing-values":
        del data["values"]
    elif failure == "wrong-platform-shape":
        other = "gitlab" if platform == "github" else "github"
        data["values"] = DEPLOY_KEYS["cases"][0][other]
    else:
        data["values"] = [{"id": 1, "enabled": "false", "read_only": True, "can_push": "false"}]
    result = evaluate(
        require_ampel(), tmp_path, json.loads(DEPLOY_KEY_POLICY.read_text()), statement
    )
    assert result["status"].upper() == "FAIL", result


@pytest.mark.ampel
@pytest.mark.parametrize("platform", PLATFORMS)
def test_actual_deploy_key_policy_missing_predicate_is_not_compliance(
    platform: str, tmp_path: Path
) -> None:
    """Keep applicability skips visible; do not relabel them as required-check passes."""
    statement = deploy_key_statement(platform, [])
    statement["predicateType"] = CONTRACT["predicate_type"]
    result = evaluate(
        require_ampel(), tmp_path, json.loads(DEPLOY_KEY_POLICY.read_text()), statement
    )
    assert result["status"].upper() == "SKIP", result


@pytest.mark.ampel
@pytest.mark.parametrize("platform", PLATFORMS)
@pytest.mark.parametrize("other_platform", PLATFORMS)
def test_actual_deploy_key_policy_rejects_multiple_snapshots(
    platform: str, other_platform: str, tmp_path: Path
) -> None:
    """Do not silently join conflicting scopes or mix two platform inventories."""
    first = deploy_key_statement(platform, DEPLOY_KEYS["cases"][0][platform])
    second = deploy_key_statement(other_platform, [])
    # Make the same-platform snapshot distinct so evidence deduplication cannot hide it.
    second["predicate"]["collection"]["snapshot"] = "synthetic-second"
    result = evaluate(
        require_ampel(), tmp_path, json.loads(DEPLOY_KEY_POLICY.read_text()), first, (second,)
    )
    assert result["status"].upper() == "FAIL", result


def test_deploy_key_contract_matches_canonical_policy_and_versioned_sources() -> None:
    """Lock the shared identity, both native shapes, and offline-only support boundary."""
    policy = json.loads(DEPLOY_KEY_POLICY.read_text())
    assert DEPLOY_KEYS["schema_version"] == 1
    assert DEPLOY_KEYS["status"] == "offline-validated"
    assert policy["id"] == DEPLOY_KEYS["policy_id"] == DEPLOY_KEY_POLICY.stem
    assert set(DEPLOY_KEYS["platforms"]) == set(PLATFORMS)
    assert set(policy["tenets"][0]["predicates"]["types"]) == {
        platform["predicate_type"] for platform in DEPLOY_KEYS["platforms"].values()
    }
    assert "enterprise-server@3.16" in DEPLOY_KEYS["platforms"]["github"]["source"]
    assert "/v18.6.0/" in DEPLOY_KEYS["platforms"]["gitlab"]["source"]
    assert "admin_project" in DEPLOY_KEYS["platforms"]["gitlab"]["permission"]
    assert "Administration read" in DEPLOY_KEYS["platforms"]["github"]["permission"]


@pytest.mark.parametrize("platform", PLATFORMS)
@pytest.mark.parametrize("case", CONTRACT["cases"], ids=lambda case: case["id"])
@pytest.mark.ampel
def test_real_ampel_probe(case: dict[str, Any], platform: str, tmp_path: Path) -> None:
    result = evaluate(
        require_ampel(),
        tmp_path,
        probe_policy(CONTRACT["predicate_type"]),
        statement_for(CONTRACT, case, platform),
    )
    assert result["status"].upper() == case["expected"], result
    assert result["results"][0]["policy"]["id"] == "synthetic-hygiene-probe"


def test_contract_distinguishes_unknown_never_used_and_empty() -> None:
    cases = {case["id"]: case for case in CONTRACT["cases"]}
    assert cases["unknown-usage"]["usage"] == "unknown"
    assert cases["confirmed-never-used"]["usage"] == "never-used"
    assert cases["complete-empty"]["quality"] == "complete"
    assert cases["complete-empty"]["usage"] == "not-applicable"
    assert cases["complete-empty"]["values"] == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("evaluation_time", "not-a-date"),
        ("scope", {}),
        ("cases", []),
        ("schema_version", 2),
        ("readiness", "ready"),
    ],
)
def test_malformed_contract_fails(field: str, value: Any, tmp_path: Path) -> None:
    contract = copy.deepcopy(CONTRACT)
    contract[field] = value
    path = tmp_path / "bad.yaml"
    path.write_text(yaml.safe_dump(contract), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid evidence contract"):
        load_contracts(path)


def test_missing_ampel_fails() -> None:
    with pytest.raises(RuntimeError, match="executable not found"):
        require_ampel("nonexistent-ampel-hygiene-test-binary")


def test_evaluator_execution_failure_is_not_a_policy_result(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="Ampel execution failed"):
        evaluate("/usr/bin/false", tmp_path, {}, {})


@pytest.mark.ampel
def test_invalid_cel_is_not_a_policy_failure(tmp_path: Path) -> None:
    policy = probe_policy(CONTRACT["predicate_type"])
    policy["tenets"][0]["code"] = "this is not valid CEL !!!"
    with pytest.raises(RuntimeError, match="Ampel execution failed|invalid Ampel evaluation"):
        evaluate(
            require_ampel(),
            tmp_path,
            policy,
            statement_for(CONTRACT, CONTRACT["cases"][0], "github"),
        )


@pytest.mark.ampel
@pytest.mark.parametrize("platform", PLATFORMS)
@pytest.mark.parametrize("case_id", ["complete-inventory", "write-enabled", "wrong-predicate"])
def test_pinned_provider_missing_findings_characterization(
    case_id: str, platform: str, tmp_path: Path
) -> None:
    """A passing characterization is a known blocker, not a safe release result."""
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/reusable_compliance.yml").read_text(encoding="utf-8")
    )
    steps = workflow["jobs"]["github-branch-protection-scan"]["steps"]
    pins = [
        step["with"]["ref"]
        for step in steps
        if step.get("with", {}).get("repository") == "complytime/complytime-providers"
    ]
    assert len(pins) == 1, "expected one production provider pin"
    assert re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", pins[0]), "expected a release pin"
    case = next(case for case in CONTRACT["cases"] if case["id"] == case_id)
    evaluate(
        require_ampel(),
        tmp_path,
        probe_policy(CONTRACT["predicate_type"]),
        statement_for(CONTRACT, case, platform),
    )
    (tmp_path / "go.mod").write_text(
        "module example.invalid/ampel-provider-characterization\n\n"
        "go 1.26.10\n\n"
        f"require github.com/complytime/complytime-providers {pins[0]}\n",
        encoding="utf-8",
    )
    shutil.copyfile(FIXTURES / "provider-probe.go", tmp_path / "main.go")
    result = subprocess.run(
        [
            "go",
            "run",
            "-mod=mod",
            ".",
            str(tmp_path / "probe-results.intoto.json"),
            CONTRACT["scope"][platform],
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=PROVIDER_TIMEOUT_SECONDS,
        env={**os.environ, "GOWORK": "off", "GOFLAGS": ""},
    )
    assert result.returncode == 0, f"pinned provider probe failed: {result.stderr}"
    output = json.loads(result.stdout)
    response = output["Response"]
    (tmp_path / "provider-response.json").write_text(result.stdout, encoding="utf-8")
    assessments = response["Assessments"]
    assert isinstance(assessments, list), response
    by_id = {assessment["RequirementID"]: assessment for assessment in assessments}
    assert set(by_id) == {"synthetic-hygiene-probe", "synthetic-missing-evidence"}
    missing = by_id["synthetic-missing-evidence"]
    assert output["MissingEvidencePassed"] is True, missing
    assert missing["Steps"][0]["Message"] == "all checks passed", missing
    assert missing["Evidence"], "the synthetic pass also references unrelated scan evidence"
    findings = output["FindingResults"] or []
    assert len(findings) == 1
    expected = {
        "complete-inventory": ("pass", "Passed"),
        "write-enabled": ("fail", "Failed"),
        "wrong-predicate": ("skip", "Skipped"),
    }[case_id]
    assert findings[0]["result"] == expected[0]
    assert output["MappedResults"]["synthetic-hygiene-probe"] == expected[1]
