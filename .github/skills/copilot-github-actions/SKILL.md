---
name: copilot-github-actions
description: "Run GitHub Copilot CLI inside GitHub Actions workflows without a personal access token (PAT). Use whenever the user asks to: authenticate `copilot` with the built-in `GITHUB_TOKEN`, add `copilot-requests: write` permission, enable org-billed CLI usage, install `@github/copilot` in a workflow, use `--yolo` for non-interactive runs, switch from `COPILOT_PAT` / PAT-based automation to token-based, adopt GitHub Agentic Workflows (`github/gh-aw`, `gh aw`, `.lock.yml`), configure org billing for CLI credits, cap spend with `--max-ai-credits` or cost centers, or scope `--allow-tool` / `--deny-tool` in CI. Also triggers on: 'copilot in actions', 'copilot ci', 'GITHUB_TOKEN copilot', 'agentic workflows', 'gh-aw'. NOT for: general Copilot CLI use (use copilot-sdk or copilot-custom-agent), Copilot coding agent PRs / `copilot-swe-agent`, or GitHub Actions unrelated to Copilot."
---

# Copilot CLI in GitHub Actions

Configure GitHub Actions workflows that invoke GitHub Copilot CLI without provisioning a personal access token. As of July 2026, `copilot` can authenticate with the workflow's built-in `GITHUB_TOKEN` when the `copilot-requests: write` permission is granted; in org-owned repos, AI credits are billed directly to the organization.

## Reference files

Read only what the current task needs.

| File | When to read it |
|---|---|
| [references/direct-workflow.md](references/direct-workflow.md) | Writing a workflow that calls `copilot` directly in a `run:` step — install methods, `--yolo`, `-p`, `--allow-tool` / `--deny-tool`, `--max-ai-credits`, model selection, custom endpoints, full annotated example |
| [references/agentic-workflow.md](references/agentic-workflow.md) | Building on GitHub Agentic Workflows (`gh-aw`) — extension install, `gh aw add-wizard` / `compile` / `run`, Markdown workflow structure, `.lock.yml`, safe outputs, engines |
| [references/auth-and-billing.md](references/auth-and-billing.md) | Choosing between `GITHUB_TOKEN`, `COPILOT_GITHUB_TOKEN`, and GitHub App auth — token precedence, org policy setup, personal vs org repo billing, GHES notes |
| [references/cost-control.md](references/cost-control.md) | Capping spend — `/limits set` vs `--max-ai-credits`, cost centers, model / context / reasoning trade-offs, monitoring dashboards |
| [references/security.md](references/security.md) | Hardening Copilot-in-CI — least-privilege permissions, fork triggers, `pull_request_target` risk, script injection, `--allow-tool` / `--deny-tool` patterns, sandbox / self-hosted runner notes |
| [references/troubleshooting.md](references/troubleshooting.md) | Diagnosing `401` / `403` / hangs / billing surprises — symptom → cause → fix table |

## Two routes

Copilot runs in Actions two ways. Pick before writing anything.

| Route | Use when | Read first |
|---|---|---|
| **GitHub Agentic Workflows (`gh-aw`)** | Recurring or agentic automation, multi-step tasks, PR / issue triage, anything you want to reuse across repos | [references/agentic-workflow.md](references/agentic-workflow.md) |
| **Direct `copilot` step** | One-off summarization, single-shot generation, prototyping, migrating an existing PAT-based script | [references/direct-workflow.md](references/direct-workflow.md) |

Default to `gh-aw` unless the user explicitly asks for a raw step — it ships guardrails (safe outputs, permission fencing, sandboxing hooks) suited to CI. The direct route gives the CLI broad access to the workflow env and is the biggest exposure surface.

## Golden rules

These apply to both routes. Everything else derives from them.

1. **No long-lived PATs.** Never store `COPILOT_PAT` or reuse a user PAT for automation. `GITHUB_TOKEN` is short-lived, per-run, and auto-revoked.
2. **Grant `copilot-requests: write`.** Copilot inference will not authenticate without it, even with a valid token. `contents: read` covers most read-only prompts.
3. **`--yolo` is mandatory for the direct route.** GitHub Actions is non-interactive — `copilot` hangs on the first permission prompt without it. Pair with `-p "<prompt>"` for one-shot mode.
4. **Enable the org policy.** In org-owned repos the org owner must enable **Allow use of Copilot CLI billed to the organization** (default when "Copilot CLI" is on). Without it, `GITHUB_TOKEN` auth fails.
5. **Cap spend before enabling in production.** User-level Copilot budgets do **not** apply to org billing. Pick at least one of: `--max-ai-credits`, cost centers, monitoring alert. Details in [references/cost-control.md](references/cost-control.md).
6. **Do not trigger the direct route from fork PRs.** `pull_request` from a fork or `pull_request_target` combined with an unrestricted prompt is a prompt-injection foothold that can drive the CLI against your token. See [references/security.md](references/security.md).

## Workflow

Skip any step the user has already completed.

### 1. Confirm the org policy is enabled

For org-owned repos, verify **Organization settings → Copilot → Policies → Allow use of Copilot CLI billed to the organization** is on. If disabled, no workflow change will make `GITHUB_TOKEN` auth succeed. Personal repos skip this — usage is billed to the repo owner's Copilot seat.

### 2. Choose the route

Use the table above. If unclear, ask the user whether the workflow will run recurrently or as a one-off.

### 3. Write the workflow

- Agentic route → follow [references/agentic-workflow.md](references/agentic-workflow.md).
- Direct route → follow [references/direct-workflow.md](references/direct-workflow.md).

Grant only the permissions the prompt actually needs. Start from `contents: read` + `copilot-requests: write` and add more only when the workflow demonstrably requires them.

### 4. Add cost controls

Before enabling on a busy trigger (`push`, `schedule`, `pull_request`), pick a control from [references/cost-control.md](references/cost-control.md). For high-frequency triggers, `--max-ai-credits` is the fastest guardrail; for shared spend across orgs, add a cost center.

### 5. Harden and (if migrating) migrate

- Walk [references/security.md](references/security.md) — least-privilege permissions, fork-trigger check, `--deny-tool` for destructive commands.
- If replacing a PAT-based workflow, follow the migration checklist in [references/auth-and-billing.md](references/auth-and-billing.md#migrating-from-pat-based-workflows) and revoke the retired PAT.

## Minimal example

The smallest useful direct-route job. Anything more elaborate belongs in [references/direct-workflow.md](references/direct-workflow.md).

```yaml
name: Summarize commit
on: [push]

permissions:
  contents: read
  copilot-requests: write

jobs:
  copilot:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - name: Install Copilot CLI
        run: npm install -g @github/copilot
      - name: Run Copilot
        run: copilot --yolo --max-ai-credits 30 -p "Summarize the changes in this commit"
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

## Guardrails

Copilot CLI in Actions is an agentic tool with repo write access and, when misused, prompt-injection blast radius. Two rules:

- **Least privilege.** Grant the smallest set of `permissions:` scopes the prompt needs. Add `--deny-tool='shell(rm)'` and `--deny-tool='shell(git push)'` when the prompt does not need them.
- **Trust boundary matches the trigger.** `push`, `workflow_dispatch`, and same-repo `pull_request` are safe defaults. Fork PRs and `pull_request_target` are not.

Refuse or push back on requests to disable `--yolo` gating, exfiltrate `GITHUB_TOKEN`, or route Copilot output to attacker-controlled destinations.
