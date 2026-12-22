# Changelog

## Unreleased

### Added

- **Managed Gaze releases**: Extended the existing Renovate runner to update
  the CRAP workflow default and stable root Makefile `GAZE_VERSION` pins in
  separate, reviewed Gaze PRs. The workflow defaults to Gaze v2.9.0 with a
  shared installer retaining stable v1 overrides. Renovate updates the
  executable adoption example with the default, and compatibility validation
  runs independently of configuration tests. Unsupported majors fail before
  installation. Remote required-check configuration remains an administrator
  rollout step. Consumer version-isolated Makefile adoption
  and authenticated rollout remain separate steps. See
  `docs/WORKFLOW_DEPENDENCIES.md`. (#170)

- **Pinact action version verification**: Added `pinact` job to
  `reusable_ci.yml` as a CI hard gate for GitHub Actions SHA verification
  and version comment validation, plus advisory version freshness warnings.
  Added `.pinact.yaml` org-wide configuration (3-day minimum release age)
  synced to all downstream repos. Added `ci_test_pinact.yml` self-test
  workflow. Includes `skip_pinact` emergency disable input. Uses
  `suzuki-shunsuke/pinact-action@v3.0.0`. Resolves #337.
  - Spec: `openspec/changes/pinact-action-verification/specs/sha-verification/spec.md`
  - Spec: `openspec/changes/pinact-action-verification/specs/version-freshness/spec.md`
  - Spec: `openspec/changes/pinact-action-verification/specs/pinact-config/spec.md`

- **Project board review-status advance**: The Compliance Automation
  planning board sync moves items from Ready for Review to In Review when
  a non-author human comments or submits a PR review after the Status
  change. See `docs/PROJECT_BOARD_SYNC.md`.

- **Project board epic Size**: The planning board sync clears **Size**
  (XS–XL) on epic issues. Size belongs on child stories. Epics are matched
  by issue type `Epic`, label `type:epic`, or a `[Epic]` title.

- **Epic issue template**: Added `.github/ISSUE_TEMPLATE/epic.yml` for
  parent issues that group a set of user stories. Size and sprint live
  on the child stories, not the epic. Synced to org repos via
  `sync-config.yml`.

- **Sprint velocity report**: Manual workflow that counts Done issues per
  completed Iteration on the Compliance Automation planning board, then
  averages those counts (including by Size, Organization, and Milestone).
  The open sprint is listed separately and is not in the mean. Board sync
  and this report share `scripts/lib/github_client.py`. See
  `docs/SPRINT_VELOCITY.md`.

- **Stale review alerts**: Added `reusable_stale_reviews.yml` and
  `ci_stale_reviews.yml` to detect and flag PRs with review requests
  pending beyond a configurable business-day threshold. Applies a
  `stale-review` label and posts a reminder comment @-mentioning
  assigned reviewers. Synced to org repos via `sync-config.yml` with
  staged rollout (org-infra first). (#478)

- **SECURITY.md sync**: Added `SECURITY.md` to `sync-config.yml` for
  org-wide security policy distribution. Each synced repository receives a
  stub with the security contact email (`complytime-security@redhat.com`),
  GitHub Private Vulnerability Reporting instructions, and a link to the
  canonical policy in `community/SECURITY.md`. The `community` repository
  is excluded from sync (it holds the canonical policy). This ensures OSPS
  Baseline Level 1 compliance (OSPS-VM-02.01) across all org repositories.

### Changed

- **Workflow token permissions**: Dependency approval no longer receives
  content-write authority; a separate eligible auto-merge job retains it.
  Release preflight validates with a read-only token, then publishes the
  exact validated commit from a checkout-free tag job under the same
  concurrency lock. Caller inputs, outputs, and required grants remain
  compatible. Necessary reusable-workflow caller writes may still trigger
  Scorecard alerts. See `docs/RELEASE_PROCESS.md`.
  - Spec: `openspec/specs/org-owned-auto-merge/spec.md`
  - Spec: `openspec/specs/release-preflight/spec.md`

- **Constitution**: v1.3.0 documents the org-infra-only workflow naming
  convention (`sync_` / `report_` prefixes).

- **Project board sync**: Harden copying Priority / Review priority from
  linked issues: keep the highest rank when an issue appears twice on the
  board, warn when closing-issue refs are truncated, and log unmapped
  option names. (#536)

- **Project board sync**: Run the Compliance Automation planning board
  sync every 5 minutes instead of once daily. GitHub Actions does not
  honor a 1-minute cron; 5 minutes is the documented minimum. Concurrent
  runs are serialized so ticks do not pile up.

- **crapload workflow**: Replaced custom `scripts/compare-crapload.sh`
  (315 lines) with gaze's native `gaze crap --baseline` comparison.
  The workflow now writes a temporary `.gaze.yaml` from workflow inputs
  when the consumer repo has no config file, preserving backward
  compatibility. PR comment generation is inline via jq. (#328)

### Fixed

- **Complypack publish pipeline**: Restructured release promotion flow to
  rebuild from the release commit instead of looking up a pre-existing GHCR
  image. Removed `release: published` trigger (manual dispatch from tag is
  the canonical promotion path). Pinned complypack CLI to v0.1.0. Relaxed
  `ref_protected` guard in reusable publish and signing workflows to allow
  tag-based builds.

- **Vulnerability scan**: Prevent OSV scan failures when JSON results exceed
  GitHub's 1 MiB job-output limit by explicitly disabling result exports.
  Complete reports remain available as workflow artifacts. (#574)

### Removed

- `scripts/compare-crapload.sh` — comparison logic is now native to gaze
- `TestCompareCrapload` test class (5 tests, 203 lines) — covered by
  34 upstream tests in gaze
