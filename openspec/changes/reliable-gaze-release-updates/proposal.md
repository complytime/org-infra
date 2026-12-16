# Proposal

## Why

Renovate PR #810 updates Gaze's default without its documented example or
required module-major migration. Fix the update process so compatible releases
stay aligned automatically and incompatible releases fail visibly before merge.

## What Changes

- Update production and executable documentation pins together.
- Share validated installation logic across production and compatibility tests.
- Adopt Gaze v2.9.0 while retaining explicit stable v1 overrides.
- Run Gaze compatibility independently of configuration-test failures.
- Test replacement behavior, supported majors, and failed installations.
- Document required merge checks and the remaining administrator setup.

## Capabilities

### New Capabilities

- `gaze-release-updates`: Atomic release updates, supported-major installation,
  and independent compatibility validation.

### Modified Capabilities

None. The existing Gaze procedure is in `specs/170-renovate-gaze/`.

## Impact

Changes the local Renovate manager, reusable CRAP workflow, smoke tooling,
dependency-check workflow, tests, and adoption documentation. This replaces
the incomplete upgrade proposed in PR #810 and builds on issue #170.
Downstream repositories retain their existing workflow refs until updated.

## Non-goals

Do not change thresholds, regenerate real baselines, roll out consumer updates,
alter credentials, enable automerge, or mutate remote repository rules.
