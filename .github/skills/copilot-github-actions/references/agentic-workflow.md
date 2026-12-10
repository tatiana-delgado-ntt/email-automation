# Agentic Workflows (`gh-aw`) route

GitHub Agentic Workflows (`github/gh-aw`) compile a Markdown workflow into a hardened GitHub Actions YAML. Prefer this over a direct `copilot` step for anything recurring, agentic, or shared across repos — it ships guardrails (safe outputs, permission fencing, sandbox hooks) tuned for CI.

## Table of contents

1. [Prerequisites](#prerequisites)
2. [Install the extension](#install-the-extension)
3. [Add a workflow](#add-a-workflow)
4. [Anatomy of an agentic workflow file](#anatomy-of-an-agentic-workflow-file)
5. [Authenticating Copilot inference](#authenticating-copilot-inference)
6. [Safe outputs vs `permissions:`](#safe-outputs-vs-permissions)
7. [Iterate — compile, run, watch](#iterate--compile-run-watch)
8. [Choosing an engine](#choosing-an-engine)

## Prerequisites

- GitHub CLI `gh` v2.0.0+, authenticated (`gh auth status`; `gh auth login --scopes repo,workflow` if needed).
- A repo with GitHub Actions enabled and write access.
- Copilot subscription on the org (or another engine's API key — see [Choosing an engine](#choosing-an-engine)).
- Linux, macOS, or Windows-with-WSL for local `gh aw` invocations.

## Install the extension

```bash
gh extension install github/gh-aw
```

If auth fails, use the script installer:

```bash
curl -sL https://raw.githubusercontent.com/github/gh-aw/main/install-gh-aw.sh | bash
```

## Add a workflow

From your repo root:

```bash
# Sample workflow from the public examples repo:
gh aw add-wizard githubnext/agentics/daily-repo-status
```

The wizard checks prerequisites, lets you pick an engine (Copilot / Claude / Codex / Gemini), sets up the required secret **or** permission, and drops both:

- `.github/workflows/<name>.md` — the human-editable Markdown workflow.
- `.github/workflows/<name>.lock.yml` — the compiled GitHub Actions YAML the runner executes.

**Never edit the `.lock.yml` by hand** — it is regenerated on every `gh aw compile`. Only edit the `.md`.

## Anatomy of an agentic workflow file

A minimal Copilot-powered `.md` workflow:

```markdown
---
on:
  schedule:
    - cron: "0 9 * * 1"    # Mondays 09:00 UTC
  workflow_dispatch:

permissions:
  contents: read
  copilot-requests: write

engine: copilot            # optional — copilot is the default

safe-outputs:
  create-issue:
    labels: [weekly-report]
---

# Weekly repo status

Read the last 7 days of activity in this repo (issues, PRs, CI runs) and
open a single issue titled "Weekly status YYYY-MM-DD" summarizing:

- Notable merged PRs
- Open blocked PRs
- Failing scheduled jobs
- Any dependency alerts
```

Key parts:

- **Frontmatter** — YAML between `---` markers. Configures triggers, permissions, engine, tools, and safe outputs. Full schema: [frontmatter reference](https://github.github.com/gh-aw/reference/frontmatter/).
- **Body** — free-form Markdown prompt given to the engine. Reference-material is loaded automatically from the repo (`AGENTS.md`, `.github/copilot-instructions.md`, imported skills).

## Authenticating Copilot inference

Recommended for org repos:

```yaml
permissions:
  contents: read
  copilot-requests: write
```

`gh-aw` detects this permission and uses the built-in `GITHUB_TOKEN` for all Copilot inference calls. `COPILOT_GITHUB_TOKEN` and `GH_AW_GITHUB_TOKEN` are then **ignored for inference** — no PAT is needed.

Prerequisites for this to work:

- The org must have a Copilot subscription with centralized billing.
- The org policy **Allow use of Copilot CLI billed to the organization** must be enabled.

Fallback: personal repos (no org billing) still need `COPILOT_GITHUB_TOKEN` as a fine-grained PAT with `Copilot Requests: read`. See [auth-and-billing.md](auth-and-billing.md).

## Safe outputs vs `permissions:`

`gh-aw` splits reads and writes:

- `permissions:` grants **read** access to GitHub for the agent job (`contents: read`, `issues: read`, etc.).
- `safe-outputs:` declares the **writes** the workflow may perform (`create-issue`, `add-comment`, `create-pull-request`, `push-to-branch`, …), each executed in a separate short-lived job with a purpose-scoped token.

```yaml
permissions:
  contents: read
  issues: read
  copilot-requests: write

safe-outputs:
  create-issue:
  add-comment:
```

Benefits:

- Audit trail: writes are visible as distinct jobs.
- Blast-radius limit: a compromised or misled agent cannot arbitrarily push to `main` — only the declared safe outputs run.
- Prompt-injection defence: the agent proposes writes; the safe-output job validates them.

Use safe outputs for anything that mutates GitHub state. Reserve direct `permissions: *: write` for cases safe outputs cannot cover.

## Iterate — compile, run, watch

```bash
gh aw compile             # regenerate .lock.yml after editing frontmatter
gh aw run <workflow-name> # dispatch a run
gh aw status              # list workflow state
gh run watch              # stream the latest run
```

After changing frontmatter you **must** `gh aw compile` and commit both the `.md` and updated `.lock.yml`. Body-only edits usually do not require recompilation but committing after `gh aw compile` is safe.

## Choosing an engine

`gh-aw` supports four engines. Set `engine:` in frontmatter (default `copilot`):

| Engine | `engine:` value | Auth |
|---|---|---|
| GitHub Copilot | `copilot` | `copilot-requests: write` (preferred) or `COPILOT_GITHUB_TOKEN` |
| Anthropic Claude | `claude` | `ANTHROPIC_API_KEY` secret, or Anthropic WIF via `id-token: write` |
| OpenAI Codex | `codex` | `OPENAI_API_KEY` (or `CODEX_API_KEY`) secret |
| Google Gemini | `gemini` | `GEMINI_API_KEY` secret |

For anything else — engine-specific model selection, custom endpoints, MCP toolsets, GitHub App auth, GHES data-residency — consult the [`gh-aw` reference](https://github.github.com/gh-aw/reference/auth/) directly. The upstream docs move fast; do not paraphrase them here.
