## MODIFIED Requirements

### Requirement: Automatic publish on policy change

The consumer workflow SHALL publish the affected standalone and consolidated
Ampel complypacks to GHCR when canonical policy JSON changes on the main branch.
Changes to the three publication workflow definitions or assembly helper SHALL
also trigger publication. Validation-only dependencies SHALL trigger the separate
test workflow without causing artifact publication.

#### Scenario: Policy file pushed to main

- **WHEN** a commit is pushed to the main branch that modifies canonical JSON policy files under `compliance/ampel/branch-protection/`
- **THEN** the branch-protection and consolidated repository-security complypacks SHALL be packed and pushed to GHCR with a `sha-<commit>` tag

#### Scenario: Unrelated files changed

- **WHEN** a commit changes neither canonical policy JSON nor publication workflow definitions or assembly logic
- **THEN** the complypack publish workflow SHALL NOT trigger solely for that change

#### Scenario: Security hygiene policy file pushed to main

- **WHEN** a commit changes security-hygiene policy content on the main branch
- **THEN** the security-hygiene and consolidated repository-security complypacks SHALL be published

#### Scenario: Publication machinery changes

- **WHEN** a commit changes one of the three publication workflow definitions or the assembly helper
- **THEN** publication checks SHALL cover all potentially affected packs

#### Scenario: Validation-only dependencies change

- **WHEN** a commit changes tests, fixtures, lint configuration, dependencies, provider pins, or policy documentation without changing publication inputs
- **THEN** the test workflow SHALL validate the affected behavior without triggering publication

## ADDED Requirements

### Requirement: Standalone and consolidated artifact choices

Publication SHALL offer branch-protection, security-hygiene, and consolidated
repository-security complypacks with distinct stable identities. The
branch-protection identity and content scope SHALL remain backward-compatible.
All three SHALL identify the Ampel evaluator.

#### Scenario: Existing consumer

- **WHEN** an existing consumer fetches the branch-protection artifact
- **THEN** it SHALL receive branch-protection content without newly bundled hygiene requirements

#### Scenario: Hygiene-only consumer

- **WHEN** a consumer fetches the security-hygiene artifact
- **THEN** it SHALL receive the released hygiene policies without branch-protection policies

#### Scenario: Consolidated consumer

- **WHEN** a consumer fetches the repository-security artifact
- **THEN** it SHALL receive the exact union of the two standalone policy sets from the same source revision

### Requirement: Canonical source assembly

The consolidated pack SHALL be assembled from the two canonical policy domains
without maintaining copied source policies. Assembly SHALL reject duplicate
policy identities, exclude fixtures and supporting documents, and preserve the
policy bytes of each standalone source.

#### Scenario: Duplicate policy ID

- **WHEN** two source files define the same policy ID
- **THEN** assembly SHALL fail before publication and identify the conflicting files

#### Scenario: Same basename with distinct IDs

- **WHEN** source domains contain equal basenames but distinct policy IDs
- **THEN** assembly SHALL preserve both files without overwriting either

#### Scenario: Supporting files present

- **WHEN** test fixtures, documentation, or collection specs exist outside the canonical policy files
- **THEN** they SHALL NOT be included as granular policies in a published pack

### Requirement: Policy validation precedes publication

Publication SHALL require successful content validation, behavioral policy tests,
and pack-content checks for the selected release scope. Packaging with
evaluator-specific validation disabled SHALL NOT bypass those gates.

#### Scenario: Syntactically valid but incorrect policy

- **WHEN** a policy parses successfully but fails an expected behavioral fixture
- **THEN** publication SHALL be blocked

#### Scenario: Consolidated content differs

- **WHEN** a consolidated artifact omits, changes, or adds policy content relative to its source union
- **THEN** publication validation SHALL fail

### Requirement: Selected pack identity follows the release chain

Manual publication SHALL support selecting one pack or all packs. The selected
identity SHALL be used consistently for assembly, GHCR publication, signing,
verification, Quay destination, and release-version metadata. New packs SHALL
retain the existing explicit, signed and attested Quay promotion model.

#### Scenario: Hygiene release promotion

- **WHEN** an authorized operator selects the security-hygiene pack for release promotion
- **THEN** only that identity SHALL be rebuilt, published, signed, verified, and promoted to its matching Quay repository

#### Scenario: Publish all packs

- **WHEN** an authorized operator explicitly selects all packs
- **THEN** each SHALL complete its own validated publication chain without sharing another pack's image or digest

#### Scenario: Invalid pack selection

- **WHEN** an operator supplies an unknown pack selection
- **THEN** publication SHALL fail before any registry mutation

#### Scenario: Unsigned or conflicting release destination

- **WHEN** source verification fails or the destination release tag already exists
- **THEN** promotion SHALL fail without replacing the destination release
