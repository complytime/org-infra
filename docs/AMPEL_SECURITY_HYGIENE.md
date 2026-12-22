# Ampel Security Hygiene

This document tracks policy correctness separately from deployment readiness.
All ten granular hygiene policies are implemented and tested offline with real
Ampel against documented versioned input contracts. Find the actual files in
[compliance/ampel/security-hygiene/README.md](../compliance/ampel/security-hygiene/README.md)
and the exact input schemas in
[docs/AMPEL_POLICY_INPUTS.md](AMPEL_POLICY_INPUTS.md).
No new registry artifact has been released.

## Implementation checkpoint

The ten canonical JSON policies, real-evaluator behavioral tests, host/provider
integration POC, inventory checks, canonical assembly, and release-gated
publication chain are implemented. The deploy-key access policy retains native
API fields. Lifecycle, correlated member-MFA, and effective pipeline-access
contracts explicitly define facts for later trusted producers, not built-in APIs.
Live collection, production consumption, and publication are follow-up work, not
conditions for completing offline policy validation.

The production workflow,
[.github/workflows/reusable_compliance.yml](../.github/workflows/reusable_compliance.yml),
pins complyctl `v1.2.0` and complytime-providers `v0.3.0`. Source inspection of
the pinned provider confirms a release-readiness dependency: `ToScanResponse`
synthesizes a `Passed` step with message `all checks passed` for a required ID
without a finding in a non-error repository result. `scannedRepos` includes
every result whose status is not `error`. Consequently, successful execution,
a predicate guard, or an absent finding cannot establish evidence coverage.

The local characterization now reproduces this behavior with a real Ampel
attestation and the pinned provider's `ParseAmpelOutput` and `ToScanResponse`.
`synthetic-hygiene-probe` has a passing finding; the separately required
`synthetic-missing-evidence` has none, yet receives a passing step and an evidence
reference to the same attestation. The test imports the released provider, not a
Python reimplementation of its mapping.

The integration POC additionally calls the released host resolver, provider
`Generate`/`Scan`, and host Gemara evaluation-log writer. It uses schema-valid
synthetic catalogs/plans, a test-local assembled union, real Ampel evaluation,
and mocked collection. It does not invoke the CLI/plugin transport, OCI retrieval,
or a live platform. The generated documents were checked with `cue vet` against
Gemara `v1.2.0` definitions `#ControlCatalog` and `#Policy`.

The same characterization checks both synthetic target platforms and real
Ampel pass/fail/skip attestations. A finding maps to SDK `Passed`, `Failed`, or
`Skipped` respectively. A genuine wrong-predicate skip is preserved for the
probe's own requirement; the separate requirement with no finding still receives
the synthetic pass. Do not conflate that missing-finding fallback with every
predicate skip.

| Integration case, both synthetic platforms | Observed released host/provider outcome |
| --- | --- |
| Complete evidence | Both requirements pass with file/digest evidence references |
| Write-enabled or missing read-only field | Failed evaluation log |
| One required predicate absent; another passes | Required check is `Not Applicable`; overall log is `Passed` |
| Opposite-platform predicate required | Check remains `Not Applicable`, not a platform violation |
| Deliberately remove one finding from the real evaluator result | Required ID gets `all checks passed` and an evidence reference; overall log is `Passed` |
| Actual assembled deploy-key policy, either platform | Read-only evidence passes; enabled write access fails; its requirement ID and evidence survive Generate/Scan/reporting |

The deliberately removed finding is **fault injection**, not evidence that Ampel naturally omits a
finding. `Generate` retains matched policy IDs only; the POC supplies both matching
IDs. `Scan` separately treats an all-skipped result as an operational error.
Neither that protection nor a mixed pass/skip aggregate proves required coverage.
Passing characterization tests record these limitations; they do not satisfy the
native release gate.

## Run the local checks

Run the lightweight suite and the separate real-evaluator gate:

```bash
make test
make install-ampel
PATH="$PWD/.venv/bin:$PATH" make test-ampel
```

The focused target requires `ampel` in `PATH` at the single version pinned by
`AMPEL_VERSION` in `Makefile`. It fails rather than skips for a missing or
mismatched binary. The provider characterization also requires Go compatible with
the pinned provider and module-cache/network access. It reads the production
provider release pin from
[.github/workflows/reusable_compliance.yml](../.github/workflows/reusable_compliance.yml);
it does not modify that workflow, the provider source, or audit credentials.

`make test` deselects the `ampel` marker so existing lightweight CI jobs do not
implicitly acquire evaluator or Go-toolchain requirements. It still runs contract
validation, harness error-path tests, policy lint tests, and assembly tests.
Release validation must run **both** targets; the lightweight suite alone is not
the real-evaluator gate.

The fixtures in
[tests/fixtures/ampel-security-hygiene/evidence-contracts.yaml](../tests/fixtures/ampel-security-hygiene/evidence-contracts.yaml)
are explicitly synthetic. Their `example.invalid` predicate is a harness probe,
not a built-in Snappy contract. The probe rejects denied/redacted/stale/truncated/
missing quality labels, checks read-only values, and distinguishes a wrong
predicate from an empty complete inventory. Unknown and confirmed-never-used
usage states are recorded separately. The additional canonical-policy suite
in [tests/test_ampel_granular_policies.py](../tests/test_ampel_granular_policies.py)
tests all nine other actual files, including 90-/30-day boundaries, never-used
grace, malformed/future timestamps, unknown usage, MFA scope, effective pipeline
permissions, and each policy's result through the pinned host/provider.
Synthetic harness probes do not substitute for these actual-file tests.
Freshness labels do not prove a collector enforces freshness.

## Implemented inventory and control mappings

Every candidate uses framework `repository-security-hygiene`. The class and
control columns define proposed domain mappings, not external framework
certifications. Every ID below has a matching canonical JSON file, suitable
for direct Gemara requirement-ID matching. All are offline-validated; none of
the new identities is publication-enabled.

| Policy ID | Class | Control | Candidate scope | Readiness and dependency |
| --- | --- | --- | --- | --- |
| `require-token-max-age` | `credential-lifecycle` | `token-max-age` | Active long-lived tokens on GitHub and GitLab | Implemented: local issuer-fact contract; native issuance sources must be established per token class before consumption |
| `restrict-inactive-tokens` | `credential-lifecycle` | `token-inactivity` | Active long-lived tokens on GitHub and GitLab | Implemented: known-use/confirmed-never-used contract and explicit evaluation time; native usage sources remain a consumption prerequisite |
| `require-token-expiration` | `credential-lifecycle` | `token-expiration` | Active long-lived tokens on GitHub and GitLab | Implemented: issuer-authoritative finite UTC expiry; producer must resolve native date-only boundaries |
| `require-read-only-deploy-keys` | `credential-access` | `deploy-key-read-only` | Enabled repository/project deploy keys on both platforms | Implemented/offline-validated against local v1 contracts retaining native fields; collection, coverage enforcement, and release deferred |
| `require-deploy-key-max-age` | `credential-lifecycle` | `deploy-key-max-age` | Enabled repository/project deploy keys on both platforms | Implemented: registration-fact contract and explicit evaluation time; producer required |
| `restrict-inactive-deploy-keys` | `credential-lifecycle` | `deploy-key-inactivity` | Enabled repository/project deploy keys on both platforms | Implemented: known-use/confirmed-never-used registration grace; authoritative usage source required |
| `require-member-mfa-github` | `member-authentication` | `member-mfa` | All humans with granted GitHub repository access | Implemented: complete correlated access and enrollment contract; authorized correlation remains consumption work |
| `require-member-mfa-gitlab` | `member-authentication` | `member-mfa` | All humans with granted GitLab project access | Implemented: complete correlated access and account MFA contract; authorized correlation remains consumption work |
| `restrict-workflow-token-permissions-github` | `pipeline-security` | `pipeline-token-access` | Effective GitHub workflow and job token permissions | Implemented: fixed read-only-v1 baseline, including overrides/reusable workflows; effective-permission producer required |
| `restrict-ci-job-token-access-gitlab` | `pipeline-security` | `pipeline-token-access` | Effective GitLab CI job-token authorization | Implemented: subset of independently authorized grants/scopes; complete effective-access producer and approved baseline required |

## Platform and offering readiness

The shared credential and deploy-key IDs above each have separate GitHub and
GitLab readiness obligations. Shared identity never implies equal API coverage.

| Platform/offering | Version/API support | Candidate coverage | Status |
| --- | --- | --- | --- |
| GitHub.com | No live API collection tested | Native-field deploy-key access and explicit local lifecycle/member/workflow contracts | Offline policy validation only; no production support claim |
| GitHub Enterprise Server | GHES 3.16 documented deploy-key fields covered offline; no server tested | Read-only deploy-key condition has positive/negative fixtures | Deployment/version compatibility remains a follow-up |
| GitLab.com | No live API collection tested | Native-field deploy-key access and explicit local lifecycle/member/job-token contracts | Offline policy validation only; no production support claim |
| GitLab Self-Managed/Dedicated | GitLab 18.6 documented deploy-key fields covered offline; no instance/tier tested | Read-only deploy-key condition has positive/negative fixtures | Deployment/version compatibility remains a follow-up |

No live audit permissions have been tested or are required for this offline scope.
Ordinary repository CI tokens are not assumed sufficient. The versioned sources
below document future collection privileges; offline fixtures test policy inputs,
not whether a particular credential can access an API.

### Versioned API research, not tested audit credentials

The sources below bound future collector work. They do not certify any hosted
deployment or token, and they do not establish pagination or collection completeness.

| Versioned source | Verified boundary and remaining dependency |
| --- | --- |
| [https://docs.github.com/en/enterprise-server@3.16/rest/orgs/members](https://docs.github.com/en/enterprise-server@3.16/rest/orgs/members) | The `2fa_disabled` member filter requires an organization owner. An authenticated organization member can see concealed and public membership; fine-grained enumeration requires organization Members read permission. Organization membership is not complete repository access. |
| [https://docs.github.com/en/enterprise-server@3.16/rest/orgs/outside-collaborators](https://docs.github.com/en/enterprise-server@3.16/rest/orgs/outside-collaborators) | Outside-collaborator inventory is separate; the 2FA-disabled filter requires owner authorization. Correlate it with actual repository grants, inherited/team access, and all pages. |
| [https://docs.github.com/en/enterprise-server@3.16/rest/deploy-keys/deploy-keys](https://docs.github.com/en/enterprise-server@3.16/rest/deploy-keys/deploy-keys) | Repository deploy-key responses expose `read_only` and `created_at`; listing with a fine-grained token requires repository Administration read permission. Neither field proves private-key creation or last use. |
| [https://github.com/gitlabhq/gitlabhq/blob/v18.6.0/doc/api/project_members.md](https://github.com/gitlabhq/gitlabhq/blob/v18.6.0/doc/api/project_members.md) | `/members/all` includes visible inherited/invited access; `/members` alone does not. Invited private-group visibility has requester and version constraints. This membership response is not an MFA enrollment contract. |
| [https://github.com/gitlabhq/gitlabhq/blob/v18.6.0/doc/api/group_members.md](https://github.com/gitlabhq/gitlabhq/blob/v18.6.0/doc/api/group_members.md) | Group ownership controls some SSO/enterprise attributes; it does not establish that every project member's MFA enrollment is returned. Parent-group membership misses project-direct grants. |
| [https://github.com/gitlabhq/gitlabhq/blob/v18.6.0/doc/api/users.md](https://github.com/gitlabhq/gitlabhq/blob/v18.6.0/doc/api/users.md) | Administrator user APIs expose `two_factor_enabled` and the `two_factor` filter. Do not infer equivalent group-owner visibility from these admin responses or assume instance administration is available on GitLab.com. |
| [https://github.com/gitlabhq/gitlabhq/blob/v18.6.0/doc/api/deploy_keys.md](https://github.com/gitlabhq/gitlabhq/blob/v18.6.0/doc/api/deploy_keys.md) | Project key responses show `can_push`, `created_at`, and `expires_at`. Use the project-associated inventory, not an instance-wide inventory. |
| [https://github.com/gitlabhq/gitlabhq/blob/v18.6.0/lib/api/deploy_keys.rb](https://github.com/gitlabhq/gitlabhq/blob/v18.6.0/lib/api/deploy_keys.rb) | Project deploy-key routes require `authorize_admin_project` and paginate `deploy_keys_projects`. The instance-wide route separately requires administrator access. Group ownership alone is not a tested API permission claim. |
| [https://github.com/gitlabhq/gitlabhq/blob/v18.6.0/doc/api/project_access_tokens.md](https://github.com/gitlabhq/gitlabhq/blob/v18.6.0/doc/api/project_access_tokens.md) | Project-token examples expose issuance, nullable last-use, active/revoked state, and date-only expiry. They do not define all other token classes or prove that null means never used. |

Cached Snappy `v0.2.6` GitHub MFA examples are insufficient: GraphQL requests
`membersWithRole(first: 100)` and REST requests organization members filtered by
`2fa_disabled&per_page=100`. Neither alone proves all-page repository access
coverage. Group-owner MFA visibility and live authorization tests remain explicit
prerequisites, not tested claims.

## Required evidence contracts

Each released combination must identify its native predicate type, collector
version, platform/offering/API version, target scope, required privileges, field
semantics, collection timestamp, completeness proof, and behavioral fixture IDs.
Native predicate URLs remain unassigned until the corresponding collector
contract is verified, except for the explicitly local v1 policy-input identifiers
below. Those identifiers define future input, not built-in Snappy collection.

- **Token lifecycle:** retain issuer-authoritative issuance, last-use, expiration,
  and active/revoked state for the documented token class. GitHub access-grant
  time is not issuance time. Secret-storage `updated_at` is not rotation evidence.
- **Deploy-key access:** verify GitHub `read_only` and GitLab `can_push` against
  versioned native contracts. Include only enabled keys with established target
  scope. Missing fields do not mean read-only.
- **Deploy-key lifecycle:** distinguish registration age from private-key
  generation or custody. Do not infer last use from key registration.
- **Member MFA:** cover all granted human access, including direct, inherited,
  team/group, and outside/invited access. Record authoritative bot/application
  classifications; a human-operated service account is not exempt by name.
  Enforcement, enrollment grace, and SSO configuration are not MFA enrollment.
- **Pipeline authorization:** compare effective access to an approved baseline.
  Repository defaults alone cannot establish workflow/job least privilege;
  enabling a GitLab allowlist does not establish that its entries are approved.

Collection must distinguish complete-empty inventories from denied, redacted,
truncated, missing, stale, and malformed evidence. Freshness limits and
completeness signals need explicit verified contracts; none is assumed here.
Wrong-platform evidence neither proves compliance nor creates a violation for
the other platform.

Time-based fixtures must record an explicit UTC evaluation instant. The implemented
baseline is at most 90 elapsed days for age and at most 30 elapsed days for
inactivity; equality passes. Apply the 30-day provisioning grace only to
authoritatively confirmed never-used credentials with known issuance time.
Unknown/null last use is not confirmed never-used. Reject future issuance/use,
malformed timestamps, and inconsistent active/expired states. Date-only expiry
requires issuer-defined boundary semantics. The canonical policies read
`evaluation_time` from the local contract. Production collection and transport
of that field have not been verified.

Evidence must exclude token values, private keys, and other usable secrets.
Member and credential findings are sensitive; use synthetic identities in
fixtures and public examples.

## Member and pipeline implementation boundaries

Tasks 4.1–4.4 now deliver actual JSON and real-evaluator tests. The complete
local contracts are defined in
[docs/AMPEL_POLICY_INPUTS.md](AMPEL_POLICY_INPUTS.md).
These remain collection/consumption prerequisites, not blockers to retaining
the working policies or requests to implement collectors in this repository:

| Policy | Required follow-up before release/consumption |
| --- | --- |
| `require-member-mfa-github` | Establish complete direct, team/inherited, and outside-collaborator access correlation plus authorized enrollment visibility. Then verify missing/hidden MFA and partial inventories cannot become compliance. |
| `require-member-mfa-gitlab` | Establish complete project-direct, inherited, and invited-group access correlation plus authorized enrollment visibility for each offering/version. Parent-group membership alone is not complete project coverage. |
| `restrict-workflow-token-permissions-github` | Establish evidence from an existing scanner covering effective workflow/job overrides and an approved permission baseline through supported inputs. Repository default permissions alone are insufficient. |
| `restrict-ci-job-token-access-gitlab` | Establish effective authorization scope, approved project/group allowlist entries, and the supported baseline input contract. A configured allowlist alone does not prove approved access. |

For both MFA candidates, explicit application/bot classification can justify an
exclusion; a human-operated service account remains in scope. Anonymous public
readers are excluded because they have no granted account access. Enrollment
remains distinct from group enforcement, grace periods, or SSO/IdP configuration.
No live MFA queries or member identities enter these fixtures.

## Offline deploy-key input contract v1

The canonical policy evaluates the native security fields, without replacing
them with a precomputed compliance boolean. Its contract and synthetic cases are
recorded in
[tests/fixtures/ampel-security-hygiene/deploy-key-contracts.yaml](../tests/fixtures/ampel-security-hygiene/deploy-key-contracts.yaml).
The following are stable **local identifiers**, not hosted API endpoints or
built-in Snappy specification URLs:

- GitHub: `https://github.com/complytime/org-infra/attestations/github/deploy-keys/v1`
- GitLab: `https://github.com/complytime/org-infra/attestations/gitlab/deploy-keys/v1`

The policy accepts one matching predicate per evaluation:

```json
{
  "collection": {
    "quality": "complete",
    "http_status": 200,
    "pagination_complete": true
  },
  "values": [
    {"id": 1, "enabled": true, "read_only": true}
  ]
}
```

This is a GitHub predicate body, not a full in-toto statement. GitLab uses
`{"id": 1, "can_push": false}` records in the same envelope. Responses retain
their native field names:

- **GitHub:** `enabled` must be boolean. Disabled records are excluded; enabled
  records require boolean `read_only: true`. Missing applicability is unknown,
  not disabled. The GHES 3.16 documented response shape is the offline baseline;
  older deployments missing `enabled` need an explicitly reviewed contract.
- **GitLab:** `/projects/:id/deploy_keys` returns project-key associations.
  Every returned record requires boolean `can_push: false`. A disabled/removed
  project association is absent, not a fabricated `enabled: false` record.
- **Collection:** only `quality: complete`, numeric HTTP status `200`, and boolean
  `pagination_complete: true` are accepted. Denied, redacted, stale, truncated,
  missing, malformed, and incompletely paginated input fails—even an empty list.
  A complete empty list passes.
- **Applicability:** an unrelated predicate type skips rather than passes.
  The future orchestrator must require a finding for each applicable check;
  the existing provider limitation remains documented above.

The envelope metadata is an assertion by a future trusted collector. The CEL
policy does not itself fetch APIs, authenticate, prove that unread pages do not
exist, calculate freshness, or bind an API inventory to a repository. Before
consumption, collection must establish target/subject binding, provenance,
authorization, current evidence, all pages, and the correct predicate identifier.
Snappy `v0.2.6` contains no deploy-key specification providing this envelope.
No collector is implemented or implicitly claimed here.

Tests read the canonical JSON file, not a Python-generated substitute. They
exercise positive/negative native-shaped inventories, disabled/empty/mixed
records, malformed and cross-platform fields, collection errors, applicability,
and actual requirement correlation through the pinned host/provider.

## Release boundary and next action

All candidates remain excluded from release until their native evidence and
provider-visible negative tests pass. Existing branch-protection content remains
unchanged. No collector/provider implementation changes, compliance workflow
changes, registry mutations, or downstream rollout were performed.

All ten canonical JSON files are offline-validated against their defined inputs;
native collection dependencies remain documented separately. Offline correctness is the
acceptance boundary for this change. Complete collection and provider coverage
work before enabling hygiene/consolidated releases or production consumption.
No live permission test, provider fix, or registry publication is needed merely
to retain and test the policy for later use.

Follow-up dependencies are separate:

- **Collection:** establish per-token-class timestamps, last-use/null semantics,
  full deploy-key inventories, and complete granted-access/MFA correlation with
  versioned authorization and pagination tests.
- **Provider/host coverage:** require evidence for every applicable requirement,
  reject missing findings, and distinguish a genuine platform skip from a missing
  required predicate in the final evaluation.
- **Time/baselines:** demonstrate production evaluation-time injection and
  issuer-specific expiry boundaries. Fixture time is carried in synthetic
  evidence, not inferred to be a supported provider parameter.
- **Adoption/release:** publish only after those gates pass, then validate Gemara
  adoption and sensitive output handling in separate changes.

Credential-age remediation must provision a replacement, migrate consumers,
validate the replacement, and revoke the old credential. Inactivity remediation
must first review dependencies, then revoke unnecessary access; it is not blind
rotation. Neither guidance establishes completed revocation or exposure detection.

## Assemble standalone and consolidated content

The helper defines the authoritative pack-to-source and artifact identity mapping:

```text
compliance/ampel/
|-- branch-protection/*.json --> branch-protection pack (existing)
|             |
|             +-------------> repository-security pack (proposed union)
|             |
`-- security-hygiene/*.json -> security-hygiene pack (local content; unreleased)
    ten granular JSON files (see the directory README and input reference)
```

| Selection | Complypack ID | Proposed/existing image on GHCR and Quay |
| --- | --- | --- |
| `branch-protection` | `io.complytime.ampel-branch-protection` | `complytime/complypack-ampel-branch-protection` (existing identity) |
| `security-hygiene` | `io.complytime.ampel-security-hygiene` | `complytime/complypack-ampel-security-hygiene` (proposed) |
| `repository-security` | `io.complytime.ampel-repository-security` | `complytime/complypack-ampel-repository-security` (proposed) |

All selections identify evaluator `ampel`. Inspect machine-readable metadata
without staging or registry access:

```bash
python3 scripts/assemble-ampel-complypack.py --pack branch-protection --metadata
python3 scripts/assemble-ampel-complypack.py --pack security-hygiene --metadata
python3 scripts/assemble-ampel-complypack.py --pack repository-security --metadata
```

Assemble the existing domain into a new directory whose parent already exists:

```bash
staging_parent=$(mktemp -d)
python3 scripts/assemble-ampel-complypack.py \
  --pack branch-protection --output "$staging_parent/content"
```

The output JSON includes `content_path`, the policy file inventory, and the
artifact metadata. Domain subdirectories preserve equal basenames without
overwriting. Assembly validates every selected domain before writing output,
rejects duplicate policy IDs, copies exact source bytes, and refuses existing,
symlinked, or canonical-source output paths. Supporting documents, test fixtures,
and collector specs outside canonical policy JSON files are not included.

Local assembly now succeeds for all three selections: five branch-protection
policies, ten offline-validated hygiene policies, and their fifteen-policy union.
Exact-byte tests cover both the real inventory and isolated synthetic domains.
Assembly success does not enable publication; the independent release gate still
blocks both new identities. Empty domains and incomplete unions remain errors.

## Publication interface and release gates

The generic publisher retains `content_path` when `ampel_pack` is empty.
Selecting `ampel_pack` resolves canonical metadata after checkout, rejects image/
complypack/evaluator identity mismatches, assembles into fresh staging, and uses
that same path for packing and SBOM generation. Content validation and real Ampel
tests precede registry login/push. `--skip-validation` in the opaque packing CLI
does not bypass these tests.

The caller's manual `ampel_pack` choices are `branch-protection` (default),
`security-hygiene`, `repository-security`, or `all`. Main pushes select the
standalone domain and its union when canonical policy JSON changes. Changes to
the assembly helper or the three publication workflow definitions select all.
Each entry uses an isolated reusable publish/sign/promote chain with pack-specific
concurrency and its own image/digest outputs.

Test, fixture, Makefile, dependency, lint configuration, provider-pin, and
documentation changes trigger the separate pull-request validation workflow, not publication.
Documentation inside canonical policy directories also does not trigger
publication. Every selected publication still runs its pre-push validation;
narrower triggers do not bypass any gate.

`RELEASE_READY_PACKS` in
[scripts/assemble-ampel-complypack.py](../scripts/assemble-ampel-complypack.py)
currently permits **only the existing branch-protection pack**. The orchestration
emits a blocked warning/summary and skips registry jobs for both new identities.
Calling the generic publisher with either blocked selection fails before registry
access. Adding JSON files alone cannot enable their release.

```text
Affected domains / explicit manual selection
                  |
          Per-pack readiness check
          |                      |
       blocked                 existing ready identity
   warning; no artifact         |
                     identity check + canonical staging
                                |
                     policy/assembly/behavior tests
                                |
                     fresh GHCR build + provenance/SBOM
                                |
                          sign + verify
                                |
                explicit Quay promotion, immutable version
```

Quay promotion still requires manual `promote_quay`, a versioned destination tag,
successful signing/verification, and a destination that does not already exist.
It rebuilds on GHCR first, including forced attestations, then promotes that
fresh build; it does not promote a previous push-to-main artifact. Existing
branch-protection identities remain unchanged. No publication workflow was
dispatched and no registry artifact was published by this implementation.

## Consumption follow-up

Use
[.github/workflows/ci_compliance.yml](../.github/workflows/ci_compliance.yml)
and
[.github/workflows/reusable_compliance.yml](../.github/workflows/reusable_compliance.yml)
as the baseline for a separate consumption change. Neither workflow nor
`.complytime/complytime.yaml` changes in this implementation checkpoint.

That follow-up must establish organization/group inventory reuse across
repositories, complete access correlation, audit authentication, and explicit API
host configuration for self-managed installations. A platform hint is not proof
of API-host routing. Verify one-repository/branch/spec evaluation and
same-evaluator pack-resolution behavior before assuming evidence joins or merging
multiple packs. Pin adopted policy/pack releases and the host/provider versions.

Keep member and credential evidence in restricted storage with explicit retention
and access controls. Public summaries should contain aggregate counts and
restricted evidence references, not names of members lacking MFA. The current
public step-summary behavior needs separate review before using sensitive
hygiene evidence.

## Adoption previews

The following **partial configuration fragments are not runnable deployments**.
Both new registry artifacts and the corresponding Gemara policy entry points are
proposed, and the `v1.0.0` tags are illustrative, not published releases. Complete
adoption also requires verified native collection specs, complete target
inventories, appropriately scoped audit authentication, provider coverage
enforcement, and host/schema validation.

For a future standalone hygiene adoption, select one policy and one complete
Ampel pack:

```yaml
policies:
  - id: security-hygiene
    url: quay.io/complytime/policies-repository-security-hygiene:v1.0.0
complypacks:
  - id: ampel-security-hygiene
    url: quay.io/complytime/complypack-ampel-security-hygiene:v1.0.0
```

For future consolidated adoption, select the combined policy and its complete
union pack instead of assuming multiple same-evaluator packs merge:

```yaml
policies:
  - id: repository-security
    url: quay.io/complytime/policies-repository-security:v1.0.0
complypacks:
  - id: ampel-repository-security
    url: quay.io/complytime/complypack-ampel-repository-security:v1.0.0
```

Both fragments deliberately omit targets and collection specifications. They do
not alter `.complytime/complytime.yaml`. The fuller proposed examples remain in
[openspec/changes/ampel-security-hygiene/examples.md](../openspec/changes/ampel-security-hygiene/examples.md);
they must be reconciled with actual released policy IDs before adoption.

### Catalog, requirement, and assessment-plan preview

These diagrams show future Gemara adoption, not released hygiene content.
The shared and suffixed identities match the candidate inventory above.
All displayed granular Ampel policies exist. The corresponding Gemara catalogs
and policy entry points remain proposed adoption work.

```text
Catalog: repo-branch-protection (existing objectives)
  pull-request-enforcement
    requirement: require-pull-request
      assessment plan -> Ampel policy: require-pull-request

Catalog: repository-security-hygiene (proposed)
  deploy-key-read-only
    requirement: require-read-only-deploy-keys (shared GitHub/GitLab)
      assessment plan -> same Ampel policy ID
  member-mfa
    requirement: require-member-mfa-github
      assess-member-mfa-github -> same Ampel policy ID
    requirement: require-member-mfa-gitlab
      assess-member-mfa-gitlab -> same Ampel policy ID
```

```text
Gemara policy entry point     Catalogs/plans                  Ampel pack
ampel-bp (existing)           branch protection               branch-protection
security-hygiene (proposed)   hygiene                         security-hygiene
repository-security          both catalogs + all their plans repository-security
  (proposed)
```

One assessment plan references one requirement ID and the `ampel` executor.
Shared checks need one requirement/plan, while platform-specific implementations
have separate plans under the same safeguard control. Importing catalogs is not
assumed to expand another policy's plans or to route execution automatically.
Use the union pack rather than assuming multiple same-evaluator packs merge.

## References

- Pinned result mapping:
  [https://github.com/complytime/complytime-providers/blob/v0.3.0/cmd/ampel-provider/results/results.go](https://github.com/complytime/complytime-providers/blob/v0.3.0/cmd/ampel-provider/results/results.go)
- Pinned policy matching:
  [https://github.com/complytime/complytime-providers/blob/v0.3.0/cmd/ampel-provider/convert/convert.go](https://github.com/complytime/complytime-providers/blob/v0.3.0/cmd/ampel-provider/convert/convert.go)
- Change design:
  [openspec/changes/ampel-security-hygiene/design.md](../openspec/changes/ampel-security-hygiene/design.md)
- Implementation tasks:
  [openspec/changes/ampel-security-hygiene/tasks.md](../openspec/changes/ampel-security-hygiene/tasks.md)
