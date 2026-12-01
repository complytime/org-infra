# Fullsend setup and maintenance

Maintain Fullsend enrollment and shared PR review settings in
[`.fullsend/repos.yaml`](../.fullsend/repos.yaml) in `complytime/org-infra`.
This guide covers installation, updates, and the OpenAI configuration used by the
five enrolled repositories: `complytime-demos`, `complyctl`, `complypack`,
`complytime-providers`, and `org-infra`.

The manifest is the team's version-controlled source of truth. Make changes on a
feature branch and submit them for review. Fullsend generates each repository's
`.fullsend/config.yaml` and workflows from the manifest; maintain their settings
centrally rather than editing generated configuration in individual repositories.
The shared `defaults.signoff: true` setting adds DCO `Signed-off-by` trailers to
installer-generated commits.

## Prerequisites

- Use Fullsend CLI v0.57.1 for the current `github.fullsend_ref: v0.57.1` pin.
  Check upstream compatibility before upgrading the CLI or workflow pin.
- Authenticate `gh` with access to the selected repositories, including permission
  to manage their contents, workflows, pull requests, Actions secrets, and variables.
- Install [fullsend-ai-review](https://github.com/apps/fullsend-ai-review/installations/new)
  in ComplyTime with access to the five enrolled repositories. An organization owner
  can update access through [installed GitHub Apps](https://github.com/organizations/complytime/settings/installations).
- Grant those repositories access to the organization Actions secret
  `FULLSEND_OPENAI_API_KEY` under **Organization Settings → Secrets and
  variables → Actions**.

The public review app uses the hosted mint at `https://mint.fullsend.sh`; this
setup does not require separate mint enrollment or Vertex credentials.

## Update or upgrade an installation

Run commands from an org-infra checkout. The manifest lives in `.fullsend/`, so
always pass `--manifest .fullsend/repos.yaml`; the CLI otherwise looks for
`repos.yaml` in the current directory.

For a configuration update, edit the manifest's shared settings under
`defaults.config` or the relevant repository entry. For a Fullsend workflow
upgrade, change `github.fullsend_ref` to the reviewed release and use a compatible
CLI. Both operations use `fullsend repos install` to reconcile the installation.

### Supply the OpenAI key

ComplyTime stores `FULLSEND_OPENAI_API_KEY` at the organization level so GitHub
Actions can share it with the selected repositories. Fullsend CLI v0.57.1 checks
repository secrets and does not recognize that organization-secret access.
For installation, updates, and upgrades, supply the key with `--openai-api-key`.
The CLI cannot retrieve its plaintext value from GitHub Secrets; obtain it through
the team's credential-management process.

If the key is not already available in your shell, enter it without echoing it or
putting the literal value into shell history:

```bash
read -r -s -p 'OpenAI API key: ' FULLSEND_OPENAI_API_KEY
```

The flag provisions a repository secret; it is not an option to select the
organization secret. An actual installation writes repository-level copies of
`FULLSEND_OPENAI_API_KEY`, which take precedence over the organization secret.
The key is never written into the manifest. After maintenance, remove those
repository-level copies if retaining organization-only storage, after confirming
that every selected repository has access to the organization secret.

### Preview and apply

Check the CLI version, then preview the change:

```bash
fullsend --version
fullsend repos install \
  --manifest .fullsend/repos.yaml \
  --openai-api-key "$FULLSEND_OPENAI_API_KEY" \
  --dry-run
```

To preview only one repository, add its name as a positional argument:

```bash
fullsend repos install complytime/complypack \
  --manifest .fullsend/repos.yaml \
  --openai-api-key "$FULLSEND_OPENAI_API_KEY" \
  --dry-run
```

Review the preview, then apply the change:

```bash
fullsend repos install \
  --manifest .fullsend/repos.yaml \
  --openai-api-key "$FULLSEND_OPENAI_API_KEY"
unset FULLSEND_OPENAI_API_KEY
```

Fullsend creates initialization PRs for new installations and reconciles existing
ones. Review and merge any generated PRs, inspect changes to the local manifest,
and commit generated public trace metadata through the org-infra PR process.
Check installation status with:

```bash
fullsend repos status --manifest .fullsend/repos.yaml
```

`status` is read-only and has no `--openai-api-key` option. In v0.57.1, it may
report a missing repository credential when only the organization secret exists.
After removing any repository-level key copies, verify an ordinary PR review in
each affected repository to confirm Actions can use the organization secret.

## Keep reviews on OpenAI

The manifest deliberately sets the runtime, reviewer model, every review subagent
model, and disabled agents. Retain these settings when updating or upgrading.

### Pi runtime and explicit subagent models

Use `runtime: pi` for this deployment's direct OpenAI configuration. Pi supports
the OpenAI provider used here; changing the runtime can select a different
provider or credential path. Setting the parent review model alone does not
guarantee that its subagents use OpenAI.

List every review subagent with its OpenAI model, as in the manifest:

```yaml
runtime: pi
roles:
  - review
agents:
  - name: review
    model: openai/gpt-6-sol
    subagents:
      challenger: openai/gpt-6-sol
      correctness: openai/gpt-6-sol
      cross-repo-contracts: openai/gpt-6-sol
      default: openai/gpt-6-sol
      docs-currency: openai/gpt-6-sol
      intent-coherence: openai/gpt-6-sol
      risk-assessment: openai/gpt-6-sol
      security: openai/gpt-6-sol
      security-triage: openai/gpt-6-sol
      style-conventions: openai/gpt-6-sol
      user-experience: openai/gpt-6-sol
```

This is the runtime and review portion of `defaults.config`, not a complete
manifest. A persona can carry its own model default; omitting its explicit entry
can leave it using Vertex even when the parent reviewer uses OpenAI. Keep the
`default` entry as a fallback, but do not rely on it to override every persona's
model. Check for new or renamed subagents when upgrading Fullsend.

### Explicitly disable other agents

Keep `triage`, `code`, `fix`, `retro`, and `prioritize` listed with
`enabled: false` under `defaults.config.agents`:

```yaml
- name: triage
  enabled: false
- name: code
  enabled: false
- name: fix
  enabled: false
- name: retro
  enabled: false
- name: prioritize
  enabled: false
```

Omitting an agent from the list does not disable its built-in or inherited
definition. Agents are enabled by default and can still run on their applicable
triggers unless explicitly disabled. Their inherited models can request Vertex
credentials and fail in this OpenAI-only deployment. Keep both the review-only
role selection and these explicit disable entries.

## Repository enrollment and tracker targets

Add rollout repositories under `github.repos`, grant access to the review app and
the organization inference secret, then preview and apply installation. The
manifest remains in org-infra; it is not distributed through `sync-config.yml`.

The shared tracker allowlist intentionally retains `fullsend-ai/fullsend` and
`fullsend-ai/agents`. These are permitted cross-repository issue destinations so
agents can report upstream Fullsend or agent problems. They are not rollout
repositories, and the allowlist does not grant GitHub permissions by itself.
Issue creation still requires an available tool and authorized credentials.

Keep each repository's `config.trace_context` in its own manifest entry. Its
installation ID and verification keys are public metadata. The private
`FULLSEND_TRACE_SIGNING_KEY` remains a distinct repository secret for each
installation; do not move it to a shared organization secret.

## References

- [AI tooling](AI_TOOLING.md)
- [Fullsend repository](https://github.com/fullsend-ai/fullsend)
- [Fullsend v0.57.1 repository CLI reference](https://github.com/fullsend-ai/fullsend/blob/v0.57.1/docs/cli/repos.md?plain=1)
- [Fullsend v0.57.1 Pi runtime](https://github.com/fullsend-ai/fullsend/blob/v0.57.1/docs/runtimes/pi.md?plain=1)
- [Fullsend v0.57.1 configuration reference](https://github.com/fullsend-ai/fullsend/blob/v0.57.1/docs/reference/config-reference.md?plain=1)
