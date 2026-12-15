# Org-Owned Auto-Merge Delta

## ADDED Requirements

### Requirement: Approval does not receive content-write authority

Dependency approval SHALL run without content-write permission.
Only the separate auto-merge operation SHALL receive the content-write
authority required for merging. Existing eligibility rules SHALL remain
unchanged.

#### Scenario: Eligible dependency approved

- **WHEN** a dependency satisfies the existing approval rules
- **THEN** approval runs with pull-request-write authority only

#### Scenario: Approval skipped or failed

- **WHEN** approval is skipped, fails, or produces no success result
- **THEN** the content-writing auto-merge job SHALL NOT run

#### Scenario: Trusted approval enables auto-merge

- **WHEN** approval succeeds and ownership or precedent allows auto-merge
- **THEN** the separate merge job requests auto-merge
- **AND** branch protection remains authoritative

#### Scenario: Third-party approval without precedent

- **WHEN** an approved dependency is neither org-owned nor precedented
- **THEN** the content-writing merge job SHALL NOT run

#### Scenario: Merge request unavailable

- **WHEN** auto-merge cannot be enabled
- **THEN** the approval remains successful
- **AND** the failure SHALL NOT be reported as a successful merge request
