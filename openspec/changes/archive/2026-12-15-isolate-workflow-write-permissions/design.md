# Design

## Context

See `proposal.md` for motivation. Two workflows combine read-only work
with mutations. GitHub requires reusable-workflow callers to authorize
the union of permissions used by their callees.

## Goals / Non-Goals

Isolate content-write tokens without changing eligibility or caller
contracts. Do not replace required grants with elevated App tokens or
change scanner gates.

## Decisions

### Separate dependency approval and merge jobs

Keep the existing approval expression in the approval step. Export its
actual outcome as a job output. The merge job requires a successful
approval job, an explicit successful approval outcome, and the existing
ownership-or-precedent condition. Approval receives pull-request-write
only; merge retains contents-write and pull-request-write.

Await the approval request before exporting success. Route event values
through environment variables. Keep merge failure non-blocking but let
the step record a real failure rather than printing false success.

Alternative: keep one job with a narrower token. Rejected because
auto-merge still needs content-write authority. Removing auto-merge
would change the existing policy.

### Split release validation from publication

Keep validation in `preflight` with contents-read and checks-read.
Export the validated tag, commit, and existing-tag status. Move
repository-scoped concurrency to workflow scope so it covers both jobs.

The `create_tag` job needs successful validation and has contents-write
only. It uses the existing CLI on the runner without a checkout. It
validates received tag and commit values, checks the exact current remote
tag, peels annotated tags, and refuses conflicts or a disappeared rerun
tag. New annotated tags bind the validated commit, never a branch name.
Ref creation remains non-forcing, so an external racing writer cannot
cause an overwrite. API failures abort.

Route the optional elevated token only to the publication step. Public
outputs come from the publication job, including the no-op rerun path.

Alternative: copy the original script into a second checked-out job.
Rejected because it risks validating and tagging different branch tips
and needlessly exposes a write token alongside repository content.

Alternative: retain a validation-job-only concurrency lock. Rejected
because it releases the lock before publication.

## Risks / Trade-offs

- Additional runner startup → keep the mutation job checkout-free.
- Outputs can be missing after skipped approval → require exact success.
- Tags can change outside workflow serialization → recheck the remote
  and never update existing refs.
- GitHub concurrency retains its existing pending-run semantics; moving
  the lock does not promise an unlimited release queue.
- Scorecard still flags necessary caller writes → document the limitation;
  do not add no-op recognized actions or suppress scanner output.
- Local mocks cannot certify GitHub authorization → disclose live
  acceptance as post-push evidence, not completed local verification.

## Validation

Extend dependency contracts and execute the actual approval script
against a mocked review API, including rejection. Test the real merge
condition with eligible, skipped, failed, and empty approval results.

Add offline tests that extract and execute the actual tag script with a
mocked CLI. Cover exact commit use, annotated and lightweight reruns,
conflicts, disappearance, malformed inputs, API and ref-write failures,
and absence of outputs after failure. Preserve existing discovery and
optional-token regression suites. Verify the concurrency, permission,
checkout, and public-output structure.

Run repository tests, lint, changed-workflow actionlint and zizmor,
OpenSpec validation, and a local sync transformation preview. Live
authorization and controlled release execution require GitHub and must
be recorded separately.

## Migration Plan

Merge and release org-infra, then sync the dependency consumer and update
downstream preflight SHA pins. No new inputs, secrets, or caller grants.
Rollback uses the prior workflow release and prior synced consumer.
