# Release Preflight Delta

## MODIFIED Requirements

### Requirement: Least-privilege permissions

The preflight workflow SHALL deny workflow-level permissions. Validation
SHALL receive only content-read and checks-read authority. Only the
separate tag-publication job SHALL receive content-write authority.
Existing caller permissions SHALL remain sufficient.

#### Scenario: Permissions declared

- **WHEN** the workflow file is inspected
- **THEN** workflow-level permissions are empty
- **AND** validation grants only content-read and checks-read authority
- **AND** publication grants only content-write authority

#### Scenario: Validation fails

- **WHEN** any existing preflight validation fails
- **THEN** the content-writing job SHALL NOT run
- **AND** no successful tag output SHALL be published

### Requirement: Idempotent annotated tag creation

The preflight workflow SHALL create an annotated tag on the validated
commit and push it to the remote. Publication SHALL recheck existing tags.
If the tag already resolves to the validated commit, publication SHALL
make no mutation. Conflicting or disappeared rerun tags SHALL fail.

#### Scenario: Tag created and pushed

- **WHEN** the provided tag does not exist on the remote
- **THEN** the workflow creates an annotated tag on the validated commit
- **AND** pushes it to the remote

#### Scenario: Tag creation skipped on re-run

- **WHEN** the tag already resolves to the validated commit at publication
- **THEN** publication rechecks it without creating or replacing a tag
- **AND** the creation-status output is false

## ADDED Requirements

### Requirement: Publication uses the validated commit

Tag publication SHALL use the exact commit that passed validation,
without executing checked-out repository code. Validation and publication
SHALL share repository-scoped serialization. Existing public tag and
creation-status outputs SHALL remain available on success.

#### Scenario: Branch advances after validation

- **WHEN** the branch advances between validation and publication
- **THEN** the tag points to the validated commit, not the newer branch tip

#### Scenario: Existing tag at validated commit

- **WHEN** the tag already resolves to the validated commit
- **THEN** publication succeeds without modifying the tag
- **AND** the creation-status output is false

#### Scenario: Existing conflicting tag

- **WHEN** a tag resolves to another commit at publication time
- **THEN** publication fails without replacing the tag

#### Scenario: Tag disappears after rerun validation

- **WHEN** validation found an existing tag but publication cannot find it
- **THEN** publication fails rather than recreating an unvalidated release

#### Scenario: Concurrent release attempts

- **WHEN** another release starts during validation or publication
- **THEN** the workflow's existing concurrency policy covers both phases
