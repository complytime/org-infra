# Ampel Security Hygiene

## Why

The existing Ampel content checks branch protection but does not assess credential
lifecycle, member MFA, or pipeline credential access. GitHub and GitLab need the
same security objectives, with honest evidence coverage and an intuitive choice
between standalone and consolidated policy content.

## What Changes

- Acceptance is offline policy correctness and documented future-use contracts,
  not release or production consumption. Deliver all ten actual granular JSON
  policies, execute each with real Ampel, and track deployment prerequisites
  separately. A documented local fact contract can precede its collector.
- Add security-hygiene granular policies for GitHub and GitLab, sharing one policy
  where the verifiable conditions are equivalent and using explicit platform
  suffixes where separate implementations are necessary.
- Cover token age over 90 days, inactivity over 30 days, expiration, deploy-key
  access and lifecycle, member MFA, and platform-specific pipeline credentials.
- Define required evidence, applicability, permissions, boundary behavior, and
  unsupported cases before advertising a check as consumable.
- Add behavioral fixtures and release gates that detect missing evidence,
  incomplete inventories, and cross-platform result confusion.
- Preserve the existing branch-protection complypack and add security-hygiene and
  consolidated repository-security publication choices.
- Include visual architecture, directory, Gemara, configuration, packaging, and
  assessment examples in the specification documentation.
- Describe later Gemara adoption and consumption exploration without implementing
  them in this change.

## Capabilities

### New Capabilities

- `security-hygiene-policies`: Cross-platform credential, member-authentication,
  and pipeline-access checks with explicit evidence contracts and behavioral
  validation.

### Modified Capabilities

- `complypack-publish`: Publish standalone security-hygiene and consolidated
  repository-security content while preserving branch-protection compatibility.

## Non-goals

- Editing catalogs, policies, or release workflows in `complytime-policies`.
- Changing Gemara schemas, ComplyTime APIs, or the provider implementation.
- Redesigning or expanding `ci_compliance.yml` or `reusable_compliance.yml` now.
- Implementing new collection services, identity-provider integrations, workflow
  security scanners, or automatic platform/profile routing.
- Automatically rotating/revoking credentials, removing members, or modifying
  repository security settings.
- Publishing registry artifacts, provisioning registry repositories, creating
  releases, or changing organization-wide permissions as part of spec creation.
- Claiming complete repository MFA or credential coverage from partial evidence.

## Impact

- Primary content: `compliance/ampel/security-hygiene/`; existing
  `compliance/ampel/branch-protection/` remains authoritative and unchanged.
- Supporting work: policy tests, packaging tests, Makefile gates, security-hygiene
  documentation, and the existing complypack publication workflow chain.
- Distribution: prepare two new artifact identities alongside the existing pack;
  future authorized releases use GHCR and explicit Quay promotion. Both new
  identities remain publication-disabled in this change.
- No downstream sync rollout is included. Check `sync-config.yml` before changing
  workflow/configuration files during implementation.
- Follow-up repositories: `complytime-policies` adopts stable requirement IDs;
  `complytime-providers` changes require a separate proposal if evidence or
  orchestration capabilities prove insufficient.
- No upstream issue was supplied for this change.
