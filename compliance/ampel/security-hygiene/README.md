# Granular Ampel security-hygiene policies

This directory contains ten working, offline-tested policy JSON files.
Select individual policies by their semantic IDs; no registry release or
downstream consumption is required to evaluate them with Ampel.

| Policy file | Safeguard |
| --- | --- |
| [compliance/ampel/security-hygiene/require-token-max-age.json](require-token-max-age.json) | Token issuance age at most 90 days |
| [compliance/ampel/security-hygiene/restrict-inactive-tokens.json](restrict-inactive-tokens.json) | Token use or confirmed never-used grace within 30 days |
| [compliance/ampel/security-hygiene/require-token-expiration.json](require-token-expiration.json) | Finite future token expiration |
| [compliance/ampel/security-hygiene/require-read-only-deploy-keys.json](require-read-only-deploy-keys.json) | No enabled write-capable deploy keys |
| [compliance/ampel/security-hygiene/require-deploy-key-max-age.json](require-deploy-key-max-age.json) | Deploy-key registration age at most 90 days |
| [compliance/ampel/security-hygiene/restrict-inactive-deploy-keys.json](restrict-inactive-deploy-keys.json) | Deploy-key use or confirmed never-used grace within 30 days |
| [compliance/ampel/security-hygiene/require-member-mfa-github.json](require-member-mfa-github.json) | GitHub granted-access human MFA enrollment |
| [compliance/ampel/security-hygiene/require-member-mfa-gitlab.json](require-member-mfa-gitlab.json) | GitLab granted-access human MFA enrollment |
| [compliance/ampel/security-hygiene/restrict-workflow-token-permissions-github.json](restrict-workflow-token-permissions-github.json) | Resolved GitHub job tokens are read-only |
| [compliance/ampel/security-hygiene/restrict-ci-job-token-access-gitlab.json](restrict-ci-job-token-access-gitlab.json) | Effective GitLab grants/scopes fit an authorized baseline |

Each file evaluates a documented local v1 evidence contract; it does not fetch
APIs or supply a collector. Shared files support both platform identifiers.
MFA and pipeline checks have explicit platform suffixes.

See [docs/AMPEL_POLICY_INPUTS.md](../../../docs/AMPEL_POLICY_INPUTS.md)
for exact fields, trust requirements, thresholds, and runnable test commands.
See [docs/AMPEL_SECURITY_HYGIENE.md](../../../docs/AMPEL_SECURITY_HYGIENE.md)
for later collection/provider prerequisites and the disabled publication boundary.
