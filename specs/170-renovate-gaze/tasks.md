# Tasks

## Specification

- [x] T001 Define scope, requirements, design, and validation mapping.
- [x] T002 Check constitution, ownership, permissions, and rollout scope.

## Implementation

- [x] T003 Add shared Gaze preset and production workflow pin manager.
- [x] T004 Add production-pin parsing and isolated compatibility smoke.
- [x] T005 Add extraction, negative-path, inheritance, and adoption tests.
- [x] T006 Wire compatibility CI and Make targets.
- [x] T007 Update maintainer docs, README, changelog, and agent guidance.

## Verification

- [x] T008 Run local CI-equivalent checks and real pinned Gaze smoke.
- [x] T009 Review the diff and record rollout limitations.

Verification evidence:

- `make test`: 28 Node tests and 722 Python tests passed.
- `make lint`: YAML, Python, and policy lint passed.
- `make validate-renovate`: configs validated; the unchanged Go
  preset retains its existing dashboard migration notice.
- `make test-gaze`: real v1.9.0 installation, report JSON, CRAP
  JSON, and passing/failing baseline comparisons passed, including
  production output handling and comment generation on all three paths.
- actionlint, zizmor, shellcheck, and changed-file pre-commit passed.
- New specs, changelog, and dependency procedure pass Markdown lint.
  The other edited Markdown files retain exactly 92 baseline
  findings, with no introduced findings.

The existing CLI/provider build job was not rerun locally; its
production code and source pins are unchanged. The authenticated
Renovate dry-run and consumer adoption remain unverified below.

## PR feedback verification

- [x] Reproduce acceptance of missing comparison summaries and invalid
  numeric summary fields before fixing the smoke check.
- [x] Share production JSON-to-output handling with the smoke check;
  preserve boolean comparison and no-baseline enforcement behavior.
- [x] Generate actual production comments for no-baseline, passing,
  and failing results; reject the incompatible fixtures.
- [x] Test the documented Makefile with no Gaze on PATH, an unrelated
  PATH binary, the production default, overrides, and cached reuse.
- [x] Clarify that delivery of issue #170's tested update procedure
  does not claim completion of the separate operational rollout.

The first smoke attempt could not write to root-owned `/tmp/opencode`.
The same target passed with `TMPDIR` set to the private workflow-state
directory; no validation behavior or repository settings changed.

## Maintainer rollout after merge

- [ ] T010 Run authenticated Renovate dry-run and inspect both job reports.
- [ ] T011 Adopt pinned, version-isolated Make targets in consumer PRs.
