# Validation

## Outcome

Implemented locally on `fix/gaze-release-migrations`, based on
`c072370ad81002cdc58b5825c9a7f3f1725a8c18`. These results cover local validation;
hosted PR checks remain a separate verification step. No ruleset update or
consumer rollout was performed.

## Local checks

| Check | Result |
| --- | --- |
| `make test` | PASS: 780 Python tests and 30 Node tests |
| `make lint` | PASS: YAML, Python, and policy checks |
| `make validate-renovate` | PASS; pre-existing global Go preset migration warning remains |
| Focused Ruff formatting and import checks | PASS for both changed Python test files |
| `shellcheck scripts/install-gaze.sh scripts/smoke-gaze.sh` | PASS |
| Actionlint on both changed workflows | PASS |
| `pinact run --check --verify` on both changed workflows | PASS |
| `openspec validate reliable-gaze-release-updates --strict` | PASS |
| `git diff --check` | PASS |
| `make test-gaze` | PASS with the production v2.9.0 pin |
| `bash scripts/smoke-gaze.sh v1.9.0` | PASS with the retained v1 override |

The real smoke checks install into isolated temporary binary directories and
exercise report generation, baseline creation, passing comparisons, and expected
failing comparisons through the production output and comment consumers. Their
intentional regression diagnostic is expected; both complete with exit zero.
The v2 install automatically selected Go 1.27.5. An initial v1 run with
`TMPDIR=/tmp/opencode` failed because that directory was not writable; the
script's normal temporary-directory behavior passed.

Replacement tests exercise the configured regexes on the real workflow and
documentation for same-major and future-major updates, preserving neighboring
content. They are not a substitute for an authenticated Renovate dry-run.
Installer tests reject unsupported majors before invoking Go and propagate
installer failures. The executable Makefile tests cover current and v1 defaults,
both supported major paths, version-isolated caching, and invalid overrides.

The workflow wiring tests require the Gaze job to depend only on change
detection, not configuration validation. All PRs trigger the workflow; path
selection gates expensive jobs inside it. Selection uses `any_modified` from
the pinned changed-files action, whose contract includes deletions as well as
additions, copies, modifications, and renames.

## Remote enforcement gap

Read-only inspection of
`gh api repos/complytime/org-infra/rules/branches/main` found an active
organization ruleset with review requirements but no required status checks.
The branch-protection endpoint returned 404; effective ruleset inspection, not
that response alone, establishes the gap.

An administrator still needs to require and verify these exact check names:

- `Detect dependency changes`
- `Validate dependency configuration`
- `Test Package Resolution`
- `Build and smoke-test Gaze`
- `Standardized CI / Run linters`

Hosted CI and action-based change detection still need verification on the
replacement PR, including an unrelated-file PR and a relevant-file deletion.
Keep PR #810 unmerged until its replacement is accepted. Run the authenticated
Renovate dry-run and update downstream workflow refs separately. Existing
untracked user files remain untouched.
