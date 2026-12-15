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

- `make test`: 28 Node tests and 713 Python tests passed.
- `make lint`: YAML, Python, and policy lint passed.
- `make validate-renovate`: configs validated; the unchanged Go
  preset retains its existing dashboard migration notice.
- `make test-gaze`: real v1.9.0 installation, report JSON, CRAP
  JSON, and passing/failing baseline comparisons passed.
- actionlint, zizmor, shellcheck, and changed-file pre-commit passed.
- New specs, changelog, and dependency procedure pass Markdown lint.
  The other edited Markdown files retain exactly 92 baseline
  findings, with no introduced findings.

The existing CLI/provider build job was not rerun locally; its
production code and source pins are unchanged. The authenticated
Renovate dry-run and consumer adoption remain unverified below.

## Maintainer rollout after merge

- [ ] T010 Run authenticated Renovate dry-run and inspect both job reports.
- [ ] T011 Adopt pinned, version-isolated Make targets in consumer PRs.
