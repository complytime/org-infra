# Managed Gaze release updates

Branch: `170-renovate-gaze`
Issue: <https://github.com/complytime/org-infra/issues/170>

## Scope and assumptions

Extend the existing Renovate runner rather than add another bot.
This PR implements the infrastructure in org-infra. Consumer
Makefile adoption requires separate reviewed changes in those
repositories; it is not an atomic cross-repository rollout.

## User scenarios

### Maintainer reviews a Gaze upgrade

Given a pinned stable Gaze release,
when a newer published stable release becomes available,
then Renovate proposes a reviewable Gaze-only update and CI checks
the production workflow's selected release.

### Developer adopts the managed Makefile convention

Given a consumer repository using the existing Renovate App,
when its root Makefile pins `GAZE_VERSION`,
then Renovate discovers that release without managing unrelated
Go modules or GitHub Actions.

Given an arbitrary Gaze binary on PATH,
when a consumer adopts the documented isolated installation,
then the Make targets use the selected release instead of that binary.

## Functional requirements

- FR-001: The CRAP workflow MUST default to a stable release,
  retaining its explicit `gaze-version` override.
- FR-002: Renovate MUST manage only the production CRAP workflow
  default and stable root Makefile `GAZE_VERSION` assignments.
- FR-003: Gaze updates MUST use published GitHub releases, exclude
  prereleases, remain separate from compliance source updates, and
  require review without automerge.
- FR-004: Existing Go patch-only and dependency ownership rules
  MUST remain unchanged. Downstream tokens MUST NOT gain workflow
  write permission.
- FR-005: Tests MUST cover extraction, replacement, invalid and
  unrelated inputs, configuration inheritance, and installation
  and JSON/baseline compatibility using the production pin.
- FR-006: Documentation MUST describe version bootstrap, isolated
  local installation, compatibility review, dry-run verification,
  staggered consumer adoption, and rollback.
- FR-007: Existing thresholds and baseline enforcement MUST NOT
  change. Compatibility checks MUST NOT regenerate real baselines.

## Success criteria

- Automated tests discover exactly the intended dependency and
  preserve surrounding content on replacement.
- CI builds the production-selected Gaze release and exercises
  `report`, `crap`, and baseline comparison in a temporary module.
- Consumers can adopt documented version-isolated commands without
  requiring a new bot, secret, or permission.
- Missing pins, malformed reports, and incompatible releases fail
  validation rather than silently reporting compatibility.

## Limitations

The org-infra PR does not modify consumer Makefiles, guarantee
matching versions across independently merged PRs, or certify an
authenticated Renovate rollout before a maintainer runs it.
