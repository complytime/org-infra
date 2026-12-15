# Implementation plan

## Constitution check

Reuse the existing Renovate runner, GitHub App, GitHub release
datasource, Node tests, and Python/PyYAML test environment.
Keep source and action ownership unchanged, restrict file matching,
and preserve all CRAP thresholds and enforcement semantics.

## Design

1. Add `gaze-releases.json`, a shared Makefile manager and Gaze-only
   package rule. Load it after the Go-only preset so both `gomod`
   and `custom.regex` run; org-infra's local manager list still
   restricts that repository to regex managers.
2. Add an org-infra-only workflow-default manager to `renovate.json`.
   Annotate and pin the production default. The shared preset
   MUST NOT match downstream workflow files: their token cannot
   edit workflows.
   Bootstrap with v1.9.0, the last v1 release compatible with the
   existing install path. Gaze v2 uses a `/v2` module path; its
   Renovate update requires an explicit migration and passing smoke.
3. Add a structural production-pin reader and isolated compatibility
   smoke script. Install into a temporary GOBIN, then exercise
   production JSON and baseline contracts on a small Go module.
4. Extend the existing dependency CI workflow with a read-only
   Gaze job and appropriate path triggers. Do not alter source
   compatibility checks or CRAP quality gates.
5. Document consumer bootstrap and a version-scoped local GOBIN
   convention. Consumers adopt this through their own reviewed PRs.

## Validation

- Node extraction and replacement tests exercise configured regexes.
- Python tests exercise the production-pin parser, fail-closed smoke
  checks, CI wiring, and the documented Makefile convention.
- Run `make test`, `make lint`, `make validate-renovate`, focused
  formatter checks, actionlint, and the real Gaze smoke target.
- Record authenticated dry-run and downstream rollout as maintainer
  obligations, not completed checks.

## Analysis

FR-001/002 map to pinning and exact-path regex tests.
FR-003/004 map to inheritance, ownership, and permission tests.
FR-005 maps to the production-pin reader and real/fixture smoke tests.
FR-006 maps to the maintainer procedure and tested Makefile fixture.
FR-007 maps to unchanged production enforcement and existing tests.
