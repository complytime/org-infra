# Verification

## Scope

This branch isolates content writes in dependency automation and release
preflight. It does not remove SARIF or release-publication permissions,
change eligibility gates, publish a release, or modify downstream repos.

## Local evidence

- `make test`: 720 Python tests and 14 Node tests passed after review fixes.
- `make lint`: YAML, Python, and policy lint passed.
- `pre-commit run --files ...`: all configured checks passed for changed
  implementation, documentation, and change artifacts.
- Repository-wide `pre-commit run --all-files` found existing whitespace,
  end-of-file, and Python-formatting failures in isolated candidate and
  upstream-base worktrees. The candidate had no additional failing files:
  26 files changed by hooks versus 27 on the base. No unrelated fixes were
  copied back into this branch.
- `actionlint` on the three changed workflows: passed.
- `zizmor --offline` on the three changed workflows: no findings.
  Existing suppressions remain unchanged.
- Both preflight shell suites: 6/6 assertions passed each with CI's
  Mike Farah `yq` v4.45.1. The downloaded executable matched CI's SHA256.
- The default local Python-based `yq` fails the unchanged discovery suite
  on both this branch and detached upstream base `0927f25`; using CI's
  executable resolves the environment mismatch without changing the gate.
- Existing checkout, github-script, and comment action pins were verified
  against their remote version tags, including annotated-tag dereferencing.
  The added setup-node reference was likewise verified against `v7.2.0`.
- The real `transform_workflow_refs` rendered the dependency consumer
  locally without local reusable-workflow references. The rendering used
  the verified base commit as a placeholder, not an advertised release.
- OpenSpec strict change validation passed. Initial checks identified
  malformed main-spec section headers as archive blockers. The later
  archive step repairs only the two affected main specs, not the rest of
  the repository's legacy spec formatting.
- Gaze is not applicable: this repository has no Go module.

## Documentation assessment

The initial CI run exposed checks missing from local verification:
Lychee rejected the authentication-gated code-scanning URLs, and
Markdownlint reported ten non-blocking documentation errors. The
follow-up retains repository/alert-number references without unusable
anonymous links, adds H1 delta titles, wraps paragraphs, formats the
public source link, and fixes table and heading style.

All nine changed Markdown files now pass Markdownlint CLI v0.49.1 with
the unchanged MegaLinter v10.2.0 template configuration. Lychee v0.24.2,
using the unchanged `lychee.toml` with GitHub token variables unset,
reports 14 successful checks and zero errors. The downloaded Lychee
binary archive matched its upstream release SHA256. Scoped pre-commit
checks, whitespace validation, and strict OpenSpec change validation also
pass. No scanner configuration, workflow, or source behavior changed in
this documentation-only follow-up.

`CHANGELOG.md` records the security improvement. `docs/RELEASE_PROCESS.md`
and `docs/RELEASE_WORKFLOWS.md` document permissions, compatibility, rollout,
regression commands, and scanner limitations. All four preflight and both
GoReleaser caller examples were parsed and their grants checked. No public
description, directory structure, or build command changed, so `README.md`
and `AGENTS.md` need no updates.

## Review findings and disposition

Nine discovered Divisor reviewers participated. Initial requests covered
documentation consistency, capability ownership, approval-expression
coverage and environment wiring, and explicit CI runtime setup.

The fixes align adoption examples and rerun descriptions, modify the
idempotent-tag requirement, place dependency isolation in the existing
auto-merge capability, execute the actual approval eligibility expression,
verify script environment wiring and message content, cover duplicate
refs and nested annotated tags, and pin Node 24 with a bounded CI job.
Auto-merge failure now emits an explicit warning.

Workflow-linter CI enforcement already exists: `.mega-linter.yml` enables
`ACTION_ACTIONLINT` and `ACTION_ZIZMOR`; `.github/workflows/ci_checks.yml`
calls `reusable_ci.yml`, which runs MegaLinter. No duplicate installation
or removal of truthful local check evidence is needed.

The Scorecard version statement now explicitly describes the observed
downstream v5.6.0 reports, not the engine bundled with the current
org-infra action pin. The source implementation is linked.

Non-blocking suggestions to rename established check names, change
approval-to-merge commit policy, or limit valid annotated-tag depth are
deferred to avoid changing unrelated operational contracts. Existing
timeouts bound tag peeling. The same-group caller-lock warning is now in
the adoption guide. No issue or review was posted remotely.

## Review checkpoint

- [x] Local quality checks and environment baseline established.
- [x] Review context identified in this OpenSpec change.
- [x] Full branch review completed against `upstream/main`.
- [x] Blocking review findings resolved.

All nine discovered reviewers returned APPROVE in iteration 2: Adversary,
Architect, Guard, Tester, SRE, Curator, Scribe, Herald, and Envoy. They read
the complete saved branch diff, including the review fixes at `c4c1e4b`.
No blocking findings remain. Final documentation-only polish aligns the
diagram/table, supplies grants in the two partial caller snippets, and
clarifies rerun recovery and caller-lock guidance; no source or workflow
behavior changed after approval.

The new self-test pins Node 24. It still uses the runner-provided Python
and Go installations, consistent with its existing Python setup; explicit
Go setup is a non-blocking runtime-reproducibility follow-up. Formatting
of the modified dependency test module follows the configured mandatory
formatter. Unrelated files remain untouched.

## Archive status

Archived on 2026-12-15 at the user's request in PR #806, with the delta
requirements synchronized into `openspec/specs/org-owned-auto-merge/spec.md`
and `openspec/specs/release-preflight/spec.md`. Only those two main specs
received heading repairs. Their unaffected requirements and scenarios
remain unchanged.

Both synchronized specs pass strict validation. Repository-wide spec
validation improves from zero passing and 36 failing to two passing and
34 failing; those remaining legacy-format failures predate this PR and
are outside its scope. Archival does not certify the live acceptance and
rollout work below.

## Live acceptance and rollout

GitHub authorization, dependency approval/merge behavior, and controlled
release execution still require live acceptance after adoption. Local
mocks verify control flow and requests, not GitHub token authorization.
No tags, releases, scanner dismissals, or downstream sync PRs were created
by these checks.

After review and merge, publish an org-infra release, sync the dependency
consumer, and update downstream preflight SHA pins. Keep the existing
caller grants. Re-run Scorecard, but do not interpret remaining necessary
write-permission alerts as evidence that the job split failed.
