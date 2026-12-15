# Proposal

## Why

Dependency approval and release validation currently receive content-write
authority before they need it. Isolating mutations reduces token exposure
without disabling dependency automation or release safety checks.

## What Changes

- Separate dependency approval from auto-merge, preserving eligibility.
- Separate read-only release validation from annotated tag publication.
- Preserve release serialization, commit identity, reruns, and outputs.
- Explain why necessary write grants can still trigger Scorecard alerts.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `org-owned-auto-merge`: isolate approval from content-write operations.
- `release-preflight`: restrict content writes to tag publication.

## Impact

The dependency consumer syncs to downstream repositories. Release consumers
must adopt an org-infra release containing the updated reusable preflight.
Existing caller permissions and public inputs and outputs remain valid.
Regression tests and release documentation accompany the workflow changes.

Related findings: `complytime/complyctl` code-scanning alert numbers
228 and 233. Viewing these alerts requires authenticated repository access.

## Non-goals

- Remove permissions needed for SARIF uploads or release publication.
- Change dependency eligibility or release validation policy.
- Modify Fullsend-generated workflows or scanner severity definitions.
- Promise that splitting jobs clears Scorecard alerts.
- Publish a release or change downstream repositories in this PR.
