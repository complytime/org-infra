# Tasks

Implementation is limited to `org-infra`. A blocked platform/check combination
must be recorded with its evidence/provider dependency, not silently shipped or
marked supported. New collectors, provider changes, Gemara adoption, and compliance
workflow redesign require follow-up work.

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

- [ ] 2.1 Complete `docs/AMPEL_SECURITY_HYGIENE.md` with the tested GitHub owner,
  GitLab group-owner/admin, repository/project, and external-collaborator
  visibility requirements; verify each permission statement against a versioned
  source and record that ordinary CI tokens are not assumed sufficient.
- [ ] 2.2 Extend `tests/test_ampel_security_hygiene.py` and
  `tests/fixtures/ampel-security-hygiene/evidence-contracts.yaml` with denied,
  redacted, stale, truncated, and wrong-platform cases; verify none can establish
  compliance for an applicable required check.
- [x] 2.3 Record supported timestamp sources, evaluation-time injection, and
  actual provider result mapping in `docs/AMPEL_SECURITY_HYGIENE.md`; verify the
  contract never treats secret updates as rotation or absent findings as proof.

## 3. Implement Credential Policy Steps with Their Tests

- [x] 3.1 Create
  `compliance/ampel/security-hygiene/require-token-max-age.json` for evidence-ready
  combinations, or record unsupported combinations in
  `docs/AMPEL_SECURITY_HYGIENE.md`; extend
  `tests/test_ampel_security_hygiene.py` with 90-day, older, malformed, future-date,
  and unsupported-timestamp cases; verify all advertised combinations pass the
  behavioral suite.
- [x] 3.2 Create
  `compliance/ampel/security-hygiene/restrict-inactive-tokens.json` for
  evidence-ready combinations; extend `tests/test_ampel_security_hygiene.py` with
  30-day boundaries, confirmed never-used grace, ambiguous null, and inactive
  credential cases; verify unknown values never become confirmed usage.
- [x] 3.3 Create
  `compliance/ampel/security-hygiene/require-token-expiration.json` for
  evidence-ready combinations; extend `tests/test_ampel_security_hygiene.py` with
  finite, non-expiring, hidden, date-only, and inconsistent-expiry cases; verify
  the documented issuer boundary is preserved.
- [ ] 3.4 Create
  `compliance/ampel/security-hygiene/require-read-only-deploy-keys.json`; extend
  `tests/test_ampel_security_hygiene.py` with equivalent GitHub/GitLab read-only,
  write-enabled, disabled, malformed, and complete-empty cases; verify a single
  shared identity produces equivalent outcomes.
- [x] 3.5 Create
  `compliance/ampel/security-hygiene/require-deploy-key-max-age.json` and
  `compliance/ampel/security-hygiene/restrict-inactive-deploy-keys.json` only for
  evidence-ready combinations; extend `tests/test_ampel_security_hygiene.py` with
  registration-age and last-use boundary cases; verify guidance distinguishes
  registration age from private-key generation and rotation from revocation.
- [x] 3.6 Update `docs/AMPEL_SECURITY_HYGIENE.md` with released credential IDs,
  threshold authority, remediation guidance, and explicit blocked rows; verify
  every created JSON file has tested native predicate contracts and no unsupported
  coverage claims.

## 4. Implement Member and Pipeline Policy Steps with Their Tests

- [x] 4.1 Create
  `compliance/ampel/security-hygiene/require-member-mfa-github.json` only after
  complete granted-access coverage is established; extend
  `tests/test_ampel_security_hygiene.py` with inherited/direct/outside-collaborator,
  explicit bot, human-service-account, missing-field, and truncated-inventory
  cases; otherwise record the blocker in `docs/AMPEL_SECURITY_HYGIENE.md`.
- [x] 4.2 Create
  `compliance/ampel/security-hygiene/require-member-mfa-gitlab.json` only after the
  corresponding GitLab access/MFA contract is established; extend
  `tests/test_ampel_security_hygiene.py` with project-direct, inherited,
  invited-group, redacted-MFA, enforcement-grace, and SSO-without-assurance cases;
  otherwise record the blocker in `docs/AMPEL_SECURITY_HYGIENE.md`.
- [x] 4.3 Create
  `compliance/ampel/security-hygiene/restrict-workflow-token-permissions-github.json`
  only with a documented effective-permissions baseline; extend
  `tests/test_ampel_security_hygiene.py` with compliant, job-override,
  workflow-override, and default-only evidence cases; otherwise document the
  missing scanner/evidence dependency in `docs/AMPEL_SECURITY_HYGIENE.md`.
- [x] 4.4 Create
  `compliance/ampel/security-hygiene/restrict-ci-job-token-access-gitlab.json`
  only with a documented approved-access baseline; extend
  `tests/test_ampel_security_hygiene.py` with compliant, excessive-scope,
  permissive-allowlist, and unavailable-effective-setting cases; otherwise
  document the dependency in `docs/AMPEL_SECURITY_HYGIENE.md`.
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
  selection, explicit manual pack/all choice, shared-machinery triggers, and
  per-pack image/digest propagation; verify the branch-protection default,
  immutable Quay tags, and existing signing/attestation protections are retained.
- [x] 6.3 Create `tests/test_ampel_complypack_publish.py` covering generic and
  selected-Ampel publication, matrix identities, selected/all dispatch, affected
  domains, validation-before-push, promotion gating, and pack-specific concurrency;
  verify an invalid selection cannot reach a registry mutation step.
- [x] 6.4 Update `docs/AMPEL_SECURITY_HYGIENE.md` and `README.md` with publication
  inputs, the GHCR-to-Quay rebuild flow, and standalone/consolidated choices; verify
  examples preserve existing branch-protection identity and make no publication
  claim before an authorized release.

## 7. Document Downstream Adoption without Implementing It

- [x] 7.1 Incorporate the catalog/control/requirement and assessment-plan visuals
  from `openspec/changes/ampel-security-hygiene/examples.md` into
  `docs/AMPEL_SECURITY_HYGIENE.md`; verify shared requirement IDs and
  platform-suffixed IDs match the released granular policies.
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

## Implementation checkpoint — 2026-12-17

- Implemented evidence/readiness documentation, synthetic time/quality/native-field
  probes, real evaluator/error paths, canonical assembly, inventory validation,
  release-gated publication, isolated per-pack signing/promotion, and adoption
  visuals. All existing branch-protection policies have positive/negative real
  evaluator fixtures on both platform shapes; source policy bytes are unchanged.
- Tasks 3.1–3.3, 3.5, and 4.1–4.4 take the design's conditional/documented-blocker
  outcome: no combination is evidence-ready, so no native hygiene JSON is created.
  Synthetic tests validate proposed semantics, not supported collection.
- **2.1 remains incomplete:** versioned GHES 3.16 and GitLab 18.6 sources are
  documented, but live owner/admin audit authorization and complete native
  collection have not been tested. No live credentials were used.
- **2.2 remains incomplete:** quality probes reject denied/redacted/stale/truncated
  evidence, but the pinned host/provider can aggregate an absent required
  predicate with another pass into a passing log. Characterization tests record
  that blocker; they do not assert production compliance.
- **3.4 remains incomplete:** shared GitHub `read_only` / GitLab `can_push` fixture
  probes pass, but the required native JSON cannot be released without verified
  collection completeness and coverage enforcement.
- The host/provider POC uses released resolver, Generate/Scan, and Gemara writer
  code, schema-valid synthetic documents, local assembled content, and mocked
  collection. The missing-finding case explicitly fault-injects a removed result;
  it does not claim Ampel naturally drops results or exercise plugin transport.
- New hygiene/union release identities remain blocked in authoritative metadata.
  Orchestration reports the blocker and skips their registry jobs. Generic direct
  calls with a blocked selection fail before registry login/push.
- No new hygiene policies, empty hygiene artifacts, registry pushes, live
  credential collection, consumer rollout, or provider fixes were introduced.
  Compliance workflows, branch-protection source policies, `sync-config.yml`,
  and `.complytime/complytime.yaml` remain unchanged.
- This is a reviewable infrastructure/readiness increment, not completion of all
  native-policy deliverables or release approval. Keep the three blocked tasks
  open and retain the change unarchived for follow-up.
- Final validation: `make lint`; `make test` (821 Python + 28 Node tests,
  119 real-tool cases deselected); `make test-ampel` (191 tests);
  `actionlint` and offline `zizmor` on all four publication/test workflows;
  `cue vet` for both generated Gemara documents against `v1.2.0`; strict OpenSpec
  validation. All passed. Strict validation retains the pre-existing archive
  prerequisite noted above. No archive or release approval is implied.
