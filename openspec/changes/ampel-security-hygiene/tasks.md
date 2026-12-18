# Tasks

Implementation is limited to `org-infra`. A blocked platform/check combination
must be recorded with its evidence/provider dependency, not silently shipped or
marked supported. New collectors, provider changes, Gemara adoption, and compliance
workflow redesign require follow-up work.

Acceptance is offline correctness for later use. Live audit credentials, collector
implementation, provider fixes, release, and consumption are separate follow-ups.
Local input-contract identifiers must not be advertised as built-in Snappy specs.

## 1. Scaffold Evidence Contracts and Validation Fixtures

- [x] 1.1 Create `docs/AMPEL_SECURITY_HYGIENE.md` with the candidate inventory,
  stable IDs, control mappings, readiness matrix, platform/version/offering
  support, and evidence contracts; verify every candidate in
  `openspec/changes/ampel-security-hygiene/design.md` has a supported or explicitly
  blocked row.
- [x] 1.2 Create
  `tests/fixtures/ampel-security-hygiene/evidence-contracts.yaml` with synthetic
  fixture case identities, explicit UTC evaluation times, required scope,
  expected results, and authoritative baseline references; verify the fixture
  schema distinguishes unknown, never-used, and complete-empty cases without
  containing secret values.
- [x] 1.3 Create `tests/test_ampel_security_hygiene.py` with a real Ampel execution
  harness and positive/negative harness tests; update `Makefile` with a focused
  test target and a single pinned test-tool version; verify malformed fixtures,
  missing tools, and evaluator failures fail clearly rather than skip a release
  gate.
- [x] 1.4 Extend `tests/test_lint_policies.py` to include all released hygiene
  files and unique-ID/platform-suffix checks while preserving branch-protection
  assertions; verify duplicate IDs, missing guards, and malformed policies fail.

## 2. Establish Permissions and Readiness Boundaries

- [x] 2.1 Complete `docs/AMPEL_SECURITY_HYGIENE.md` with documented GitHub owner,
  GitLab group-owner/admin, repository/project, and external-collaborator
  visibility requirements; verify each permission statement against a versioned
  source and record that ordinary CI tokens are not assumed sufficient.
  Validate the documented offline contract; live credential tests are deferred.
- [x] 2.2 Extend `tests/test_ampel_security_hygiene.py` and
  `tests/fixtures/ampel-security-hygiene/evidence-contracts.yaml` with denied,
  redacted, stale, truncated, and wrong-platform cases; verify the actual policy
  fails received insufficient evidence and never passes unrelated predicates.
  Characterize missing-evidence host/provider limitations separately as future
  consumption prerequisites; do not claim this task fixes the provider.
- [x] 2.3 Record supported timestamp sources, evaluation-time injection, and
  actual provider result mapping in `docs/AMPEL_SECURITY_HYGIENE.md`; verify the
  contract never treats secret updates as rotation or absent findings as proof.

## 3. Implement Credential Policy Steps with Their Tests

- [x] 3.1 Create
  `compliance/ampel/security-hygiene/require-token-max-age.json` against the local
  issuer-fact contract; record unsupported native collection combinations in
  `docs/AMPEL_POLICY_INPUTS.md`; extend
  `tests/test_ampel_granular_policies.py` with 90-day, older, malformed, future-date,
  and unsupported-timestamp cases; verify all advertised combinations pass the
  behavioral suite.
- [x] 3.2 Create
  `compliance/ampel/security-hygiene/restrict-inactive-tokens.json` for
  the local usage-fact contract; extend `tests/test_ampel_granular_policies.py` with
  30-day boundaries, confirmed never-used grace, ambiguous null, and inactive
  credential cases; verify unknown values never become confirmed usage.
- [x] 3.3 Create
  `compliance/ampel/security-hygiene/require-token-expiration.json` for
  the local issuer-expiry contract; extend `tests/test_ampel_granular_policies.py` with
  finite, non-expiring, hidden, date-only, and inconsistent-expiry cases; verify
  the documented issuer boundary is preserved.
- [x] 3.4 Create
  `compliance/ampel/security-hygiene/require-read-only-deploy-keys.json`; extend
  `tests/test_ampel_security_hygiene.py` with equivalent GitHub/GitLab read-only,
  write-enabled, disabled, malformed, and complete-empty cases; verify a single
  shared identity produces equivalent outcomes using versioned local input
  contracts retaining native fields, without implying a built-in collector.
- [x] 3.5 Create
  `compliance/ampel/security-hygiene/require-deploy-key-max-age.json` and
  `compliance/ampel/security-hygiene/restrict-inactive-deploy-keys.json` against
  local registration/use contracts; extend `tests/test_ampel_granular_policies.py` with
  registration-age and last-use boundary cases; verify guidance distinguishes
  registration age from private-key generation and rotation from revocation.
- [x] 3.6 Update `docs/AMPEL_SECURITY_HYGIENE.md` with implemented credential IDs,
  threshold authority, remediation guidance, and explicit blocked rows; verify
  every created JSON file has tested versioned native-field or explicitly mapped
  fact contracts and no unsupported collection or deployment claims.

## 4. Implement Member and Pipeline Policy Steps with Their Tests

- [x] 4.1 Create
  `compliance/ampel/security-hygiene/require-member-mfa-github.json` against a
  complete granted-access/enrollment input contract; extend
  `tests/test_ampel_granular_policies.py` with inherited/direct/outside-collaborator,
  explicit bot, human-service-account, missing-field, and truncated-inventory
  cases; record native collection limitations separately.
- [x] 4.2 Create
  `compliance/ampel/security-hygiene/require-member-mfa-gitlab.json` against the
  explicit GitLab access/MFA input contract; extend
  `tests/test_ampel_granular_policies.py` with project-direct, inherited,
  invited-group, redacted-MFA, enforcement-grace, and SSO-without-assurance cases;
  record native collection limitations separately.
- [x] 4.3 Create
  `compliance/ampel/security-hygiene/restrict-workflow-token-permissions-github.json`
  with the documented fixed read-only-v1 effective-permissions baseline; extend
  `tests/test_ampel_granular_policies.py` with compliant, job-override,
  workflow-override, and default-only cases; document the later scanner dependency.
- [x] 4.4 Create
  `compliance/ampel/security-hygiene/restrict-ci-job-token-access-gitlab.json`
  with an explicitly authorized-baseline input contract; extend
  `tests/test_ampel_granular_policies.py` with compliant, excessive-scope,
  permissive-allowlist, and unavailable-effective-setting cases; document later
  baseline-authorization and collection dependencies.
- [x] 4.5 Update `docs/AMPEL_SECURITY_HYGIENE.md` with MFA privacy, identity
  exclusions, pipeline coverage, and evidence gaps; verify it does not advertise
  parent-group membership as full repository coverage or enforcement as enrollment.

## 5. Assemble Complypack Content without Source Duplication

- [x] 5.1 Create `scripts/assemble-ampel-complypack.py` with authoritative
  pack/source/artifact mappings, machine-readable metadata, and fresh staging for
  the three pack selections; verify it preserves domain paths and refuses unsafe
  or caller-owned output reuse.
- [x] 5.2 Create `tests/test_ampel_complypack_assembly.py` covering all selections,
  exact source bytes/IDs, unknown selection, duplicate IDs, same-basename distinct
  policies, symlink handling, and excluded supporting files; verify the union has
  neither missing policies nor overwritten basenames.
- [x] 5.3 Update `docs/AMPEL_SECURITY_HYGIENE.md` with the source tree, three-pack
  diagram, proposed OCI identities, assembly interface, and blocked-policy
  exclusion rules; verify commands against the assembly tests.

## 6. Extend Publication Steps while Preserving Existing Behavior

- [x] 6.1 Update `.github/workflows/reusable_publish_complypack.yml` with optional
  validated `ampel_pack` selection, assembly after checkout, identity consistency
  checks, pre-publication tests, and the resolved staging path for both packing
  and SBOM; verify the existing generic `content_path` route remains supported.
- [x] 6.2 Update `.github/workflows/ci_publish_complypack.yml` with affected-pack
  selection, explicit manual pack/all choice, assembly/publication-workflow triggers, and
  per-pack image/digest propagation; verify the branch-protection default,
  immutable Quay tags, and existing signing/attestation protections are retained.
- [x] 6.3 Create `tests/test_ampel_complypack_publish.py` covering generic and
  selected-Ampel publication, matrix identities, selected/all dispatch, affected
  domains, validation-before-push, promotion gating, and pack-specific concurrency;
  verify an invalid selection cannot reach a registry mutation step and
  validation-only dependencies never trigger publication.
- [x] 6.4 Update `docs/AMPEL_SECURITY_HYGIENE.md` and `README.md` with publication
  inputs, the GHCR-to-Quay rebuild flow, and standalone/consolidated choices; verify
  examples preserve existing branch-protection identity and make no publication
  claim before an authorized release.

## 7. Document Downstream Adoption without Implementing It

- [x] 7.1 Incorporate the catalog/control/requirement and assessment-plan visuals
  from `openspec/changes/ampel-security-hygiene/examples.md` into
  `docs/AMPEL_SECURITY_HYGIENE.md`; verify shared requirement IDs and
  platform-suffixed IDs distinguish implemented granular policies from proposals.
- [x] 7.2 Add standalone and consolidated `complytime.yaml` previews to
  `docs/AMPEL_SECURITY_HYGIENE.md`; verify YAML parsing and confirm every
  prerequisite, proposed artifact, and partial fragment is clearly labeled.
- [x] 7.3 Add a consumption follow-up section to `docs/AMPEL_SECURITY_HYGIENE.md`
  referencing `.github/workflows/ci_compliance.yml` and
  `.github/workflows/reusable_compliance.yml`; verify it records inventory reuse,
  host/provider limitations, authentication, release pinning, and sensitive report
  handling without changing those workflows or `.complytime/complytime.yaml`.

## 8. Final Integration Validation

- [x] 8.1 Run `make lint`, `make test`, and the focused Ampel target added to
  `Makefile`; verify all changed policy, test, script, workflow, and documentation
  paths pass their checks, including yamllint for the two publication workflows.
- [x] 8.2 Verify full action SHA pins and least-privilege job permissions in
  `.github/workflows/ci_publish_complypack.yml` and
  `.github/workflows/reusable_publish_complypack.yml`; run the available workflow
  validators and verify no consumer rollout changes were made in `sync-config.yml`.
- [x] 8.3 Extend `tests/test_ampel_security_hygiene.py` with the local integration
  POC using the production-pinned host/provider, schema-valid synthetic Gemara
  documents, mocked collection, and the assembled packs; verify requirement-ID
  correlation, both platforms, wrong-platform skips, missing findings, absent
  required evidence, and evidence references with no live tokens or registry pushes.
- [x] 8.4 Reconcile every candidate readiness row in
  `docs/AMPEL_SECURITY_HYGIENE.md` with fixtures and published-pack membership;
  verify no blocked combination is labeled ready and record separate follow-up
  dependencies for unresolved collector/provider behavior.
- [x] 8.5 Validate
  `openspec/changes/ampel-security-hygiene/` with
  `openspec validate ampel-security-hygiene --strict`; verify documented examples,
  task outcomes, and final pack inventories agree before requesting release approval.

## Workflow follow-up

- Obtain explicit approval before publishing or promoting registry artifacts.
- In `complytime-policies`, adopt stable IDs in two catalogs and three policy entry
  points; validate against the schemas and pinned host before publishing them.
- Explore efficient consumption using the current compliance workflows as the
  baseline only after the Ampel readiness matrix is established.
- Before archive, repair the existing main-spec structure in
  `openspec/specs/complypack-publish/spec.md` as mechanical spec maintenance,
  preserving its requirements; strict change validation currently reports this
  pre-existing archive prerequisite even though the proposed delta is valid.
- Archive this change after implementation and required maintainer review.

## 9. Deliver the Complete Granular Inventory

- [x] 9.1 Implement the nine remaining actual JSON policies and document local v1
  issuer, registration/use, correlated MFA, and effective-permission contracts.
  Missing collectors block consumption, not offline policy implementation.
- [x] 9.2 Execute every new canonical JSON with real Ampel for both supported
  platforms, threshold boundaries, insufficient evidence, mixed records, and
  malformed/contradictory facts. Check each positive/negative result through the
  production-pinned host/provider.
- [x] 9.3 Replace unrestricted `--changed-files` file reads with explicit stdin,
  update the publication caller, and add positive/negative CLI regression tests.
- [x] 9.4 Validate the full ten-policy inventory, fifteen-policy union, lightweight
  tests, lints, workflow checks, and strict OpenSpec validation. Reconcile all
  documentation with actual files without publishing or rolling out consumption.

## Implementation checkpoint — actual policies for later use

- The user clarified that the objective is working policies for later use, not
  immediate release/consumption. The prior 30/33 status conflated offline
  correctness with deployment readiness. Tasks 2.1/2.2 now state their offline
  acceptance explicitly; production requirements have not been declared solved.
- **2.1 complete:** versioned GHES 3.16 and GitLab 18.6 permission/field sources
  and the local v1 deploy-key input contracts are documented. Live audit tokens
  are unnecessary for this scope and remain untested.
- **2.2 complete:** real Ampel tests execute the canonical deploy-key JSON against
  denied/redacted/stale/truncated/malformed/pagination-error inputs and unrelated
  predicates. Received insufficient evidence fails; unrelated predicates skip,
  never pass. Existing provider coverage limitations remain characterized and
  explicitly deferred to consumption work.
- **3.4 complete:** the shared `require-read-only-deploy-keys.json` now exists.
  Tests preserve native GitHub `enabled`/`read_only` and GitLab `can_push` fields
  inside documented local v1 envelopes. They test the actual file and its
  assembled requirement-ID path through the pinned host/provider. These local
  identifiers are not built-in Snappy specs, and no collector is claimed.
- Tasks 3.1–3.3, 3.5, and 4.1–4.4 now deliver actual canonical JSON, not the
  previous documented-dependency outcome. All ten policies have real-evaluator
  tests; the nine added policies also have individual positive/negative
  host/provider checks. Input contracts do not claim existing native collectors.
- Local assembly contains five existing branch-protection policies, ten
  offline-validated hygiene policies, and their exact fifteen-policy union. Both new
  release identities remain blocked independently of local assembly success.
- The integration POC exercises released resolver, Generate/Scan, and report
  code with mocked collection. Missing-finding fault injection remains explicit;
  it does not establish that Ampel naturally drops findings or test transport.
- No registry pushes, live credential collection, consumer rollout, or provider
  fixes were introduced. Compliance workflows, canonical branch-protection
  policies, `sync-config.yml`, and `.complytime/complytime.yaml` are unchanged.
- Archive remains subject to the pre-existing main-spec structure prerequisite
  and maintainer review. Offline task completion is not release approval.
- Expanded validation passed: `make lint`, `make test` (869 Python and 28 Node
  tests, 643 real-tool cases deselected), `make test-ampel` (763 tests),
  `actionlint`, offline `zizmor`, and strict OpenSpec change validation.
  The new actual-policy suite includes 28 individual positive/negative pinned
  host/provider checks. Local-contract platform-suffix
  recognition now has regression coverage. Both new pack identities remain
  publication-disabled.
- Publication triggers now cover canonical policy JSON, the assembly helper, and
  the three publication workflow definitions only. Validation-only dependencies
  remain covered by pull-request tests and cannot select packs for publication.
  `actionlint` and offline `zizmor` passed for both updated trigger workflows.
