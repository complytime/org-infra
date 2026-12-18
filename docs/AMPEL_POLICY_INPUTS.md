# Ampel hygiene policy inputs

Use these contracts to supply evidence to the ten granular policies in
[compliance/ampel/security-hygiene/](../compliance/ampel/security-hygiene/).
The policies evaluate facts with Ampel; they do not collect those facts.
The versioned identifiers below are local contract identifiers, not hosted
endpoints, native API responses, or built-in Snappy specifications.

## Select a policy and its predicate

Prefix every suffix below with
`https://github.com/complytime/org-infra/attestations/`.
Replace `<platform>` with `github` or `gitlab` only for the shared checks.

| Canonical policy | Predicate suffix | Condition |
| --- | --- | --- |
| [compliance/ampel/security-hygiene/require-token-max-age.json](../compliance/ampel/security-hygiene/require-token-max-age.json) | `<platform>/token-lifecycle/v1` | Issuance age at most 90 elapsed days |
| [compliance/ampel/security-hygiene/restrict-inactive-tokens.json](../compliance/ampel/security-hygiene/restrict-inactive-tokens.json) | `<platform>/token-lifecycle/v1` | Use within 30 days, or confirmed never-used within issuance grace |
| [compliance/ampel/security-hygiene/require-token-expiration.json](../compliance/ampel/security-hygiene/require-token-expiration.json) | `<platform>/token-lifecycle/v1` | Finite future expiry |
| [compliance/ampel/security-hygiene/require-read-only-deploy-keys.json](../compliance/ampel/security-hygiene/require-read-only-deploy-keys.json) | `<platform>/deploy-keys/v1` | Enabled keys grant no write access |
| [compliance/ampel/security-hygiene/require-deploy-key-max-age.json](../compliance/ampel/security-hygiene/require-deploy-key-max-age.json) | `<platform>/deploy-key-lifecycle/v1` | Registration age at most 90 elapsed days |
| [compliance/ampel/security-hygiene/restrict-inactive-deploy-keys.json](../compliance/ampel/security-hygiene/restrict-inactive-deploy-keys.json) | `<platform>/deploy-key-lifecycle/v1` | Use within 30 days, or confirmed never-used within registration grace |
| [compliance/ampel/security-hygiene/require-member-mfa-github.json](../compliance/ampel/security-hygiene/require-member-mfa-github.json) | `github/member-mfa/v1` | Every granted-access human has MFA enrollment |
| [compliance/ampel/security-hygiene/require-member-mfa-gitlab.json](../compliance/ampel/security-hygiene/require-member-mfa-gitlab.json) | `gitlab/member-mfa/v1` | Every granted-access human has MFA enrollment |
| [compliance/ampel/security-hygiene/restrict-workflow-token-permissions-github.json](../compliance/ampel/security-hygiene/restrict-workflow-token-permissions-github.json) | `github/workflow-token-permissions/v1` | All resolved job permissions satisfy the fixed read-only baseline |
| [compliance/ampel/security-hygiene/restrict-ci-job-token-access-gitlab.json](../compliance/ampel/security-hygiene/restrict-ci-job-token-access-gitlab.json) | `gitlab/ci-job-token-access/v1` | Effective grants and scopes fit an authorized baseline |

All ten canonical files have real-Ampel positive and negative tests.
GitHub and GitLab facts are independently exercised for shared checks.
These are offline-validated policies, not a claim of native collection support
for every platform, credential class, or hosted/self-managed offering.

## Common envelope and trust boundary

Supply exactly one matching predicate per policy evaluation, wrapped in an
in-toto statement with the audited target as its subject. Its body includes:

```json
{
  "collection": {
    "quality": "complete",
    "http_status": 200,
    "pagination_complete": true
  },
  "values": []
}
```

`http_status` is numeric; completeness flags are booleans. A collector joining
multiple sources may assert `200` only when every required source succeeded.
The policy rejects received denied, redacted, stale, truncated, malformed,
incompletely paginated, or missing inventories. It accepts complete-empty
inventories. Multiple matching snapshots fail instead of silently joining scopes.
An unrelated predicate **skips**, never proves compliance; the later orchestrator
must enforce a finding for every applicable requirement.

Collection metadata, normalized facts, identity classifications, and baseline
authority are assertions by a trusted evidence producer. Before consumption,
verify the producer, signature, subject/target binding, source authorization,
freshness, all pages, and completeness of the audited population. These policies
cannot discover omitted objects, authenticate their own input, prove an asserted
completeness flag, or decide whether a baseline signer is authorized.

Do not convert a missing native field into a healthy default. Preserve source
responses and transformation provenance in restricted evidence storage. The
existing native-field deploy-key access contract remains documented in
[docs/AMPEL_SECURITY_HYGIENE.md](AMPEL_SECURITY_HYGIENE.md).
The other contracts deliberately define mapped facts for later producers;
they do not pretend that those joins or fields already exist in Snappy.

## Token and deploy-key lifecycle

Add `evaluation_time` as a valid RFC 3339 UTC instant ending in `Z`. Ampel reads
that explicit input, not wall time or an assumed provider parameter. Each active
token record has boolean `active` and `revoked`; `active: true, revoked: true`
is inconsistent and fails. Each deploy-key lifecycle record has boolean
`enabled`, meaning an established enabled target association on either platform.
Do not fabricate disabled GitLab associations from a missing inventory.

For example, the following token facts satisfy all three token checks:

```json
{
  "collection": {
    "quality": "complete",
    "http_status": 200,
    "pagination_complete": true
  },
  "evaluation_time": "2026-12-17T00:00:00Z",
  "values": [
    {
      "id": "synthetic-token",
      "active": true,
      "revoked": false,
      "created_at": "2026-12-01T00:00:00Z",
      "created_at_source": "issuer",
      "usage_state": "known",
      "last_used_at": "2026-12-16T00:00:00Z",
      "expires_at": "2027-01-01T00:00:00Z",
      "expires_at_source": "issuer"
    }
  ]
}
```

| Check | Required active-record facts |
| --- | --- |
| Token age | `created_at`, `created_at_source: issuer` |
| Key age | `created_at`, `created_at_source: registration` |
| Known use | `usage_state: known`, authoritative `last_used_at` |
| Never-used token | `usage_state: never-used`, missing/null `last_used_at`, issuance time and `created_at_source: issuer` |
| Never-used key | `usage_state: never-used`, missing/null `last_used_at`, registration time and `created_at_source: registration` |
| Token expiry | `expires_at`, `expires_at_source: issuer` |

The 90-day and 30-day limits use elapsed 24-hour days, not calendar dates.
Equality passes; one second beyond fails. Never-used grace is 30 days.
Null last use does not establish never-used status. Unknown usage fails.
Disabled/revoked records require their explicit state but do not need lifecycle
fields. Missing applicability state does not mean inactive.

For active records, supplied creation/use timestamps cannot be in the future,
use cannot precede creation, and supplied token expiry must be after evaluation.
Those consistency conditions apply independently of the selected threshold check.
Null or absent expiration cannot pass the expiration check; date-only strings
cannot pass as instants. A producer must resolve date-only expiration using the
issuer's documented boundary and retain that derivation. Malformed calendar
timestamps that reach CEL `timestamp()` cause an evaluator error, not a pass or
skip. Consumers must reject operational errors; tests assert that behavior.

An `issuer` or `registration` source label specifies the required fact semantics;
it does not itself prove provenance. GitHub PAT access-grant timestamps and secret
`updated_at` do not establish issuance. GitLab token native lifecycle fields may
be retained where their documented semantics apply, but date-only expiry and
null-use semantics still require explicit handling. Where an API lacks issuance,
last use, or never-used evidence, an authorized issuer/audit source is necessary.
If that fact cannot be obtained, the corresponding combination remains unusable
for consumption, even though the policy works against the defined contract.

## Member MFA

Add `collection.access_sources` with boolean `true` for every required source:

- GitHub: `direct`, `inherited` (including teams), `outside_collaborators`.
- GitLab: `direct`, `inherited`, `invited_groups`.

`values` contains the complete correlated granted-access identity inventory.
Each record has `identity_type: human`, `bot`, or `application`, based on
authoritative classification. Humans require boolean `mfa_enabled: true` for
GitHub or boolean `two_factor_enabled: true` for GitLab. GitHub `mfa_enabled`
is a mapped enrollment fact, not a claim that a repository-members API returns
that field. GitLab retains the account API field after authorized correlation.

Explicit bots/applications are excluded from human enrollment evaluation.
A human called `service-bot` is still human. Unknown types, redacted enrollment,
enforcement-only evidence, grace periods, and SSO alone cannot pass.
Organization/parent-group members alone do not establish complete granted access.
These contracts require correlated facts; no new identity collector is included.

## GitHub workflow-token permissions

Add `collection.coverage` with boolean `true` for `defaults`, `workflows`,
`jobs`, and `reusable_workflows`. `values` contains every effective workflow/job
permission map after resolving defaults, inheritance, overrides, and reusable
workflows. Each record requires nonempty string `workflow` and `job` identities
and a `permissions` map of resource names to permission levels.

The fixed **read-only-v1** baseline permits only `none` or `read`;
`id-token` permits only `none`. An empty resolved map means no granted scopes.
Raw omitted permissions before default resolution are not an empty effective
map. Any write/admin grant or OIDC issuance fails, including a single elevated
job among otherwise read-only jobs. This deliberately conservative policy is
not an organizational approval of write-capable workflows; those need a
separate reviewed baseline/policy. It does not assess PATs, supplied secrets,
cloud trust, or the safety of workflow execution.

## GitLab job-token access

Add boolean `collection.effective_scope_complete: true`. Supply `values` as
an object, not an array, containing:

- Boolean `enabled: true`, retaining inbound restriction semantics.
- `projects`: objects with numeric `target_project_id`.
- `groups`: objects with numeric `id`.
- `effective_permissions`: strings identifying the union of effective scopes
  across all grants.

The producer must account for inherited, public/internal-resource, and other
bypass access when deriving effective grants/scopes. A raw allowlist endpoint
without that correlation cannot assert complete effective scope.
Numeric IDs must be positive integral values; strings are not numeric IDs.

Supply a separate `baseline` object containing a nonempty `reference`, numeric
approved `projects` and `groups` lists, and approved `permissions` strings.
The evaluator requires every effective grant/scope to be a subset of that
baseline, with inbound restrictions enabled. Empty grant lists are valid;
unknown or uncollected grants are not equivalent to empty lists.

**Authorize the baseline independently of observed settings.** Its reference is
an audit identifier, not an authorization check. The future consumer must bind
it to the target and verify its approval/provenance before evaluation. Deriving
approved lists from the same observed configuration would make this check
meaningless. Tests use an explicitly synthetic authorization baseline, not a
claim that those projects/groups are approved anywhere.

## Validation and later consumption

Run `PATH="$PWD/.venv/bin:$PATH" make test-ampel` after `make install-ampel`.
The checked-in fixtures and boundary tests are
[tests/fixtures/ampel-security-hygiene/granular-contracts.yaml](../tests/fixtures/ampel-security-hygiene/granular-contracts.yaml),
[tests/test_ampel_granular_policies.py](../tests/test_ampel_granular_policies.py),
and [tests/test_ampel_security_hygiene.py](../tests/test_ampel_security_hygiene.py).
Tests read canonical JSON, execute the pinned Ampel binary, and check each
policy's positive/negative result through the pinned host/provider.

Publication remains disabled for hygiene and consolidated packs.
Native producers, approved baselines, authentication, fresh target-bound
evidence, and provider required-evidence handling remain later consumption work.
See [docs/AMPEL_SECURITY_HYGIENE.md](AMPEL_SECURITY_HYGIENE.md) for those limits.
