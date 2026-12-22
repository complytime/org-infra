# Spec Delta

## Purpose

Keep automated Gaze release updates internally consistent and expose
installation or baseline incompatibilities before downstream rollout.

## ADDED Requirements

### Requirement: Atomic release pins

The updater SHALL propose the production release and executable adoption
example release together without changing unrelated values.

#### Scenario: Compatible stable release

- **WHEN** the updater selects a new stable release
- **THEN** production and adoption example pins change to that release
- **AND** neighboring configuration remains unchanged

### Requirement: Reviewed major installation

Installation SHALL support stable v1 and v2 releases and reject malformed
or unsupported versions before invoking the package installer. Production
and compatibility checks SHALL use the same installation policy.

#### Scenario: Supported override

- **WHEN** a caller selects a stable v1 release instead of the v2 default
- **THEN** installation uses the reviewed v1 package location

#### Scenario: Unsupported or malformed release

- **WHEN** a caller selects an unsupported major or malformed release
- **THEN** installation fails with an actionable diagnostic
- **AND** no package installation is attempted

### Requirement: Independent compatibility feedback

The compatibility check SHALL run for relevant release changes independently
of configuration validation and SHALL fail on installation or contract errors.

#### Scenario: Configuration validation fails

- **WHEN** configuration validation fails for a release update
- **THEN** compatibility validation remains eligible to run

#### Scenario: Incompatible upstream release

- **WHEN** installation or passing or failing baseline contracts break
- **THEN** compatibility validation reports failure

#### Scenario: Unrelated pull request

- **WHEN** a pull request changes no dependency-validation inputs
- **THEN** path selection reports success and expensive validation jobs report
  skipped results rather than leaving required checks pending

### Requirement: Documented merge enforcement

The release procedure SHALL identify the required configuration and compatibility
checks and distinguish documented requirements from remotely enforced settings.

#### Scenario: Status checks are not required remotely

- **WHEN** repository governance does not require the documented checks
- **THEN** delivery records the administrator action still needed
- **AND** does not claim merge enforcement is configured
