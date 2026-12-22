# Design

## Context

See `proposal.md` for motivation. Production already checks out scripts from
the reusable workflow's exact revision. The dependency workflow's Gaze job
currently depends on configuration tests, so one failure hides another.

## Goals / Non-Goals

Provide one reviewed installation policy and independent failure feedback.
Preserve stable v1 overrides and existing quality thresholds. Do not introduce
a general package manager or automatically assume support for future majors.

## Decisions

1. Add a small shell installer used by production and smoke checks. Validate
   stable tags and explicitly map majors 1 and 2. Reject automatic `/vN`
   extrapolation because a new major needs reviewed compatibility evidence;
   reject duplicated workflow and smoke mappings because both can drift.
2. Extend the org-infra-only Renovate manager to the annotated executable
   documentation example. Keep one dependency identity and existing manual
   review policy. Reject removing the example's consistency assertion because
   that would hide stale copy-paste instructions. The standalone consumer
   example retains a tested mapping because consumers do not ship org scripts.
3. Remove the Gaze job's dependency on configuration validation. Keep
   configuration and compatibility checks separately required by the procedure.
   Reject `always()` dependency exceptions because an independent job is clearer.
   Trigger every PR and select paths in a read-only change-detection job shared
   by configuration and Gaze validation. Reject top-level PR path filters:
   required checks otherwise remain pending on unrelated PRs. Require path
   detection too so its failure cannot bypass dependent checks. Reuse the
   repository's pinned changed-files action rather than inventing a matcher.
4. Keep historical compatibility for v1 through the shared installer and test
   it with the real smoke fixture as well as stubs. Reject silently dropping
   caller overrides when switching the default.

## Risks / Trade-offs

- Upstream Go requirements change → retain automatic toolchain selection for
  installation and document v2.9.0's Go 1.27.5 minimum.
- The documentation example duplicates major mapping → execute the example
  against stubbed installers and compare each supported major with production.
- Future unknown majors fail intentionally → tests verify an actionable error;
  maintainers review and extend support rather than blindly deriving paths.
- Branch rules currently require reviews but no status checks → document the
  exact administrator follow-up; do not mutate remote rules in this change.
- Live release lookups require authenticated network access → test configured
  extraction/replacement locally; record authenticated dry-run as rollout work.

## Migration Plan

Land the complete v2.9.0 migration in place of PR #810 after tests and real
compatibility checks pass. Maintainers require the documented checks and close
the superseded automated PR. Consumers update refs separately, retaining stable
v1 overrides when needed. Rollback both managed pins to v1.9.0 together; the
installer already supports that major. Do not regenerate real baselines.
