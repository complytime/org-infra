# Design

## Context

See `openspec/changes/ampel-security-hygiene/proposal.md` for motivation and scope.

Current implementation:

- `compliance/ampel/branch-protection/` contains five granular policies; some
  already evaluate GitHub and GitLab evidence in the same file.
- `openspec/specs/semantic-ampel-policies/spec.md` requires flat domain
  directories, semantic IDs, and predicate-type guards.
- `.github/workflows/ci_publish_complypack.yml` selects only branch-protection
  content and hardcodes its artifact identity through publication and promotion.
- `.github/workflows/reusable_publish_complypack.yml` accepts a content directory,
  generates the complypack configuration, and uses `--skip-validation` because the
  pinned CLI does not validate Ampel content.
- The caller builds on GHCR, signs the artifact, and explicitly rebuilds and
  promotes during a manually requested Quay release. This is not automatic
  release-event publication.
- `.github/workflows/ci_compliance.yml` selects one policy ID and calls
  `.github/workflows/reusable_compliance.yml`. The reusable workflow builds
  complyctl v1.2.0 and complytime-providers v0.3.0, fetches OCI content, generates,
  scans, and reports from Gemara evaluation logs.
- `.complytime/complytime.yaml` currently associates repository targets with
  `ampel-bp` and the branch-protection collection spec.
- The pinned Ampel provider matches requirement IDs directly to granular policy
  IDs and rejects duplicate policy IDs. Its scan loop evaluates one repository,
  branch, and spec at a time; it does not join arbitrary evidence snapshots.
- The pinned result mapper can synthesize passing assessments for requirements
  with no findings. Guards alone therefore do not establish complete coverage.

This change must not turn documentation of future behavior into an assertion that
the current host/provider already implements that behavior.

## Goals / Non-Goals

**Goals:**

- Author maintainable Ampel policies and evidence contracts for both platforms.
- Keep reusable security conditions shared and different mechanisms explicit.
- Preserve source ownership and existing artifact compatibility.
- Make release readiness depend on behavioral evidence, not successful packing.
- Supply visual examples suitable for the later Gemara and consumption work.

**Non-Goals:**

- No new provider API, platform/profile selector, or custom Gemara schema.
- No automatic collection of every credential or identity from a repository URL.
- No new scanners, cloud/IdP integrations, or remediation automation.
- No expansion of the current compliance workflow's permissions or public output.
- No duplicate legacy SpecKit tree: this proposal uses the configured OpenSpec
  workflow and keeps the examples alongside its artifacts.

## Decisions

### 0. Separate offline correctness from later deployment

The approved implementation scope is actual policy authoring and offline
validation for later use, not immediate release or consumption. A versioned local
input contract may retain documented native API fields, or explicitly define
mapped issuer/account/scanner facts, without claiming a built-in Snappy
specification exists. Preserve source facts and transformation provenance for
later collection; never substitute a producer's precomputed compliance boolean.
Test the canonical JSON with real Ampel and representative positive/negative
fixtures. A collector must later produce and authenticate that contract.

Versioned permission research replaces live audit credential tests in this scope.
Provider/host compatibility limitations remain characterized and documented; fixing
them is not required to finish offline policy work. Those limitations continue to
block new artifact publication and production consumption. The deliverable is
all ten actual policies, not a completed checklist of documented blockers.
Where a native API cannot supply a required fact, the contract specifies the
authoritative fact that a later trusted producer must establish; that platform/
credential combination remains unsupported for consumption until it can do so.
The explicit contracts are in `docs/AMPEL_POLICY_INPUTS.md`.

### 1. Two canonical domains and three distributable packs

Maintain flat domain directories:

```text
compliance/ampel/
|-- branch-protection/         existing canonical policies
`-- security-hygiene/          new canonical policies

tests/fixtures/ampel-security-hygiene/
|-- github/
`-- gitlab/

docs/AMPEL_SECURITY_HYGIENE.md  coverage contracts and operating limitations
```

Use one source domain for hygiene rather than splitting it into several packs by
credential/MFA/pipeline category. This makes the initial adoption choice small.
Document safeguard categories in the coverage matrix and Gemara control mapping.

| Pack | Complypack ID | Image name on GHCR and Quay | Sources |
| --- | --- | --- | --- |
| Existing | `io.complytime.ampel-branch-protection` | `complytime/complypack-ampel-branch-protection` | Branch protection |
| Hygiene | `io.complytime.ampel-security-hygiene` | `complytime/complypack-ampel-security-hygiene` | Security hygiene |
| Consolidated | `io.complytime.ampel-repository-security` | `complytime/complypack-ampel-repository-security` | Both |

These new image names are proposed identities, not existing registry resources.

**Alternatives:** a pack per platform duplicates adoption choices and encourages
semantic drift; a pack per safeguard creates unnecessary release coordination; a
single replacement mega-pack breaks the existing branch-protection boundary.

### 2. Shared granular policies first, explicit suffixes when necessary

A shared condition uses one unsuffixed policy ID and supports both native
predicate shapes. Different platform mechanisms use `-github` and `-gitlab`
suffixes and refer to the same semantic safeguard control when appropriate.
Never discriminate platforms by payload shape alone: use declared predicate
types, then validate fields within that contract.

```text
Shared condition:
  require-read-only-deploy-keys
    GitHub read_only = true
    GitLab can_push  = false

Different mechanisms:
  restrict-workflow-token-permissions-github
  restrict-ci-job-token-access-gitlab
```

Each JSON filename matches its policy ID. Policy IDs become the downstream
Gemara requirement IDs. Domain control references use
`framework: repository-security-hygiene`, with safeguard classes such as
`credential-lifecycle`, `credential-access`, `member-authentication`, and
`pipeline-security`. The later catalog must adopt those exact published
references. Do not invent external framework mappings without verification.

**Alternatives:** duplicate IDs in platform folders are rejected by the current
loader; copying every check per platform adds drift. Lifecycle/account/scanner
contracts explicitly permit mapped facts because no single native response
establishes issuer lifecycle, complete granted-access MFA, or effective pipeline
authorization. This is an input contract, not an implementation of a
normalization service. Deploy-key access retains its native-field contract.

### 3. Establish contracts before finalizing consumable policy inventory

Create a checked-in coverage matrix in `docs/AMPEL_SECURITY_HYGIENE.md`. Each row
records policy ID, safeguard/control mapping, supported credential classes,
platform/version/offering, collection scope, predicate type, field semantics,
required privileges, completeness/freshness checks, fixtures, and readiness.

Required granular policy files:

| File under `compliance/ampel/security-hygiene/` | Condition |
| --- | --- |
| `require-token-max-age.json` | Active long-lived token age at most 90 days |
| `restrict-inactive-tokens.json` | Last use at most 30 days ago |
| `require-token-expiration.json` | Known finite future token expiration |
| `require-read-only-deploy-keys.json` | No enabled write-capable deploy keys |
| `require-deploy-key-max-age.json` | Key registration age at most 90 days |
| `restrict-inactive-deploy-keys.json` | Known last use at most 30 days ago |
| `require-member-mfa-github.json` | All in-scope human access has MFA |
| `require-member-mfa-gitlab.json` | Same objective with GitLab evidence |
| `restrict-workflow-token-permissions-github.json` | Explicit permitted workflow-token access |
| `restrict-ci-job-token-access-gitlab.json` | Explicit permitted job-token access |

This is the required ten-file inventory, not a claim that every native endpoint
supplies every field. Each file must work against its explicit versioned local
input contract. Missing native collection blocks consumption, not offline policy
authoring. Shared files must document narrower native credential/platform support;
sharing must not weaken the condition to obtain feature parity.

Before declaring offline implementation complete, every candidate must be
implemented and behaviorally validated against its documented input contract.
Documenting a collection dependency does not satisfy policy implementation.
No release is required.
Do not silently drop age, inactivity, MFA, or pipeline goals.

**Alternatives:** implementing CEL against guessed endpoints gives false
assurance; expanding this change to build missing collectors or modify the
provider would violate the agreed scope. Explicit local contracts preserve the
goals without treating unavailable facts as compliance or deferring actual files.

### 4. Preserve facts and distinguish evidence limitations

The evidence contract records issuer facts, not precomputed compliance booleans.
Keep raw values and provenance available. GitHub PAT `access_granted_at` is not
issuance time; Actions secret `updated_at` is not rotation time. GitLab project
access tokens and deploy tokens have different available lifecycle metadata.
Date-only expiry values require issuer-defined boundary semantics.

For active credentials:

- Age fails strictly beyond 90 elapsed days; exactly 90 passes.
- Inactivity fails strictly beyond 30 elapsed days; exactly 30 passes.
- Confirmed never-used credentials use a 30-day grace period from known issuance.
- Null last use is never assumed to mean never-used without documented semantics.
- Future issuance/last-use values, invalid dates, conflicting state, and expired
  credentials reported active are evidence inconsistencies, not healthy tokens.
- Revoked/disabled/expired credentials are not evaluated as active without an
  explicit control requiring cleanup of retained records.

Use explicit UTC evaluation time in fixtures. Verify the evaluator's supported
time injection before choosing production expressions; do not assume Gemara
assessment parameters automatically become Ampel variables. Policy thresholds
remain the baseline unless a supported parameter path is demonstrated. The local
contract carries `evaluation_time` explicitly; tests verify the canonical CEL
reads it. This does not assert a host parameter-injection capability. Keep each
threshold authoritative rather than repeating it in both platform branches.

Conceptual outcomes are:

| Situation | Interpretation |
| --- | --- |
| Complete evidence, condition satisfied | Pass |
| Complete evidence, condition violated | Fail |
| Complete inventory, no applicable active objects | Explicit empty/not-applicable outcome |
| Different platform | Not applicable to that implementation |
| Missing/unauthorized/stale/incomplete evidence | Cannot establish compliance |

These are interpretation labels, not new Gemara result enum values. The harness
must verify their actual Ampel/provider/Gemara mapping. If the current path
converts missing findings into passing results, block the affected combination
and record a provider follow-up. Do not patch that provider here.

Rotation findings recommend provisioning a replacement, migrating consumers,
validating the replacement, and revoking the old credential. Inactivity findings
recommend reviewing dependencies and revoking unnecessary access. There is no
exposure-detection or completed-revocation control without corresponding evidence.

**Alternatives:** secret-update heuristics and defaulting unknown values produce
unfounded passes; inventing an `Unknown` API result breaks schema compatibility;
using policy guards as a coverage proof ignores the pinned mapper's behavior.

### 5. Member MFA means actual granted-access coverage

The objective covers human identities with direct, inherited, team/group, and
external access, not anonymous public readers. Record explicit bot/application
classification; do not exempt human-operated service accounts by username.

GitHub organization-member MFA inventory does not include all outside
collaborators. GitLab parent-group membership does not automatically include all
project-direct users or invited/inherited access. Both implementations need
complete granted-access coverage and authorized MFA visibility.

Upstream Snappy has GitHub MFA specifications, but the GraphQL example requests
only the first 100 members. Reuse only after confirming pagination and required
identity scope. The GitHub REST MFA filter is restricted to organization owners;
GitLab MFA visibility requires separate verification: versioned `v18.6.0`
membership responses do not establish per-member enrollment, while administrator
user APIs expose `two_factor_enabled`. Do not assume group ownership grants the
same fields. Record exact supported versions and tested privileges before release.

MFA enrollment and MFA enforcement are different controls. Enforcement and SSO
configuration do not prove every human has MFA active. Local account enrollment
and external IdP assurance must not be silently interchanged.

**Alternatives:** organization/group-only checks are cheaper but cannot support
the advertised repository-member claim; requiring instance administration
everywhere unnecessarily broadens privileges; accepting SSO as MFA is unsound.

### 6. Pipeline checks prove bounded authorization conditions

For GitHub, document the allowed permission baseline and whether evidence covers
repository defaults, workflow overrides, and job overrides. For GitLab, document
job-token allowlist and effective authorization scope; an enabled allowlist does
not by itself establish that its entries are appropriate. Establish how approved
permissions/projects are supplied using existing interfaces before releasing.

GitHub uses a fixed conservative `read-only-v1` baseline: resolved resource
permissions may be `none`/`read`, and `id-token` must be `none`. Writes require a
separately reviewed policy, not an exemption inferred from repository defaults.
GitLab compares complete effective grants/scopes against a separately authorized
target-bound baseline included in the local input. Baseline authority must be
verified by the later consumer; it cannot be derived from observed settings.

Do not build a new workflow scanner. Facts from established scanners can be
used through the explicit local input contract. Dangerous privileged
triggers, OIDC cloud trust, runners, provenance, secret scanning, vulnerability
SLAs, and secret distribution remain follow-on check candidates rather than
unbounded additions to this first policy set.

**Alternatives:** evaluating only defaults under a full least-privilege claim
hides overrides; comparing superficially similar platform settings obscures
different authorization semantics.

### 7. Assemble packs locally without copied source policies

Add `scripts/assemble-ampel-complypack.py` with bounded choices:
`branch-protection`, `security-hygiene`, and `repository-security`. Keep the
pack-to-source and artifact identity mapping authoritative in that script, with
machine-readable metadata for the workflow. Assembly creates a fresh staging
directory with domain subdirectories and recursively loadable policy JSON files.
Reject duplicates by policy ID; preserve equal basenames under distinct domains;
exclude documentation, fixtures, and collection specs. Do not delete caller-owned
directories or place staging beneath the canonical policy roots.

The reusable workflow currently checks out its own source and accepts a
`content_path` string, not a caller's prepared directory. Therefore, caller-side
staging cannot be passed by path between jobs. Add an optional validated
`ampel_pack` input to
`.github/workflows/reusable_publish_complypack.yml`: when selected, run the
assembly helper after checkout, validate caller identity inputs against the
authoritative metadata, and use the resolved directory for packing and SBOM.
Preserve existing generic `content_path` behavior when that input is absent.

In `.github/workflows/ci_publish_complypack.yml`, use the helper's metadata for
selection and dynamic jobs rather than hardcoded branch-protection image names.
For main pushes changing canonical policy JSON, determine affected standalone
packs plus the consolidated pack. Changes to the assembly helper or the three
publication workflow definitions select all. Test/fixture/configuration/provider
pin and documentation changes trigger validation only, never publication by
themselves. Publication still runs all pre-push gates. Manual dispatch selects
one pack or all; retain branch-protection as the backward-compatible default.

```text
Canonical directories at the selected source commit
                  |
       Validate + assemble selected pack
                  |
       Pack on GHCR + provenance + SBOM
                  |
              Sign + verify
                  |
         Explicit Quay promotion
```

Each selected pack carries its own image, digest, tag, and identity through the
chain. Concurrent pack builds must not cancel unrelated packs. Preserve current
release protections, immutable destination tags, pinned actions, CLI pinning, and
job-scoped permissions. Publishing is an implementation-time authorized action,
not something performed while creating this spec.

**Alternatives:** a checked-in consolidated copy drifts; a fourth generic
manifest format adds configuration with no consumer benefit; resolving a path in
the caller fails across isolated jobs; replacing the generic reusable interface
would affect unrelated consumers.

### 8. Validate real outcomes before publishing opaque content

Add synthetic in-toto fixtures and a policy test harness with a pinned Ampel
version. Run real CEL evaluations rather than string-matching expressions.
Fixture cases cover each advertised platform, threshold boundaries, malformed and
missing data, wrong predicates, revoked/inactive objects, pagination/completeness,
and mixed healthy/unhealthy entries.

Add a fixture-based integration POC using the production-pinned host/provider,
existing compatible schema-valid test catalogs/plans, and no live audit
credentials. Check requirement-ID correlation, skip mapping, missing findings,
and expected evidence references. Test-local minimal Gemara documents do not
constitute adoption or changes in `complytime-policies`.

The host/provider may not implement evidence joins or coverage enforcement.
Record and block unsupported combinations rather than using a green Ampel-only
test as proof of end-to-end support. No publication for an affected readiness row
until all mandatory gates pass. A fixture-only check must remain labeled as such.

**Alternatives:** the existing `make lint-policies` checks JSON and guard URLs,
not behavior; `complypack --skip-validation` validates neither expressions nor
result mapping; live token tests would require unnecessary secrets and privileges.

### 9. Gemara adoption uses two catalogs and three policy entry points

Future `complytime-policies` work will preserve `ampel-bp`, introduce
`security-hygiene`, and provide consolidated `repository-security`. Shared
Ampel checks use one requirement/plan; separate platform checks use distinct
requirements under the same control and an assessment plan per requirement.

The consolidated Gemara policy imports both catalogs and includes their plans.
Do not assume recursive policy-import expansion or applicability-based execution
routing without checking the current host. A consolidated consumer selects one
complete Ampel pack, avoiding an assumption that multiple packs for one evaluator
will be merged automatically.

See `openspec/changes/ampel-security-hygiene/examples.md` for the required visuals
and configuration excerpts. They are design examples, not currently deployable
production configuration.

**Alternatives:** replacing `ampel-bp` breaks existing adoption; duplicating
controls across three catalogs fragments reporting; assuming two pack entries
are automatically combined relies on unverified host behavior.

## Risks / Trade-offs

- **False compliance from missing findings** → require provider-level negative
  fixtures; block readiness if the pinned mapper synthesizes an inappropriate pass.
- **Unobtainable GitHub token age or complete MFA scope** → retain the objective
  and document exact blocked combinations rather than substituting weak evidence.
- **Permissions exceed ordinary CI tokens** → fixtures need no live privileges;
  document restricted audit credentials without changing runtime permissions now.
- **Native API and self-managed version differences** → pin tested evidence
  contracts and keep null/missing semantics explicit per credential type.
- **Sensitive identities in evidence** → use synthetic fixtures and document
  restricted storage; leave public summary redesign to consumption follow-up.
- **Union pack drift or filename collisions** → verify exact bytes/IDs and
  preserve domain namespaces during assembly.
- **Generic workflow regression** → keep existing inputs and add tests for both
  generic and selected-Ampel paths; do not modify `sync-config.yml` for rollout.
- **False expectations from examples** → mark artifact names, custom spec paths,
  scope correlation, and schema fragments as proposed or prerequisite-bound.
- **Existing main-spec structure blocks later archive** →
  `openspec/specs/complypack-publish/spec.md` currently uses
  `## ADDED Requirements` instead of the main-spec `## Requirements` section.
  Strict validation accepts this change but reports that archive cannot apply its
  publishing delta until the existing main spec is structurally repaired.
  Preserve all existing requirements in a separate mechanical maintenance step;
  this proposal does not silently rewrite the baseline.

## Migration Plan

1. Implement evidence contracts and fixtures before advertising check support.
2. Add validated policy files without changing branch-protection content.
3. Test standalone and union pack assembly locally and verify provider loading.
4. Add publication support while retaining the existing default pack identity.
5. Publish new artifacts only through a separately authorized release action.
6. Adopt stable IDs in `complytime-policies` in follow-up work.
7. Explore efficient consumption using the existing compliance workflows:
   collect organization/group facts once, correlate repository access, minimize
   credential scope, pin releases, and protect member-level reports.

Rollback consists of selecting the previous released pack and policy references.
No existing consumer configuration or registry release tag is overwritten.

## Follow-up Exploration Boundary

Do not implement these during the Ampel-content change:

- First verify multiple-policy and same-evaluator pack resolution behavior.
- Compare centralized scheduled audits with repository-local consumers.
- Separate organization/group evidence from branch-specific evidence.
- Determine how to supply custom collection specs without treating policy packs
  as automatically discovered collector bundles.
- Verify missing-evidence coverage and result aggregation before enabling gates.
- Decide whether member enrollment, group enforcement, and IdP assurance need
  additional distinct requirements.

## References

- Existing policy:
  https://github.com/complytime/complytime-policies/blob/main/governance/policies/ampel-branch-protection-policy.yaml
- Existing catalog:
  https://github.com/complytime/complytime-policies/blob/main/governance/catalogs/ampel-branch-protection-catalog.yaml
- Gemara schema:
  https://github.com/gemaraproj/gemara/blob/v1.2.0/controlcatalog.cue
- Gemara policy schema:
  https://github.com/gemaraproj/gemara/blob/v1.2.0/policy.cue
- Pinned provider matching:
  https://github.com/complytime/complytime-providers/blob/v0.3.0/cmd/ampel-provider/convert/convert.go
- Pinned provider result mapping:
  https://github.com/complytime/complytime-providers/blob/v0.3.0/cmd/ampel-provider/results/results.go
- GitHub PAT inventory:
  https://docs.github.com/en/rest/orgs/personal-access-tokens
- GitHub deploy keys:
  https://docs.github.com/en/rest/deploy-keys/deploy-keys
- GitHub MFA visibility:
  https://docs.github.com/en/rest/orgs/members#list-organization-members
- GitLab access tokens:
  https://docs.gitlab.com/api/project_access_tokens/
- GitLab deploy tokens:
  https://docs.gitlab.com/api/deploy_tokens/
- GitLab group MFA visibility:
  https://docs.gitlab.com/api/group_members/
