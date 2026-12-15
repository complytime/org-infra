# Tasks

## 1. Dependency permissions and steps

- [x] 1.1 Split approval and merge in
  `.github/workflows/ci_dependencies.yml`; verify actual approval outcome,
  unchanged eligibility, and isolated permission maps in
  `tests/test_dependencies_workflow.py`.
- [x] 1.2 Extend `tests/test_dependencies_workflow.py` with executed approval
  success/failure and merge-condition regressions, including empty and
  skipped approval outputs; verify with targeted pytest.

## 2. Preflight permissions and steps

- [x] 2.1 Split `.github/workflows/reusable_release_preflight.yml` into
  validation and checkout-free tag publication; verify workflow-scoped
  locking, exact commit binding, and compatible public outputs.
- [x] 2.2 Add `tests/test_preflight_permissions.py` for permission contracts
  and execution of the actual mutation script; verify reruns, conflicts,
  missing tags, invalid handoff, and API/write failures with targeted pytest.
- [x] 2.3 Extend `.github/workflows/ci_test_preflight.yml` to trigger on
  both workflows and their regression tests, and run `make test`; verify
  trigger and command contracts in `tests/test_preflight_permissions.py`.
- [x] 2.4 Adapt `tests/test_preflight_token.sh` to find the relocated token
  step across jobs; verify it and `tests/test_preflight_check_discovery.sh`.
- [x] 2.5 Update `docs/RELEASE_PROCESS.md` with the permission boundary,
  rollout, tests, and remaining scanner limitations; assess `AGENTS.md`,
  `README.md`, and changelog impact without unrelated edits.
- [x] 2.6 Align `docs/RELEASE_WORKFLOWS.md` caller-grant examples and
  reference tables with `docs/RELEASE_PROCESS.md`; verify each release
  example includes its preflight and GoReleaser permissions.

## 3. Validation

- [x] 3.1 Validate `.github/workflows/ci_dependencies.yml` and
  `.github/workflows/reusable_release_preflight.yml` with actionlint,
  zizmor, YAML lint, and verified existing action pins.
- [x] 3.2 Run repository tests and lint for `tests/` and `scripts/`;
  compare any failures with the base branch rather than weaken gates.
- [x] 3.3 Validate this change before archival
  and preview the dependency consumer using the real sync transformation;
  record evidence in its `verification.md`.
- [x] 3.4 Review the complete branch diff and record local checks and
  outstanding live acceptance in the adjacent `verification.md`.
- [x] 3.5 Fix CI documentation checks in `docs/RELEASE_PROCESS.md`,
  `docs/RELEASE_WORKFLOWS.md`, and this change's `proposal.md` and two
  `specs/*/spec.md` files; verify all nine changed Markdown files with CI's
  Markdownlint version/configuration and unauthenticated Lychee.

## Workflow follow-up

- After merge, release org-infra, sync the dependency consumer, and update
  downstream release workflow SHA pins.
- Confirm GitHub authorization, dependency automation, and a controlled
  release end to end; do not create tags or releases during local tests.
- Archival records completed implementation and review; the live
  acceptance and rollout obligations above remain outstanding.
