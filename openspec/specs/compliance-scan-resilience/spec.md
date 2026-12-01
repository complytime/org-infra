## ADDED Requirements

### Requirement: Scan artifacts are uploaded regardless of scan outcome

The compliance workflow SHALL upload all available scan artifacts even when the
scan has operational failures or compliance violations.

#### Scenario: Scan completes with compliance failures

- **GIVEN** the compliance workflow has reached the scan step successfully
- **WHEN** the Gemara evaluation log reports one or more failed controls
- **THEN** all available artifacts SHALL be uploaded before the job reports failure

#### Scenario: Scan completes with all checks passing

- **GIVEN** the compliance workflow has reached the scan step successfully
- **AND** complyctl exits with a zero code
- **WHEN** the Gemara evaluation log reports all controls passed
- **THEN** all artifacts SHALL be uploaded and the job SHALL report success

#### Scenario: Scan has operational failure

- **GIVEN** the compliance workflow has reached the scan step successfully
- **WHEN** complyctl exits with a non-zero code (operational failure)
- **THEN** any artifacts that were generated SHALL still be uploaded
- **AND** missing artifacts SHALL be skipped with a warning
- **AND** the final verdict SHALL fail the job after evidence publication

#### Scenario: Some providers fail during scan

- **GIVEN** the compliance workflow is configured with multiple providers
- **WHEN** some providers succeed and some fail during the scan
- **THEN** artifacts from successful providers SHALL be uploaded
- **AND** missing artifacts from failed providers SHALL produce a warning

#### Scenario: Workflow cancelled during scan

- **GIVEN** the compliance workflow is executing
- **WHEN** the workflow is cancelled while the scan is in progress
- **THEN** upload steps SHALL attempt to upload any artifacts generated
  before cancellation
- **AND** missing artifacts SHALL be skipped with a warning

### Requirement: Step summary is built from Gemara evaluation log

The compliance workflow SHALL publish the scan results to the GitHub Step Summary
using the provider-agnostic Gemara evaluation log as the data source.

#### Scenario: Gemara evaluation log exists after scan

- **GIVEN** the compliance workflow has completed the scan step
- **WHEN** one or more Gemara evaluation logs exist
- **THEN** the Step Summary SHALL display per-control results with overall status,
  a summary table, and per-requirement details sourced from the Gemara YAML
- **AND** scan execution status SHALL appear separately from policy results
- **AND** a non-zero scan exit SHALL identify an operational error and warn that
  available policy results may be partial

#### Scenario: Missing scan status or invalid evaluation logs

- **GIVEN** the compliance workflow has reached the publish steps
- **WHEN** the scan status is missing or an evaluation log is invalid
- **THEN** the Step Summary SHALL identify the missing status or evidence error
- **AND** the summary SHALL still publish results from other readable, valid logs

#### Scenario: No Gemara evaluation log exists

- **GIVEN** the compliance workflow has completed the scan step
- **WHEN** no Gemara evaluation logs were generated
- **THEN** the Step Summary step SHALL complete without error
- **AND** the summary SHALL display scan execution status and note the missing logs

### Requirement: Gemara evaluation log is uploaded as a workflow artifact

The compliance workflow SHALL upload the provider-agnostic Gemara evaluation log
produced by complyctl during a scan.

#### Scenario: Evaluation log exists after scan

- **GIVEN** the compliance workflow has completed the scan step
- **WHEN** at least one provider succeeds during the scan
- **THEN** the Gemara evaluation log SHALL be uploaded as an artifact named
  `gemara-evaluation-log`

#### Scenario: Evaluation log does not exist after scan

- **GIVEN** the compliance workflow has completed the scan step
- **WHEN** all providers fail and no evaluation log is generated
- **THEN** the upload step SHALL warn and continue (not fail the job)

### Requirement: Audit success requires successful execution and acceptable policy results

The compliance workflow SHALL require both an explicitly zero scan exit code and
acceptable results from all Gemara evaluation logs before reporting success.
The scan exit code establishes operational success, while Gemara evaluation logs
establish policy results. Neither requirement SHALL override the other.
The final verdict SHALL run after all evidence publication steps.

#### Scenario: Gemara reports compliance failure

- **GIVEN** the compliance workflow has completed all upload and publish steps
- **WHEN** any Gemara evaluation log has `result: Failed`
- **THEN** the job SHALL exit with a non-zero code

#### Scenario: Gemara reports compliance pass

- **GIVEN** the compliance workflow has completed all upload and publish steps
- **AND** complyctl exited with a zero code
- **WHEN** all Gemara evaluation logs have `result: Passed`
- **THEN** the job SHALL report success

#### Scenario: Gemara reports not applicable

- **GIVEN** the compliance workflow has completed all upload and publish steps
- **AND** complyctl exited with a zero code and at least one evaluation log exists
- **WHEN** every log has `result: Passed` or `result: NotApplicable`
- **THEN** the job SHALL report success

#### Scenario: Operational failure with passing partial results

- **GIVEN** the compliance workflow has completed all upload and publish steps
- **WHEN** complyctl exited with a non-zero code
- **AND** available Gemara evaluation logs report passing policy results
- **THEN** the job SHALL exit with a non-zero code
- **AND** an error annotation SHALL identify the operational failure

#### Scenario: Missing or invalid scan status

- **GIVEN** the compliance workflow has completed all upload and publish steps
- **WHEN** no valid scan exit code was produced
- **THEN** the job SHALL exit with a non-zero code, even if available logs pass

#### Scenario: Invalid evaluation logs

- **GIVEN** the compliance workflow has completed all upload and publish steps
- **WHEN** any evaluation log is unreadable, malformed, not a YAML mapping, or
  lacks a recognized top-level result (`Passed`, `Failed`, or `NotApplicable`)
- **THEN** the job SHALL exit with a non-zero code
- **AND** an error annotation SHALL distinguish invalid evidence from policy violations

#### Scenario: No Gemara evaluation logs found

- **GIVEN** the compliance workflow has completed all upload and publish steps
- **WHEN** no Gemara evaluation logs were generated
- **THEN** the job SHALL exit with a non-zero code

#### Scenario: Scan step was skipped

- **GIVEN** a step before the scan failed and the scan step was skipped
- **WHEN** no Gemara evaluation logs exist and no scan exit code was produced
- **THEN** the job SHALL exit with a non-zero code

### Requirement: OCI references use tag syntax for tags

Configuration files that reference OCI artifacts by tag SHALL use the colon
separator (`:tag`) and not the digest separator (`@tag`).

#### Scenario: Policy and complypack URLs reference latest tag

- **GIVEN** the complytime configuration file defines policy and complypack URLs
- **WHEN** the URLs reference a `latest` tag
- **THEN** the URL SHALL use `:latest` (not `@latest`)

#### Scenario: OCI URL incorrectly uses digest separator for tag

- **GIVEN** the complytime configuration file defines OCI artifact URLs
- **WHEN** a URL uses `@` syntax with a tag name (not a digest)
- **THEN** the configuration SHALL be considered invalid
