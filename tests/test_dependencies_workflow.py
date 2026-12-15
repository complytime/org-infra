# SPDX-License-Identifier: Apache-2.0
"""Contract, executable-expression, and script tests for dependency automation.

Validates structural contracts (permissions, constants, action pins, step
conditions) by parsing the workflow YAML and executing approval and merge
expressions and scripts. Display-text tests retain Python mirrors.
"""

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.conftest import GitHubActionsLoader

WORKFLOW_PATH = (
    Path(__file__).resolve().parents[1] / ".github" / "workflows" / "ci_dependencies.yml"
)

DEPS_REVIEWER_PATH = (
    Path(__file__).resolve().parents[1] / ".github" / "workflows" / "reusable_deps_reviewer.yml"
)


@pytest.fixture
def workflow() -> dict[str, Any]:
    """Parse the Dependencies consumer workflow."""
    with WORKFLOW_PATH.open(encoding="utf-8") as f:
        return yaml.load(f, Loader=GitHubActionsLoader)


@pytest.fixture
def comment_job(workflow: dict[str, Any]) -> dict[str, Any]:
    """Extract the comment_on_dependabot_prs job."""
    return workflow["jobs"]["comment_on_dependabot_prs"]


@pytest.fixture
def approve_job(workflow: dict[str, Any]) -> dict[str, Any]:
    """Extract the approve_dependabot_prs job."""
    return workflow["jobs"]["approve_dependabot_prs"]


@pytest.fixture
def approve_steps(
    approve_job: dict[str, Any],
) -> list[dict[str, Any]]:
    """Extract the approve job steps."""
    return approve_job["steps"]


@pytest.fixture
def merge_job(workflow: dict[str, Any]) -> dict[str, Any]:
    """Extract the separate content-writing auto-merge job."""
    return workflow["jobs"]["merge_dependabot_prs"]


# ── YAML Contract Tests ────────────────────────────────────────────


class TestWorkflowContract:
    """Structural contract tests for ci_dependencies.yml."""

    def test_workflow_permissions_deny_writes(
        self,
        workflow: dict[str, Any],
    ) -> None:
        """Workflow-level permissions must be read-only."""
        assert workflow["permissions"] == {
            "contents": "read",
            "issues": "none",
            "pull-requests": "none",
        }

    def test_min_release_age_constant_is_24(
        self,
        workflow: dict[str, Any],
    ) -> None:
        """MIN_RELEASE_AGE_HOURS must be 24."""
        assert workflow["env"]["MIN_RELEASE_AGE_HOURS"] == 24

    def test_reviewer_callees_fit_caller_grants(self, workflow: dict[str, Any]) -> None:
        """Reusable reviewer jobs cannot require grants their callers lack."""
        levels = {"none": 0, "read": 1, "write": 2}
        for name in ("call_deps_reviewer", "call_dependabot_reviewer"):
            caller = workflow["jobs"][name]
            grants = caller.get("permissions", workflow["permissions"])
            source = WORKFLOW_PATH.parents[2] / caller["uses"].removeprefix("./")
            callee = yaml.load(source.read_text(), Loader=GitHubActionsLoader)
            for job in callee["jobs"].values():
                required = job.get("permissions", callee.get("permissions", {}))
                for scope, level in required.items():
                    assert levels[level] <= levels[grants.get(scope, "none")], (name, scope)

    def test_comment_job_requires_both_reviewers(
        self,
        comment_job: dict[str, Any],
    ) -> None:
        """Comment job must depend on both reviewer jobs."""
        needs = comment_job["needs"]
        assert "call_deps_reviewer" in needs
        assert "call_dependabot_reviewer" in needs

    def test_comment_job_permissions_scoped(
        self,
        comment_job: dict[str, Any],
    ) -> None:
        """Comment job must have exactly issues:read + pull-requests:write."""
        assert comment_job["permissions"] == {
            "issues": "read",
            "pull-requests": "write",
        }

    def test_approve_job_permissions_scoped(
        self,
        approve_job: dict[str, Any],
    ) -> None:
        """Approval cannot write repository contents."""
        assert approve_job["permissions"] == {
            "pull-requests": "write",
        }
        assert approve_job["outputs"] == {
            "approval_outcome": "${{ steps.auto_approve.outcome }}",
        }

    def test_merge_job_permissions_scoped(self, merge_job: dict[str, Any]) -> None:
        """Only auto-merge receives content-write authority."""
        assert merge_job["permissions"] == {
            "contents": "write",
            "pull-requests": "write",
        }
        assert set(merge_job["needs"]) == {
            "approve_dependabot_prs",
            "call_dependabot_reviewer",
        }
        assert all("checkout" not in step.get("uses", "") for step in merge_job["steps"])

    def test_all_action_refs_are_sha_pinned(
        self,
        workflow: dict[str, Any],
    ) -> None:
        """Every non-local uses: reference must be a 40-char SHA."""
        for _job_name, job in workflow["jobs"].items():
            uses = job.get("uses", "")
            if uses and not uses.startswith("./"):
                assert re.fullmatch(r"[^@]+@[0-9a-f]{40}", uses), f"Job ref not SHA-pinned: {uses}"
            for step in job.get("steps", []):
                step_uses = step.get("uses")
                if step_uses and not step_uses.startswith("./"):
                    assert re.fullmatch(
                        r"[^@]+@[0-9a-f]{40}",
                        step_uses,
                    ), f"Action ref not SHA-pinned: {step_uses}"

    def test_auto_merge_step_continues_on_error(
        self,
        merge_job: dict[str, Any],
    ) -> None:
        """Auto-merge step must have continue-on-error: true."""
        merge_steps = [s for s in merge_job["steps"] if "Auto-merge" in s.get("name", "")]
        assert len(merge_steps) == 1
        assert merge_steps[0].get("continue-on-error") is True

    def test_auto_merge_step_name(
        self,
        merge_job: dict[str, Any],
    ) -> None:
        """Auto-merge step name must reflect broadened scope."""
        merge_steps = [s for s in merge_job["steps"] if "Auto-merge" in s.get("name", "")]
        assert len(merge_steps) == 1
        assert merge_steps[0]["name"] == "Enable Auto-merge"

    def test_deps_reviewer_determine_result_uses_outcome_not_conclusion(
        self,
    ) -> None:
        """Determine Review Result step must reference .outcome not .conclusion.

        ``steps.<id>.outcome`` reflects whether the step itself succeeded or
        was skipped, while ``steps.<id>.conclusion`` is the raw exit status
        before ``continue-on-error`` is applied. Using ``.conclusion`` would
        incorrectly report the dependency-review-action as failed even when
        ``continue-on-error: true`` causes the job to proceed.
        """
        with DEPS_REVIEWER_PATH.open(encoding="utf-8") as f:
            deps_workflow = yaml.load(f, Loader=GitHubActionsLoader)

        all_steps: list[dict[str, Any]] = []
        for job in deps_workflow.get("jobs", {}).values():
            all_steps.extend(job.get("steps", []))

        determine_steps = [s for s in all_steps if "Determine Review Result" in s.get("name", "")]
        assert len(determine_steps) == 1, "Expected exactly one 'Determine Review Result' step"

        step_env = determine_steps[0].get("env", {})
        env_values = " ".join(str(v) for v in step_env.values())
        assert ".outcome" in env_values, "Determine Review Result must reference .outcome"
        assert ".conclusion" not in env_values, (
            "Determine Review Result must NOT reference .conclusion — "
            "use .outcome so continue-on-error is respected"
        )


# ── Executable Approval and Merge Tests ────────────────────────────


class TestApprovalCondition:
    """Execute the actual three-path auto_approve.if disjunction.

    Path A: third-party (risk != high, review success, age known, age >= 24h)
    Path B: org-owned (risk != high, review success) — no age gate
    Path C: org-precedent (risk != high, review success, age known, age >= 24h)
    """

    @pytest.mark.parametrize(
        "risk,review,age,org_owned,precedent,expected,desc",
        [
            ("low", "success", 48, "false", "false", True, "path-a"),
            ("medium", "success", 48, "false", "false", True, "path-a-med"),
            ("high", "success", 48, "false", "false", False, "high-blocks"),
            ("low", "failure", 48, "false", "false", False, "review-fail"),
            ("low", "success", -1, "false", "false", False, "unknown-age"),
            ("low", "success", 12, "false", "false", False, "age-under"),
            ("low", "success", 24, "false", "false", True, "age-boundary"),
            ("low", "success", -1, "true", "false", True, "path-b"),
            ("high", "success", 48, "true", "false", False, "org-high"),
            ("low", "failure", 48, "true", "false", False, "org-review"),
            ("low", "success", 48, "false", "true", True, "path-c"),
            ("high", "success", 48, "false", "true", False, "prec-high"),
            ("low", "success", -1, "false", "true", False, "prec-no-age"),
            ("low", "success", 12, "false", "true", False, "prec-under"),
            ("low", "success", 48, "true", "true", True, "both-true"),
            ("high", "failure", -1, "false", "false", False, "all-fail"),
        ],
        ids=lambda val: val if isinstance(val, str) and "-" in val else None,
    )
    def test_approval(
        self,
        workflow: dict[str, Any],
        approve_steps: list[dict[str, Any]],
        risk,
        review,
        age,
        org_owned,
        precedent,
        expected,
        desc,
    ):
        step = next(step for step in approve_steps if step.get("id") == "auto_approve")
        context = {
            "needs": {
                "call_deps_reviewer": {"outputs": {"review_conclusion": review}},
                "call_dependabot_reviewer": {
                    "outputs": {
                        "risk_level": risk,
                        "release_age_hours": str(age),
                        "is_org_owned": org_owned,
                        "org_precedent": precedent,
                    }
                },
            },
            "env": {"MIN_RELEASE_AGE_HOURS": str(workflow["env"]["MIN_RELEASE_AGE_HOURS"])},
        }
        script = (
            f"const {{needs, env}} = {json.dumps(context)};\n"
            "const fromJSON = JSON.parse;\n"
            f"console.log(Boolean({step['if']}));"
        )
        completed = subprocess.run(
            ["node", "-e", script],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        assert json.loads(completed.stdout) is expected


class TestAutoMergeCondition:
    """Execute the workflow's actual merge condition, not a logic mirror."""

    @pytest.mark.parametrize(
        "outcome,org_owned,precedent,result,author,expected",
        [
            ("success", "true", "false", "success", "dependabot[bot]", True),
            ("success", "false", "true", "success", "dependabot[bot]", True),
            ("success", "true", "true", "success", "dependabot[bot]", True),
            ("success", "false", "false", "success", "dependabot[bot]", False),
            ("failure", "true", "true", "failure", "dependabot[bot]", False),
            ("skipped", "true", "false", "success", "dependabot[bot]", False),
            ("", "true", "true", "success", "dependabot[bot]", False),
            ("success", "true", "true", "cancelled", "dependabot[bot]", False),
            ("success", "true", "true", "skipped", "dependabot[bot]", False),
            ("success", "true", "true", "success", "contributor", False),
        ],
    )
    def test_merge(
        self,
        merge_job: dict[str, Any],
        outcome: str,
        org_owned: str,
        precedent: str,
        result: str,
        author: str,
        expected: bool,
    ) -> None:
        context = {
            "github": {"event": {"pull_request": {"user": {"login": author}}}},
            "needs": {
                "approve_dependabot_prs": {
                    "result": result,
                    "outputs": {"approval_outcome": outcome},
                },
                "call_dependabot_reviewer": {
                    "outputs": {"is_org_owned": org_owned, "org_precedent": precedent},
                },
            },
        }
        script = (
            f"const {{github, needs}} = {json.dumps(context)};\n"
            f"console.log(Boolean({merge_job['if']}));"
        )
        completed = subprocess.run(
            ["node", "-e", script],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        assert json.loads(completed.stdout) is expected


@pytest.mark.parametrize("review_fails", [False, True])
def test_actual_approval_waits_for_review(
    approve_steps: list[dict[str, Any]],
    review_fails: bool,
) -> None:
    """A rejected API request cannot produce a successful approval outcome."""
    step = next(step for step in approve_steps if step.get("id") == "auto_approve")
    expected_env = {
        "RISK_LEVEL": "${{ needs.call_dependabot_reviewer.outputs.risk_level }}",
        "REVIEW_CONCLUSION": "${{ needs.call_deps_reviewer.outputs.review_conclusion }}",
        "RELEASE_AGE_HOURS": "${{ needs.call_dependabot_reviewer.outputs.release_age_hours }}",
        "IS_ORG_OWNED": "${{ needs.call_dependabot_reviewer.outputs.is_org_owned }}",
        "ORG_PRECEDENT": "${{ needs.call_dependabot_reviewer.outputs.org_precedent }}",
        "PRECEDENT_DETAIL": "${{ needs.call_dependabot_reviewer.outputs.precedent_detail }}",
    }
    assert step["env"] == expected_env
    values = ("low", "success", "48", "true", "false", "")
    expressions = dict(zip(expected_env.values(), values, strict=True))
    step_env = {key: expressions[value] for key, value in step["env"].items()}
    script = (
        """
const calls = [];
const context = {repo: {owner: "example", repo: "test"}, issue: {number: 7}};
const github = {rest: {pulls: {createReview: async (request) => {
  await new Promise(resolve => setImmediate(resolve));
  calls.push(request);
  if (process.env.REVIEW_FAILS === "true") throw new Error("review refused");
}}}};
(async () => {
"""
        + step["with"]["script"]
        + """
})().then(() => {
  console.log(JSON.stringify(calls));
}).catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
"""
    )
    completed = subprocess.run(
        ["node", "-e", script],
        env={**os.environ, **step_env, "REVIEW_FAILS": str(review_fails).lower()},
        capture_output=True,
        text=True,
        timeout=10,
    )
    if review_fails:
        assert completed.returncode != 0
        assert "review refused" in completed.stderr
        assert "Dependabot PR approved" not in completed.stdout
    else:
        assert completed.returncode == 0, completed.stderr
        calls = json.loads(completed.stdout.splitlines()[-1])
        assert len(calls) == 1
        assert calls[0]["event"] == "APPROVE"
        assert calls[0]["pull_number"] == 7
        assert calls[0]["body"] == (
            "Automatically approved: risk=low, review=success, ownership=org-owned, "
            "release_age=skipped (org-owned)."
        )


@pytest.mark.parametrize("merge_fails", [False, True])
def test_actual_merge_step_records_failure(
    merge_job: dict[str, Any],
    tmp_path: Path,
    merge_fails: bool,
) -> None:
    """Failure stays non-blocking but cannot print a success notice."""
    step = merge_job["steps"][0]
    expected_env = {
        "GH_TOKEN": "${{ secrets.GITHUB_TOKEN }}",
        "PR_NUMBER": "${{ github.event.pull_request.number }}",
        "GH_REPO": "${{ github.repository }}",
    }
    assert step["env"] == expected_env
    expressions = dict(
        zip(
            expected_env.values(),
            ("test-placeholder", "7", "example/test"),
            strict=True,
        )
    )
    step_env = {key: expressions[value] for key, value in step["env"].items()}
    mock = tmp_path / "gh"
    mock.write_text(
        "#!/bin/bash\n"
        'printf "%s\\n" "$@" > "$MERGE_CALL_LOG"\n'
        'if [[ "$MERGE_FAILS" == "true" ]]; then exit 1; fi\n'
    )
    mock.chmod(0o755)
    call_log = tmp_path / "calls"
    completed = subprocess.run(
        ["bash", "-c", step["run"]],
        env={
            **os.environ,
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "MERGE_FAILS": str(merge_fails).lower(),
            "MERGE_CALL_LOG": str(call_log),
            **step_env,
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert call_log.read_text().splitlines() == [
        "pr",
        "merge",
        "7",
        "--auto",
        "--squash",
        "--repo",
        "example/test",
    ]
    assert step["continue-on-error"] is True
    assert (completed.returncode != 0) is merge_fails
    assert ("Auto-merge enabled successfully." in completed.stdout) is not merge_fails
    assert ("::warning::" in completed.stdout) is merge_fails


class TestCommentOwnershipDisplay:
    """Mirrors the comment's ownership table row ternary.

    Status: ``is_org_owned == 'true' && 'org-owned' || 'third-party'``
    Detail: ``is_org_owned == 'true' && 'Same organization...' || 'External...'``
    """

    @staticmethod
    def ownership_display(
        is_org_owned: str,
    ) -> tuple[str, str]:
        """Mirror the comment's ownership display."""
        if is_org_owned == "true":
            return (
                "org-owned",
                "Same organization \u2014 trusted source",
            )
        return ("third-party", "External dependency")

    @pytest.mark.parametrize(
        "is_org_owned,exp_status,exp_detail",
        [
            ("true", "org-owned", "Same organization \u2014 trusted source"),
            ("false", "third-party", "External dependency"),
            ("", "third-party", "External dependency"),
        ],
        ids=["org-owned", "third-party", "empty-string"],
    )
    def test_display(self, is_org_owned, exp_status, exp_detail):
        status, detail = self.ownership_display(is_org_owned)
        assert status == exp_status
        assert detail == exp_detail


class TestCommentPrecedentDisplay:
    """Mirrors the comment's org precedent table row ternary.

    Status: ``org_precedent == 'true' && 'found' || 'none'``
    Detail: ``org_precedent == 'true' && precedent_detail || 'No prior...'``
    """

    @staticmethod
    def precedent_display(
        org_precedent: str,
        precedent_detail: str,
    ) -> tuple[str, str]:
        """Mirror the comment's precedent display."""
        if org_precedent == "true":
            return ("found", precedent_detail)
        return (
            "none",
            "No prior merge found in the organization",
        )

    def test_found_with_detail(self):
        status, detail = self.precedent_display(
            "true",
            "Reviewed by alice in org/repo#1",
        )
        assert status == "found"
        assert detail == "Reviewed by alice in org/repo#1"

    def test_not_found(self):
        status, detail = self.precedent_display("false", "")
        assert status == "none"
        assert detail == ("No prior merge found in the organization")

    def test_empty_precedent(self):
        status, detail = self.precedent_display("", "")
        assert status == "none"
        assert detail == ("No prior merge found in the organization")


class TestCommentApprovalSummary:
    """Mirrors the comment's four-branch approval-summary display.

    Branch 1: org-owned + approved
    Branch 2: org-precedent + approved + age ok
    Branch 3: third-party + approved + age ok
    Branch 4: default (manual review)
    """

    @staticmethod
    def approval_summary(
        is_org_owned: str,
        org_precedent: str,
        risk: str,
        review: str,
        age_hours: int,
        min_age: int = 24,
    ) -> str:
        """Mirror the comment's approval-summary display.

        Returns the display text without the emoji prefix.
        """
        # Branch 1: org-owned
        if is_org_owned == "true" and risk != "high" and review == "success":
            return "Approved + auto-merge requested (org-owned)"
        # Branch 2: org-precedent
        if (
            org_precedent == "true"
            and risk != "high"
            and review == "success"
            and age_hours != -1
            and age_hours >= min_age
        ):
            return "Approved + auto-merge requested (org precedent)"
        # Branch 3: third-party
        if risk != "high" and review == "success" and age_hours != -1 and age_hours >= min_age:
            return "Approved"
        # Branch 4: default
        return "Manual review required"

    @pytest.mark.parametrize(
        "org_owned,precedent,risk,review,age,expected",
        [
            ("true", "false", "low", "success", 48, "Approved + auto-merge requested (org-owned)"),
            (
                "false",
                "true",
                "low",
                "success",
                48,
                "Approved + auto-merge requested (org precedent)",
            ),
            ("false", "false", "low", "success", 48, "Approved"),
            ("false", "false", "high", "success", 48, "Manual review required"),
            ("true", "true", "low", "success", 48, "Approved + auto-merge requested (org-owned)"),
            ("false", "true", "low", "success", 12, "Manual review required"),
            ("false", "true", "low", "success", -1, "Manual review required"),
            ("false", "false", "low", "failure", 48, "Manual review required"),
        ],
        ids=[
            "org-owned",
            "precedent",
            "third-party",
            "high-risk",
            "org-owned-takes-priority",
            "precedent-age-under",
            "precedent-age-unknown",
            "review-failure",
        ],
    )
    def test_summary(
        self,
        org_owned,
        precedent,
        risk,
        review,
        age,
        expected,
    ):
        assert (
            self.approval_summary(
                org_owned,
                precedent,
                risk,
                review,
                age,
            )
            == expected
        )


class TestApprovalMessageBody:
    """Mirrors the approval script's human-readable body construction.

    ``ownership = isOrgOwned === 'true' ? 'org-owned' : 'third-party'``
    ``ageInfo = isOrgOwned === 'true' ? 'skipped (org-owned)' : releaseAge+'h'``
    ``precedentInfo = orgPrecedent === 'true' ? ', precedent='+detail : ''``
    ``body = 'Automatically approved: risk=...release_age=...'+precedentInfo+'.'``
    """

    @staticmethod
    def format_body(
        risk: str,
        review: str,
        is_org_owned: str,
        release_age: str,
        org_precedent: str,
        precedent_detail: str,
    ) -> str:
        """Mirror the auto_approve script's message format."""
        ownership = "org-owned" if is_org_owned == "true" else "third-party"
        age_info = "skipped (org-owned)" if is_org_owned == "true" else f"{release_age}h"
        precedent_info = f", precedent={precedent_detail}" if org_precedent == "true" else ""
        return (
            f"Automatically approved: risk={risk}, "
            f"review={review}, ownership={ownership}, "
            f"release_age={age_info}{precedent_info}."
        )

    def test_org_owned_body(self):
        body = self.format_body(
            "low",
            "success",
            "true",
            "48",
            "false",
            "",
        )
        assert "ownership=org-owned" in body
        assert "release_age=skipped (org-owned)" in body
        assert "precedent=" not in body

    def test_third_party_body(self):
        body = self.format_body(
            "low",
            "success",
            "false",
            "48",
            "false",
            "",
        )
        assert "ownership=third-party" in body
        assert "release_age=48h" in body
        assert "precedent=" not in body

    def test_with_precedent(self):
        body = self.format_body(
            "low",
            "success",
            "false",
            "48",
            "true",
            "Reviewed by alice in org/repo#1",
        )
        assert "precedent=Reviewed by alice in org/repo#1" in body
        assert body.endswith(".")

    def test_no_precedent_no_extra_comma(self):
        body = self.format_body(
            "low",
            "success",
            "false",
            "48",
            "false",
            "",
        )
        assert ", precedent=" not in body
