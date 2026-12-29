# Update reusable workflow source dependencies

Renovate proposes release updates for the `complyctl` and
`complytime-providers` source checkouts in `reusable_compliance.yml`.
Maintainers review and test the release pair before merging, keeping compliance
checks on explicit releases rather than a moving branch.

The same runner proposes Gaze release updates for CRAP analysis and for
consumer Makefiles that adopt a stable `GAZE_VERSION` pin. Gaze updates have
their own PR group; they do not join the CLI/provider release pair.

## Dependency ownership

- **GitHub Actions `uses:` refs:** Dependabot (`.github/dependabot.yml`).
- **Downstream Go module dependencies:** Dependabot (generated from
  `sync-config.yml`).
- **Downstream Go toolchain patches:** Renovate (`go-toolchain-patches.json`).
- **Compliance source checkout releases:** Renovate (`renovate.json`).
- **Gaze workflow default:** Renovate (`renovate.json` and
  `gaze-releases.json`).
- **Adopted root Makefile Gaze pins:** Renovate (`gaze-releases.json`).

Dependabot's GitHub Actions ecosystem does not manage arbitrary
`actions/checkout` inputs. Renovate uses a custom regex manager limited to
`.github/workflows/reusable_compliance.yml` and the two source repositories.
The `github-releases` datasource selects published releases, not arbitrary
tags. Prereleases are excluded. Major, minor, and patch releases require
maintainer review; automerge is disabled.

The global configuration loads the Go patch-only preset, then the Gaze preset.
The latter enables `gomod` and `custom.regex`, preserving the former's rules
that disable module dependencies and non-patch Go updates. The repository-local
`renovate.json` restricts org-infra to `custom.regex`.
Neither preset enables Renovate's GitHub Actions
manager or changes dependency ownership in other repositories. Available CLI
and provider updates share one PR so CI tests the proposed pair together;
a release of only one repository can still produce a PR.

## Enable the updater

An organization administrator must complete these steps before the first
normal run:

1. Install the existing `complytime-renovate` GitHub App on `complytime/org-infra`,
   in addition to its existing Go repository installations.
2. Grant the App **Contents: read and write**, **Pull requests: read and write**,
   and **Workflows: read and write** repository permissions. Approve the updated
   installation permissions.
3. Keep `RENOVATE_APP_CLIENT_ID` and `RENOVATE_APP_PRIVATE_KEY` available to
   org-infra's Renovate workflow. Do not add credentials to configuration files.
4. Run Renovate in dry-run mode from the merged configuration:

   ```bash
   gh workflow run ci_renovate.yml --repo complytime/org-infra -f dry_run=full
   ```

5. Inspect the `workflow-sources` matrix job and its
   `renovate-report-workflow-sources` artifact. Confirm that only the two source
   refs and production Gaze default are managed, with no branches or PRs created.
6. After reviewing the dry run, allow the daily schedule or start a normal run:

   ```bash
   gh workflow run ci_renovate.yml --repo complytime/org-infra -f dry_run=none
   ```

The runner uses separate installation tokens. Only `workflow-sources` requests
workflow-write permission, and that token is restricted to `org-infra`.
The `go-toolchains` job retains contents/PR permissions without workflow-write,
and excludes org-infra from autodiscovery. Its artifact is
`renovate-report-go-toolchains`. The jobs run independently, so an installation
problem in one does not skip the other.

GitHub requires workflow-write permission to edit files under
`.github/workflows/`; `GITHUB_TOKEN` job permissions are not a substitute for
this App permission. App-authenticated PRs also trigger normal PR CI.

## Review a release update

1. Read the release notes for both proposed versions. Check CLI command
   changes, provider protocol compatibility, minimum Go versions, and changed
   build targets.
2. Review the diff. A source-release update should change the checkout
   `ref:` values, not action SHAs, repository names, or unrelated files.
3. Require the **Test Workflow Dependencies** checks to pass. They validate
   the Renovate configuration, exercise extraction and workflow contracts,
   build the exact source refs from the production workflow with the higher
   required Go version, and check that the real CLI discovers a healthy Ampel
   provider through its RPC handshake.
4. If the release changes generation or scanning behavior, validate the full
   compliance workflow on the PR branch before merging:

   ```bash
   gh workflow run ci_compliance.yml --repo complytime/org-infra \
     --ref renovate/compliance-source-releases
   ```

   Use the actual PR branch if Renovate selects a different name. This manual
   run uses the workflow's existing token and policy configuration; review
   the evaluation logs and operational errors, not only the overall result.
5. Obtain the required maintainer reviews and merge. Check the next scheduled
   compliance run. Consumers pinned to an org-infra commit or release need
   their reference updated separately; they do not automatically adopt `main`.

The PR smoke check has read-only permissions, no application secrets, and no
branch-protection scan. A healthy provider handshake is **not** proof that the
full get/generate/scan pipeline remains compatible.

## Validate changes locally

Node.js 22 or newer can run the Renovate regex/configuration tests.
The structural extraction helper uses the existing Python/PyYAML environment.
Renovate 45's validator requires a supported Node.js release
(24.22.3+ on the 24.x line).
The Renovate package major is centralized in `Makefile` to match the runner
action's default major.

```bash
make test-renovate
make validate-renovate
make test
make test-gaze
.venv/bin/python3 scripts/compliance-dependencies.py
make lint
```

`make test` runs the Node tests and the Python suite, creating the Python
virtual environment if needed. `make validate-renovate` validates the new
repository config strictly and checks the existing Go preset/global config
without treating migration notices as errors.

The extraction helper prints one `refs=` JSON output line for GitHub Actions.
It parses the production workflow as YAML and validates the action, repository,
and stable release ref on each intended source-checkout step. Keep their
`source-complyctl` and `source-complytime-providers` IDs stable. Missing,
duplicate, unexpected, or spoofed source checkouts fail validation; unrelated
YAML text cannot substitute for a checkout. Node tests separately exercise
Renovate's regex/configuration, and Python tests verify that both extractors
agree on the production refs without duplicating pinned versions.

## Add another source dependency

1. Add its repository and explicit release tag to the relevant reusable
   workflow. Keep the `repository:` and `ref:` lines adjacent and unquoted.
2. Extend `renovate.json`'s exact file patterns, repository allowlist in
   `matchStrings`, and `matchDepNames`. Do not enable broad workflow matching.
3. Extend the extraction helper, build/handshake checks, and tests for the new
   source. Include an unrelated checkout and an invalid ref as negative cases.
4. Run local validation and an authenticated Renovate dry run before allowing
   normal operation.

This configuration manages release tags only. Commit-SHA source pinning needs
an explicit version-to-SHA update design; do not replace a tag with a bare SHA
and assume the current extractor will maintain it.

## Manage Gaze releases

Use the production CRAP workflow's tested default, or select a stable release
with its `gaze-version` input. The default and executable Makefile example
below are one Renovate dependency and update together. Avoid repeating the
current release in prose: the workflow default is the canonical pin.

Production and smoke checks share `scripts/install-gaze.sh`. It accepts stable
v1 and v2 tags, selects the reviewed module path, and rejects other majors or
malformed tags before installation. V1 uses
`github.com/unbound-force/gaze/cmd/gaze`; v2 uses
`github.com/unbound-force/gaze/v2/cmd/gaze`. Future majors require a reviewed
installer change and passing compatibility checks, not an inferred path.
Floating versions such as `latest` and prereleases are not supported.

Gaze v2.9.0 requires Go 1.27.5. Installation sets `GOTOOLCHAIN=auto`, allowing
Go to download a newer toolchain even when the consumer uses an older Go
version. Restricted-network environments must make that toolchain and module
dependencies available before installation. Consumer Go requirements,
thresholds, and committed baselines do not change as part of this migration.

The shared preset matches only a root `Makefile` assignment in the form
`GAZE_VERSION ?= vX.Y.Z`. The org-infra-only manager matches the annotated
default in `.github/workflows/reusable_crapload_analysis.yml` and the annotated
example in this document. Both managers use published GitHub releases, exclude
prereleases, and disable automerge. The downstream
`go-toolchains` job retains its existing contents/PR permissions; it does not
gain workflow-write permission. Its name is retained for existing run reports,
even though it now also discovers adopted Makefile pins.

### Adopt a consumer Makefile

1. Read the production default from org-infra and select that tested release.
   Replace `GAZE_VERSION ?= latest` with a stable tag. Renovate intentionally
   does not bootstrap floating `latest`, expression-valued, or prerelease pins.
2. Replace the PATH-only installation check with a version-scoped binary path,
   as shown below. Replace every Make target's bare `gaze` invocation with
   `"$(GAZE)"`, including analysis, baseline generation, and baseline checking.
   Keep the repository's test prerequisites, thresholds, and baseline commands.
3. Add `.tools/` to that repository's `.gitignore`. Test with no Gaze on PATH,
   an unrelated Gaze on PATH, and a different `GAZE_VERSION` override.
4. Confirm the Renovate App is installed and the repository does not override
   `enabledManagers` to disable `custom.regex`. Merge this bootstrap through
   the consumer's normal specification, testing, and review process.

This Makefile example demonstrates installation and version selection;
`gaze-version` is a diagnostic target, not a replacement for quality gates:

```makefile
SHELL := /bin/bash
# renovate: depName=unbound-force/gaze
GAZE_VERSION ?= v2.11.1
GAZE_BIN_DIR := $(CURDIR)/.tools/gaze/$(GAZE_VERSION)
GAZE := $(GAZE_BIN_DIR)/gaze

$(GAZE): ; @[[ "$(GAZE_VERSION)" =~ ^v[12]\.[0-9]+\.[0-9]+$$ ]] || \
  { echo "Select a stable Gaze v1 or v2 release; review other majors first" >&2; exit 1; }; \
  module=github.com/unbound-force/gaze; \
  case "$(GAZE_VERSION)" in v2.*) module="$$module/v2" ;; esac; \
  mkdir -p "$(GAZE_BIN_DIR)" && \
  GOBIN="$(GAZE_BIN_DIR)" GOTOOLCHAIN=auto \
  go install "$$module/cmd/gaze@$(GAZE_VERSION)"

.PHONY: ensure-gaze gaze-version
ensure-gaze: $(GAZE)

gaze-version: ensure-gaze ; @"$(GAZE)" --version
```

A version override selects a different installation directory. The targets
never accept an arbitrary binary from PATH. As with Go's own module cache,
this assumes trusted local build directories; remove the specific version
directory if its binary has been manually replaced or corrupted.

### Review and validate a Gaze update

1. Review upstream release notes, Go requirements, module paths, JSON schema,
   and scoring changes. In org-infra, require **Validate dependency
   configuration**, **Test Package Resolution**, and **Build and smoke-test
   Gaze**. The Gaze job runs independently of configuration validation so a
failed unit test cannot hide an installation failure.
   It installs the actual production pin into a temporary GOBIN and exercises
   `report`, `crap`, and passing/failing baseline comparisons on a fixture.
   The smoke check also runs production JSON-to-output handling and comment
   generation for no-baseline, passing-baseline, and failing-baseline results.
   Missing comparison summaries and invalid numeric summary fields must fail.
   Run the same check locally with `make test-gaze`; it requires Go, jq,
   network/module-cache access, and the existing Python environment.
2. In a consumer PR, run that repository's normal tests and CRAP analysis.
   A fixture smoke check does not certify every consumer baseline. Do not
   automatically regenerate a real baseline to conceal changed scores.
3. Merge org-infra and consumer PRs separately. Keep each consumer's local
   Makefile pin aligned with its CI workflow: explicitly pass its stable tag
   as `gaze-version` when it needs to retain the old release during rollout.
   Workflow consumers pinned to an org-infra SHA/release also need that ref
   updated. Neither Renovate nor file sync makes this rollout atomic.
4. After merging the infrastructure, run the existing authenticated dry-run.
   Inspect both `renovate-report-workflow-sources` (the workflow default) and
   `renovate-report-go-toolchains` (adopted Makefiles). Check the extracted
   Gaze dependency and proposed PR group, and confirm that unrelated actions
   and modules remain unmanaged by Renovate.
5. For rollback, open reviewed PRs restoring the last compatible Gaze pin and,
   for an unsupported module major, its installation support. The reviewed
   installer and Makefile example retain stable v1 overrides during v2 rollout.
   Restore the production and example pins together. Rerun compatibility checks.
   Keep affected consumer CI overrides aligned until their rollback merges.

### Require checks before merge

An administrator must configure the ruleset governing `main` to require the
three validation check names listed above and verify their exact names on a real PR.
Require **Standardized CI / Run linters** as well. A successful CRAP analysis
check does not substitute for compatibility: PRs without Go changes skip
installation in that workflow.

The dependency workflow starts for every PR and selects relevant paths inside
the workflow. Unrelated PRs receive explicit skipped job results instead of
waiting for required checks from a workflow that never started. Require
**Detect dependency changes** too: if path detection fails, skipped dependent
jobs must not let that failure bypass the merge gate.

Inspect effective rules, including organization rulesets, with:

```bash
gh api repos/complytime/org-infra/rules/branches/main
```

The rules inspected for this migration require review but do not require status
checks. This change does not modify remote governance settings. Until an
administrator adds the checks, failed checks remain visible but are not enforced
as merge gates by those rules. Do not describe the rollout as fully enforced
until the administrator verifies the effective rules after configuration.

This org-infra change delivers issue #170's version-update procedure, updater,
and tested consumer installation example. It does not perform consumer
bootstrap PRs or an authenticated post-merge dry-run. Those operational
follow-up steps remain separate from delivery of the procedure; do not
report them as complete until maintainers have performed them.

## Troubleshoot or roll back

- **No source PR:** inspect the `workflow-sources` artifact for extracted
  dependencies and available versions. Check that the App is installed, the
  release is stable/published, and the `repository:`/`ref:` layout still matches
  the regex. A current version needs no update.
- **Workflow update rejected:** verify the App's workflow-write permission and
  installation approval. The Go job intentionally cannot edit workflows.
- **Compatibility check fails:** keep the current pins, investigate the pair,
  and test a compatible combination. Do not bypass a failed handshake.
- **Regression after merge:** create a reviewed revert PR restoring the last
  known-good refs, then rerun compatibility checks. Close or hold the
  re-proposed update until the incompatibility is resolved; closing the
  grouped update PR may also suppress updates for the other dependency.

See [Go toolchain automation](RENOVATE_GO_TOOLCHAIN.md),
[local testing](LOCAL_TESTING.md), and the
[Renovate regex manager documentation](https://docs.renovatebot.com/modules/manager/regex/)
for related procedures.
