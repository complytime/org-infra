# Tasks

## 1. Shared installation steps

- [x] 1.1 Create `scripts/install-gaze.sh`, use it in
  `.github/workflows/reusable_crapload_analysis.yml` and `scripts/smoke-gaze.sh`,
  and set the v2.9.0 default. Verify supported-major and fail-before-install
  cases in `tests/test_gaze_dependencies.py`.

## 2. Atomic release updates

- [x] 2.1 Extend `renovate.json` to manage the annotated example in
  `docs/WORKFLOW_DEPENDENCIES.md` with the production pin. Verify exact-path,
  multi-file replacement, and negative cases in `tests/test_gaze_dependencies.cjs`.
- [x] 2.2 Update `docs/WORKFLOW_DEPENDENCIES.md` with tested v1/v2 overrides,
  Go requirements, and rollback; update `CHANGELOG.md`. Execute the documented
  example in `tests/test_gaze_dependencies.py` for both supported majors.

## 3. Independent checks and permissions

- [x] 3.1 Update `.github/workflows/ci_test_workflow_dependencies.yml` so Gaze
  runs independently and changes to the installer trigger it. Verify wiring
  and unchanged read-only permissions in `tests/test_gaze_dependencies.py`
  and `tests/test_workflow_dependencies.py`. Select paths inside the workflow
  so unrelated PRs receive completed skipped checks.
- [x] 3.2 Record the remote required-check gap and exact administrator setup in
  `docs/WORKFLOW_DEPENDENCIES.md`; verify the read-only rules API evidence.

## 4. Integration validation

- [x] 4.1 Run `make test`, `make lint`, `make validate-renovate`, targeted
  formatting, shellcheck, actionlint/SHA-pin checks, and strict OpenSpec
  validation; record results in this change's `validation.md`.
- [x] 4.2 Run `make test-gaze` for the production default and
  `scripts/smoke-gaze.sh` for v1.9.0; record both contracts and any blockers
  in this change's `validation.md`.

## Workflow follow-up

- Obtain authorization before pushing or creating the replacement PR.
- Require configuration and Gaze compatibility checks in the remotely managed
  ruleset; close PR #810 after the replacement is accepted.
- Run the authenticated Renovate dry-run after rollout; update consumer refs
  separately without regenerating real baselines.
