# Visual Examples and Adoption Preview

These examples explain the proposed content and the later Gemara adoption.
They are not deployment instructions. New OCI names, `v1.0.0` tags, and custom
collection paths are illustrative and are not asserted to exist. YAML fragments
are explicitly labeled; complete-shaped examples still require schema validation
against the pinned consumer before adoption.

## 1. Catalogs, Policies, and Implementations

```text
Gemara catalogs                    Gemara policy entry points
---------------                    --------------------------
Branch protection ----------------> ampel-bp (existing)
         |
         +--------------+
                        +---------> repository-security (new consolidated)
         +--------------+
         |
Security hygiene -----------------> security-hygiene (new standalone)
         |
         +--> Credential lifecycle controls
         +--> Credential access controls
         +--> Member authentication controls
         `--> Pipeline security controls
```

Each policy imports its applicable catalog(s) and declares its assessment plans.
The consolidated policy includes both sets of plans. Recursive expansion of
policy imports is not assumed.

```text
One control: member-mfa
|
+-- Requirement: require-member-mfa-github
|   `-- Assessment plan --> Ampel policy ID: require-member-mfa-github
|
`-- Requirement: require-member-mfa-gitlab
    `-- Assessment plan --> Ampel policy ID: require-member-mfa-gitlab

Equivalent deploy-key condition:
One control --> One shared requirement --> One shared Ampel policy
                                           require-read-only-deploy-keys
```

Both MFA implementations reference the same control; their unique policy IDs
match their respective Gemara requirement IDs. Applicability labels express
intent; they do not automatically select collection specs or route execution.

## 2. Source Layout and Published Content

The following policy files now exist and pass offline behavioral tests.
The hygiene and union artifacts remain unreleased; native collection and
consumption prerequisites are documented separately in
[docs/AMPEL_POLICY_INPUTS.md](../../../docs/AMPEL_POLICY_INPUTS.md).

```text
compliance/ampel/
|-- branch-protection/
|   |-- block-force-push.json
|   |-- minimum-approvals.json
|   |-- prevent-admin-bypass.json
|   |-- require-code-owner-review.json
|   `-- require-pull-request.json
`-- security-hygiene/
    |-- require-token-max-age.json
    |-- restrict-inactive-tokens.json
    |-- require-token-expiration.json
    |-- require-read-only-deploy-keys.json
    |-- require-deploy-key-max-age.json
    |-- restrict-inactive-deploy-keys.json
    |-- require-member-mfa-github.json
    |-- require-member-mfa-gitlab.json
    |-- restrict-workflow-token-permissions-github.json
    `-- restrict-ci-job-token-access-gitlab.json
```

```text
branch-protection/ ------> complypack-ampel-branch-protection
         |
         +-----------+
                     +--> complypack-ampel-repository-security
         +-----------+
         |
security-hygiene/ -------> complypack-ampel-security-hygiene

Consolidated staging (generated, not checked-in copies):
  branch-protection/*.json
  security-hygiene/*.json
```

| Choice | Gemara policy ID | Ampel pack image |
| --- | --- | --- |
| Branch protection only | `ampel-bp` | `quay.io/complytime/complypack-ampel-branch-protection` |
| Hygiene only | `security-hygiene` | `quay.io/complytime/complypack-ampel-security-hygiene` |
| Both | `repository-security` | `quay.io/complytime/complypack-ampel-repository-security` |

The existing branch-protection policy image keeps its current
`policies-ampel-branch-protection` name. The two new policy image names below are
proposals for the later `complytime-policies` change.

## 3. Gemara Catalog Example

This complete-shaped catalog example uses the existing Gemara 1.2.0 structure.
It belongs to future catalog adoption, not this change's production content.
The two requirements share an objective, not an unconditional OR relationship:
every requirement applicable to the assessed target must be satisfied.

```yaml
title: Repository Security Hygiene Controls
metadata:
  id: repository-security-hygiene
  type: ControlCatalog
  gemara-version: "1.2.0"
  description: Security hygiene for repository access and automation
  author:
    id: complytime
    name: ComplyTime
    type: Software Assisted
  applicability-groups:
    - id: github-repos
      title: GitHub Repositories
      description: Repositories hosted on GitHub
    - id: gitlab-projects
      title: GitLab Projects
      description: Projects hosted on GitLab
groups:
  - id: member-authentication
    title: Member Authentication
    description: Authentication safeguards for human repository access
controls:
  - id: member-mfa
    title: Require MFA for Repository Members
    objective: Human accounts with granted repository access have MFA enabled
    group: member-authentication
    state: Active
    assessment-requirements:
      - id: require-member-mfa-github
        text: Human accounts with granted GitHub repository access MUST have MFA enabled
        applicability:
          - github-repos
        state: Active
      - id: require-member-mfa-gitlab
        text: Human accounts with granted GitLab project access MUST have MFA enabled
        applicability:
          - gitlab-projects
        state: Active
```

Matching Ampel metadata fragment for either implementation:

```json
{
  "framework": "repository-security-hygiene",
  "class": "member-authentication",
  "id": "member-mfa"
}
```

This is a `meta.controls[]` entry, not a complete granular policy.

## 4. Standalone Gemara Policy Example

This complete-shaped policy illustrates assessment plans for the two catalog
requirements above. The catalog path is a proposed sibling artifact in the later
policy repository change.

```yaml
title: Repository Security Hygiene Policy
metadata:
  id: security-hygiene
  type: Policy
  gemara-version: "1.2.0"
  description: Automated repository security-hygiene assessment
  author:
    id: complytime
    name: ComplyTime
    type: Software Assisted
  mapping-references:
    - id: repository-security-hygiene
      title: Repository Security Hygiene Controls
      version: 1.0.0
      description: Repository identity and automation safeguards
      url: file://../catalogs/repository-security-hygiene-catalog.yaml
contacts:
  responsible:
    - name: Repository Administrator
  accountable:
    - name: Security Team
scope:
  in:
    technologies:
      - GitHub
      - GitLab
imports:
  catalogs:
    - reference-id: repository-security-hygiene
adherence:
  evaluation-methods:
    - id: ampel-automated-evaluation
      type: Behavioral
      mode: Automated
      description: Evaluate repository evidence with Ampel
      executor:
        id: ampel
        name: AMPEL
        type: Software
  assessment-plans:
    - id: assess-member-mfa-github
      requirement-id: require-member-mfa-github
      frequency: daily
      evaluation-methods:
        - id: ampel-automated-evaluation
          type: Behavioral
          mode: Automated
      evidence-requirements: >
        Complete granted-access membership and authorized MFA status,
        including inherited access and outside collaborators.
    - id: assess-member-mfa-gitlab
      requirement-id: require-member-mfa-gitlab
      frequency: daily
      evaluation-methods:
        - id: ampel-automated-evaluation
          type: Behavioral
          mode: Automated
      evidence-requirements: >
        Complete granted-access membership and authorized MFA status,
        including project-direct, inherited, and invited-group access.
```

`frequency: daily` expresses the assessment cadence; execution still needs a
scheduler. The full hygiene policy would also include assessment plans for the
other released hygiene requirements.

## 5. Consolidated Gemara Policy Fragment

The consolidated policy has its own identity and mapping references for both
catalogs. This excerpt shows only catalog imports and two representative plans;
it is not a complete policy or the complete required plan inventory.

```yaml
imports:
  catalogs:
    - reference-id: repo-branch-protection
    - reference-id: repository-security-hygiene
adherence:
  assessment-plans:
    - id: assess-require-pull-request
      requirement-id: require-pull-request
      frequency: daily
      evaluation-methods:
        - id: ampel-automated-evaluation
          type: Behavioral
          mode: Automated
    - id: assess-member-mfa-github
      requirement-id: require-member-mfa-github
      frequency: daily
      evaluation-methods:
        - id: ampel-automated-evaluation
          type: Behavioral
          mode: Automated
```

The full policy declares the Ampel evaluation method, contacts, scope, metadata,
both mapping references, all branch-protection plans, and all hygiene plans.
Shared definitions can be reused by repository tooling, but no new Gemara YAML
inheritance feature is assumed.

## 6. Three Configuration Choices

The next three YAML blocks are alternative top-level **fragments** for
`complytime.yaml`; append the relevant targets to the selected choice.
Do not combine the choices merely to request consolidated coverage. Keeping one
complete pack avoids relying on unverified same-evaluator pack merging.

### Branch Protection Only

The IDs and image names already exist; the version is illustrative.

```yaml
policies:
  - id: ampel-bp
    url: quay.io/complytime/policies-ampel-branch-protection:v1.0.0
complypacks:
  - id: ampel-bp-pack
    url: quay.io/complytime/complypack-ampel-branch-protection:v1.0.0
```

### Security Hygiene Only

Both registry artifacts are proposed.

```yaml
policies:
  - id: security-hygiene
    url: quay.io/complytime/policies-repository-security-hygiene:v1.0.0
complypacks:
  - id: ampel-security-hygiene
    url: quay.io/complytime/complypack-ampel-security-hygiene:v1.0.0
```

### Consolidated Repository Security

Both registry artifacts are proposed.

```yaml
policies:
  - id: repository-security
    url: quay.io/complytime/policies-repository-security:v1.0.0
complypacks:
  - id: ampel-repository-security
    url: quay.io/complytime/complypack-ampel-repository-security:v1.0.0
```

## 7. Mixed-Platform Configuration Preview

This complete-shaped configuration uses existing top-level configuration keys and
documented provider target variables. It is **not runnable as supplied**:

- New policy and pack releases must exist first.
- The execution environment must install the custom specs shown under
  `/opt/complytime/specs/`; these are proposed absolute paths.
- Each listed spec must produce a separately evaluable predicate for the matching
  policy. There is no implicit joining of snapshots.
- Organization/group evidence and repository membership correlation need their
  verified collection contract. Merely listing these paths does not provide it.
- MFA specs must cover all required identities, not only parent-group members.
- Credentials must have documented audit visibility; an ordinary repository CI
  token must not be assumed sufficient.
- The preview omits blocked checks rather than inventing nonexistent built-ins.
  A production configuration must cover every requirement selected by its policy.

```yaml
policies:
  - id: repository-security
    url: quay.io/complytime/policies-repository-security:v1.0.0

complypacks:
  - id: ampel-repository-security
    url: quay.io/complytime/complypack-ampel-repository-security:v1.0.0

targets:
  - id: github-org-infra
    policies:
      - repository-security
    variables:
      url: https://github.com/complytime/org-infra
      platform: github
      branches: main
      access_token: ${GITHUB_AUDIT_TOKEN}
      specs: >-
        builtin:github/branch-rules.yaml,
        /opt/complytime/specs/github/deploy-keys.yaml,
        /opt/complytime/specs/github/fine-grained-tokens.yaml,
        /opt/complytime/specs/github/member-mfa.yaml

  - id: gitlab-example-project
    policies:
      - repository-security
    variables:
      url: https://gitlab.com/example-group/example-project
      platform: gitlab
      branches: main
      access_token: ${GITLAB_AUDIT_TOKEN}
      specs: >-
        /opt/complytime/specs/gitlab/branch-protection.yaml,
        /opt/complytime/specs/gitlab/project-approvals.yaml,
        /opt/complytime/specs/gitlab/deploy-keys.yaml,
        /opt/complytime/specs/gitlab/project-access-tokens.yaml,
        /opt/complytime/specs/gitlab/member-mfa.yaml
```

For a self-managed deployment, the repository URL uses the actual host and the
explicit `platform` value remains necessary. Collection must separately configure
the API host through the supported collector mechanism; a platform hint alone
does not prove correct host routing.

Tokens are environment references, not secrets committed in the configuration.
No new `profile`, automatic `platform-specs`, threshold, or organization-target
fields are introduced by these examples.

## 8. Publication Preview

```text
Main policy change
       |
       +--> affected standalone pack(s)
       `--> consolidated pack
                    |
          behavioral validation
                    |
          assemble canonical files
                    |
             pack onto GHCR
                    |
          provenance + SBOM + signing

Explicit release promotion
       |
       +--> select pack or all packs
       +--> rebuild from selected source revision
       +--> publish + attest + sign on GHCR
       +--> verify source identity
       `--> copy to matching Quay repository
            (do not overwrite existing release tags)
```

This preserves the current rebuild model: a release rebuild need not be
byte-identical to a prior development artifact. Within a build, the union pack
must contain exactly the source policy bytes of its two domains.

## 9. Result Interpretation

These are conceptual outcomes, not additional Gemara enum values:

| Synthetic example | Interpretation |
| --- | --- |
| Token issued 91 days ago | Age violation; replace, migrate, and revoke old token |
| Token issued exactly 90 days ago | Age condition satisfied |
| Credential last used 31 days ago | Inactivity violation; review need before revocation |
| Only secret `updated_at` is known | Token age cannot be established |
| Complete deploy-key inventory is empty | No applicable keys; not a collector failure |
| External human `example-contributor` lacks MFA | MFA violation |
| First page has MFA enabled but inventory is incomplete | Cannot claim all members have MFA |
| GitHub-specific policy receives GitLab-only evidence | Unrelated implementation; no GitHub compliance claim |
| Required predicate absent but mapper returns pass | Release-blocking integration defect |

Public reports should give aggregate counts and restricted evidence references,
not publish the identities of members lacking MFA. Report handling is a
consumption follow-up; this change documents the requirement without changing
the current public summary workflow.

## 10. Adoption Sequence

```text
This change: org-infra
  contracts -> fixtures -> granular policies -> pack validation/publication support
                                      |
Follow-up: complytime-policies         v
  adopt stable IDs -> two catalogs -> three policy entry points
                                      |
Follow-up: consumption exploration     v
  ci_compliance.yml + reusable_compliance.yml as baseline
  -> shared inventory collection, access correlation, permissions, privacy
```

Current workflow references:

- `.github/workflows/ci_compliance.yml`
- `.github/workflows/reusable_compliance.yml`
- `.github/workflows/ci_publish_complypack.yml`
- `.github/workflows/reusable_publish_complypack.yml`
- `.github/workflows/reusable_sign_and_verify.yml`
- `.github/workflows/reusable_publish_quay.yml`
