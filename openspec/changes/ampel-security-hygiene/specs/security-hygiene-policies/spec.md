## Purpose

Provide comparable GitHub and GitLab security-hygiene assessments without
mistaking incomplete evidence for healthy credentials, members, or pipelines.

## ADDED Requirements

### Requirement: Offline policy readiness is distinct from deployment

Offline implementation SHALL deliver all ten canonical JSON policies with
real-Ampel behavioral tests and versioned native-field or mapped-fact contracts.
Permission documentation SHALL cite versioned sources without requiring live
credentials. Local identifiers SHALL NOT imply built-in collectors. Documenting
a collector dependency SHALL NOT substitute for a working policy.

#### Scenario: Policy is validated before collection exists

- **WHEN** canonical JSON passes positive, negative, boundary, and evidence-error fixtures for its documented local input contract
- **THEN** the policy MAY be retained as offline-validated for later use without claiming deployed collector or provider support

#### Scenario: Provider compatibility is unresolved

- **WHEN** integration characterization identifies missing-evidence coverage limitations
- **THEN** those limitations SHALL remain explicit prerequisites for later release and consumption rather than block offline authoring

#### Scenario: A native API does not expose a required fact

- **WHEN** a policy requires issuer lifecycle, correlated enrollment, or effective authorization facts unavailable from one native response
- **THEN** its versioned local input contract SHALL define those authoritative facts and identify the collection limitation without claiming native support or deferring the actual policy

### Requirement: Platform-neutral objectives and unique policy identities

The content SHALL share a granular policy across platforms when the verifiable
condition is equivalent. Separate implementations SHALL have unique,
platform-suffixed IDs and reference the same safeguard control. Policy IDs SHALL
remain suitable for direct matching to Gemara assessment requirement IDs.

#### Scenario: Equivalent deploy-key protection

- **WHEN** either platform provides the evidence for a shared read-only deploy-key check
- **THEN** the same policy identity SHALL evaluate the equivalent security condition

#### Scenario: Different pipeline authorization mechanisms

- **WHEN** the implementations assess different platform-specific authorization mechanisms
- **THEN** their policy IDs SHALL identify their respective platforms without duplicating the safeguard control

### Requirement: Explicit coverage contracts

Each check SHALL document supported platforms, credential or identity types,
target scope, evidence fields, freshness, collection privileges, known deployment
limitations, and required collection capabilities. Unsupported combinations SHALL
be identified explicitly and SHALL NOT be advertised as production-ready.

#### Scenario: Deployment does not expose a required field

- **WHEN** a platform version or permission level cannot expose required evidence
- **THEN** the coverage contract SHALL identify the limitation and the prerequisite for support

#### Scenario: Collector changes are required

- **WHEN** current collection cannot establish a check's evidence contract
- **THEN** the check SHALL remain blocked for that combination rather than claim ready coverage

### Requirement: Token age assessment

The token-age check SHALL identify active, in-scope long-lived tokens older than
90 elapsed days using authoritative issuance or verified replacement evidence.
Access-grant and secret-storage update timestamps SHALL NOT substitute for
issuance or rotation evidence.

#### Scenario: Token exceeds maximum age

- **WHEN** a token's authoritative age exceeds 90 days
- **THEN** the check SHALL fail and recommend replacement and revocation of the old credential

#### Scenario: Token is at or below maximum age

- **WHEN** a token's authoritative age is at most 90 days
- **THEN** the age check SHALL pass for that token

#### Scenario: Only storage metadata is available

- **WHEN** evidence supplies only a secret update time or an access-grant time
- **THEN** the check SHALL NOT report verified token-age compliance

### Requirement: Credential inactivity assessment

The inactivity check SHALL flag active, in-scope credentials last used more than
30 elapsed days ago. Never-used credentials SHALL use a 30-day provisioning grace
period only when never-used status and issuance time are established. Unknown
last-use values SHALL NOT be interpreted as confirmed inactivity or recent use.

#### Scenario: Previously used credential is stale

- **WHEN** authoritative last use is more than 30 days before evaluation
- **THEN** the check SHALL fail and recommend reviewing and revoking unnecessary access

#### Scenario: Credential was used at the boundary

- **WHEN** authoritative last use is exactly 30 days before evaluation
- **THEN** the inactivity check SHALL pass for that credential

#### Scenario: Confirmed never-used credential

- **WHEN** a credential is explicitly confirmed never used and was issued more than 30 days ago
- **THEN** the inactivity check SHALL fail for that credential

#### Scenario: Last-use meaning is unknown

- **WHEN** a missing or null last-use field does not establish never-used status
- **THEN** the check SHALL report an evidence limitation rather than a definitive inactivity assessment

### Requirement: Token expiration assessment

The expiration check SHALL require a known finite expiration for active,
in-scope long-lived tokens. The evidence contract SHALL distinguish an
authoritative non-expiring token from a token whose expiration is unavailable.

#### Scenario: Non-expiring token

- **WHEN** authoritative evidence identifies an in-scope token as non-expiring
- **THEN** the expiration check SHALL fail

#### Scenario: Known finite expiration

- **WHEN** an active token has an authoritative future expiration
- **THEN** the expiration check SHALL pass for that token

#### Scenario: Expiration is hidden

- **WHEN** required expiration metadata is unavailable
- **THEN** the check SHALL NOT infer either a compliant expiration or a confirmed non-expiring token

### Requirement: Deploy-key access and lifecycle assessment

The content SHALL assess whether enabled deploy keys grant write access and
whether their age and inactivity exceed the documented baseline. Deploy-key age
SHALL use an authoritative key-registration timestamp and SHALL be described as
registration age, not proof of private-key generation or custody.

#### Scenario: Write-enabled deploy key

- **WHEN** an enabled deploy key grants repository write access
- **THEN** the read-only check SHALL fail with platform-appropriate remediation

#### Scenario: Old read-only deploy key

- **WHEN** a read-only deploy key has been registered for more than 90 days
- **THEN** its access check SHALL pass and its separate age check SHALL fail

#### Scenario: No deploy keys

- **WHEN** a complete, authorized inventory establishes that no in-scope deploy keys exist
- **THEN** the absence of keys SHALL NOT be treated as a collection failure

### Requirement: Credential remediation guidance

Findings SHALL distinguish replacement of required credentials from revocation of
unused or exposed credentials. A finding SHALL NOT assert completed rotation,
revocation, exposure detection, or superseded-token cleanup without evidence
establishing that condition.

#### Scenario: Required credential exceeds age baseline

- **WHEN** an age finding recommends rotation
- **THEN** its guidance SHALL include migrating consumers and revoking the replaced credential

#### Scenario: Credential is no longer needed

- **WHEN** inactivity evidence identifies a credential for retirement review
- **THEN** guidance SHALL recommend revocation after dependency review rather than blind rotation

### Requirement: Member MFA coverage

Member MFA checks SHALL require MFA for human accounts with granted repository
access, including direct, inherited, and external access. Anonymous public readers
SHALL be excluded. Account classification and any exclusions SHALL be explicit;
human-operated service accounts SHALL NOT be exempt solely because of their name.

#### Scenario: External collaborator lacks MFA

- **WHEN** an external human collaborator with granted repository access has MFA disabled
- **THEN** the member MFA check SHALL fail

#### Scenario: Inherited member lacks MFA

- **WHEN** a human account inherits repository access and has MFA disabled
- **THEN** the member MFA check SHALL fail

#### Scenario: Membership coverage is partial

- **WHEN** MFA is enabled for visible members but another required membership source is missing
- **THEN** the check SHALL NOT report that all repository members have MFA enabled

#### Scenario: Explicit non-human identity

- **WHEN** authoritative evidence identifies an application or bot identity
- **THEN** its exclusion from human MFA evaluation SHALL be recorded and SHALL NOT imply credential compliance

### Requirement: MFA configuration is not enforcement evidence

Member enrollment checks SHALL remain distinct from MFA enforcement checks.
Enforcement settings, enrollment grace periods, or SSO configuration alone SHALL
NOT establish that every in-scope human currently satisfies the MFA requirement.

#### Scenario: Enforcement with an unenrolled member

- **WHEN** MFA enforcement is configured but a member in a grace period lacks MFA
- **THEN** the member MFA check SHALL fail

#### Scenario: SSO without MFA assurance

- **WHEN** SSO is configured without evidence establishing the required MFA assurance
- **THEN** SSO configuration SHALL NOT substitute for MFA evidence

### Requirement: Pipeline credential access assessment

The content SHALL provide separate platform-specific checks for GitHub workflow
token permissions and GitLab CI job-token access restrictions. Each check SHALL
state the authorization condition it proves and SHALL NOT equate repository
defaults or a configured restriction with proof of all effective pipeline access.

#### Scenario: Elevated GitHub job permissions

- **WHEN** a job grants permissions outside the check's documented allowed baseline
- **THEN** a read-only repository default SHALL NOT cause that check to pass

#### Scenario: GitLab job-token authorization exceeds baseline

- **WHEN** the effective job-token access configuration exceeds the documented allowed scope
- **THEN** the GitLab-specific check SHALL fail

#### Scenario: Only default settings are available

- **WHEN** evidence covers defaults but not required job-level or inherited overrides
- **THEN** the result SHALL disclose the limited coverage and SHALL NOT claim complete pipeline least privilege

### Requirement: Evidence quality and applicability

Required checks SHALL NOT establish compliance from missing, stale, malformed,
unauthorized, or incomplete evidence. Genuine platform mismatch SHALL remain
distinct from missing required evidence. Complete empty inventories SHALL remain
distinct from failed collection.

#### Scenario: Missing required predicate

- **WHEN** an applicable check lacks its required evidence
- **THEN** validation SHALL reject a passing or not-applicable interpretation of that missing evidence

#### Scenario: Wrong-platform evidence

- **WHEN** a GitHub-specific check receives only GitLab evidence
- **THEN** that check SHALL NOT create a GitHub violation or claim GitHub compliance

#### Scenario: Partial inventory

- **WHEN** an inventory excludes unread pages or required access sources
- **THEN** it SHALL NOT establish a complete audit even if every visible entry is compliant

### Requirement: Reproducible and privacy-preserving assessments

Assessments SHALL retain the evaluation time, baseline, scope, and evidence
provenance needed to explain results. Evidence SHALL exclude secret values and
private keys. Member-level security findings SHALL be designated sensitive and
SHALL NOT appear in public documentation or public summary examples.

#### Scenario: Historical time-based evaluation

- **WHEN** a fixture or retained assessment is evaluated against its recorded time and baseline
- **THEN** its boundary result SHALL be reproducible

#### Scenario: Sensitive findings

- **WHEN** a member lacks MFA or a credential violates a baseline
- **THEN** public examples SHALL use synthetic identities and contain no usable credentials

### Requirement: Behavioral release validation

Every released check SHALL have positive, negative, boundary, and evidence-error
fixtures for each advertised platform combination. Release validation SHALL
exercise actual policy evaluation and the provider-visible result mapping rather
than accept syntax validation or successful packaging as proof of correctness.

#### Scenario: Equivalent platform fixtures

- **WHEN** equivalent compliant and noncompliant evidence is evaluated for both supported platforms
- **THEN** each platform SHALL produce the expected comparable outcomes

#### Scenario: Missing evidence produces an apparent pass

- **WHEN** integration validation discovers a synthetic pass or misleading skip for missing evidence
- **THEN** the affected combination SHALL be blocked from release until resolved

### Requirement: Visual adoption documentation

Documentation SHALL illustrate policy identities, source organization, standalone
and consolidated Gemara policy choices, mixed-platform target configuration,
publication flow, and result interpretation. Examples SHALL distinguish existing
capabilities, proposed artifacts, and blocked integrations without inventing
schema fields or implying automatic routing.

#### Scenario: Reader selects consolidated coverage

- **WHEN** a reader follows the consolidated configuration example
- **THEN** the example SHALL identify one combined Gemara policy and one corresponding complete Ampel pack

#### Scenario: Future collection behavior

- **WHEN** an example requires custom collection specs or organization/group correlation
- **THEN** its labels SHALL state those prerequisites instead of presenting it as runnable today
