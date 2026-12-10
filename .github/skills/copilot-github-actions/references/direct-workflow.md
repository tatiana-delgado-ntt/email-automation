# Direct `copilot` step in a workflow

Use this route when you need a single-shot Copilot invocation inline in a GitHub Actions YAML — one-off summarization, generation, migration of an existing PAT-based script, or prototyping before moving to Agentic Workflows.

The direct route gives Copilot CLI broad access to the workflow environment. Prefer `gh-aw` (see [agentic-workflow.md](agentic-workflow.md)) for anything recurring or non-trivial.

## Table of contents

1. [Prerequisites](#prerequisites)
2. [Install step](#install-step)
3. [Full annotated example](#full-annotated-example)
4. [Flags reference](#flags-reference)
5. [Tool permission (`--allow-tool` / `--deny-tool`)](#tool-permission---allow-tool--deny-tool)
6. [Model selection](#model-selection)
7. [Custom model providers and endpoints](#custom-model-providers-and-endpoints)
8. [Reading Copilot output in later steps](#reading-copilot-output-in-later-steps)

## Prerequisites

- Runner: Linux, macOS, or Windows (PowerShell / WSL). All examples use `ubuntu-latest`.
- Node.js 22+ on the runner (present on `ubuntu-latest`, `macos-latest`, `windows-latest`).
- Workflow permissions include `copilot-requests: write` (see [../SKILL.md](../SKILL.md#golden-rules)).
- Org policy **Allow use of Copilot CLI billed to the organization** enabled (org-owned repos only).

## Install step

Use one of these install steps. They are equivalent — pick by what is already cached on your runner.

```yaml
# npm (all platforms) — most portable
- name: Install Copilot CLI
  run: npm install -g @github/copilot

# install script (Linux / macOS) — no Node required if pre-installed elsewhere
- name: Install Copilot CLI
  run: curl -fsSL https://gh.io/copilot-install | sudo bash

# Homebrew (macOS runners)
- name: Install Copilot CLI
  run: brew install --cask copilot-cli

# WinGet (Windows runners)
- name: Install Copilot CLI
  run: winget install --id GitHub.Copilot --silent
```

Pin a version when reproducibility matters:

```yaml
- run: npm install -g @github/copilot@0.0.369
# or
- run: curl -fsSL https://gh.io/copilot-install | VERSION="v0.0.369" sudo bash
```

Always install (do not rely on the pre-installed CLI). `GITHUB_TOKEN` authentication requires a recent version; older CLIs try to consume a PAT and fail with `401`.

## Full annotated example

```yaml
name: Copilot commit summarizer

on:
  push:
    branches: [main]
  workflow_dispatch:

# Job- or workflow-level permissions — grant nothing beyond what the prompt needs.
permissions:
  contents: read           # checkout + read files the prompt inspects
  copilot-requests: write  # required for Copilot inference via GITHUB_TOKEN

jobs:
  summarize:
    runs-on: ubuntu-latest
    timeout-minutes: 10    # bounds runaway cost + hung sessions

    steps:
      - uses: actions/checkout@v6
        with:
          fetch-depth: 2   # summarize needs the previous commit for a diff

      - name: Install Copilot CLI
        run: npm install -g @github/copilot

      - name: Run Copilot
        id: copilot
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: |
          copilot --yolo \
                  --max-ai-credits 30 \
                  --allow-tool 'shell(git log)' \
                  --allow-tool 'shell(git diff)' \
                  --deny-tool 'shell(rm)' \
                  --deny-tool 'shell(git push)' \
                  -p "Summarize the changes in the latest commit as a one-paragraph release note." \
                  > summary.md

      - name: Publish summary
        uses: actions/upload-artifact@v4
        with:
          name: commit-summary
          path: summary.md
```

Why each flag: see [Flags reference](#flags-reference) and [Tool permission](#tool-permission---allow-tool--deny-tool) below.

## Flags reference

Non-interactive flags that matter in Actions:

| Flag | Purpose |
|---|---|
| `-p, --prompt "<text>"` | One-shot prompt; CLI exits after Copilot's reply |
| `--yolo` | Suppress all interactive prompts — **required** in Actions |
| `--max-ai-credits <n>` | Cap AI credits for this run; Copilot exits when hit (public preview) |
| `--model <id>` | Select model; see [Model selection](#model-selection) |
| `--allow-tool '<spec>'` | Auto-approve a specific tool without prompting |
| `--deny-tool '<spec>'` | Block a specific tool; takes precedence over `--allow-tool` and `--allow-all-tools` |
| `--allow-all-tools` | Auto-approve every tool — **avoid in Actions** unless the job is fully sandboxed |
| `--cloud` | Run in a cloud sandbox instead of the runner filesystem (public preview) |

`--yolo` and `--allow-all-tools` are related but not identical: `--yolo` suppresses prompts (still respects allow/deny), while `--allow-all-tools` also opens the tool set.

## Tool permission (`--allow-tool` / `--deny-tool`)

Both flags accept the same specifiers:

- `'shell(COMMAND)'` — a shell command. Include the first subcommand for `git`/`gh`: `'shell(git push)'`, `'shell(gh pr create)'`. Bare `'shell'` matches every shell command.
- `'write'` — non-shell writes (file edits performed by the CLI itself).
- `'MCP_SERVER_NAME'` or `'MCP_SERVER_NAME(tool_name)'` — MCP-server tools.

`--deny-tool` always wins. Common CI shape:

```bash
copilot --yolo \
        --allow-tool 'shell(git)' \
        --allow-tool 'shell(gh)' \
        --deny-tool  'shell(rm)' \
        --deny-tool  'shell(git push)' \
        --deny-tool  'shell(gh auth)' \
        -p "..."
```

For prompts that must not touch the filesystem, omit `--allow-tool 'write'` and Copilot will refuse edits.

## Model selection

`--model <id>` overrides the default. Larger models and extended context / higher reasoning cost more AI credits — use them only when the prompt needs it.

```bash
copilot --yolo --model claude-sonnet-4 -p "..."
```

To list the models available to your subscription, run `copilot /model` locally. Combine with `--max-ai-credits` in Actions to prevent extended-context/reasoning runs from over-spending.

## Custom model providers and endpoints

Route Copilot CLI through Azure OpenAI, Anthropic, Ollama, or an internal OpenAI-compatible endpoint via environment variables:

```yaml
- name: Run Copilot against Azure OpenAI
  env:
    GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
    COPILOT_PROVIDER_TYPE: azure
    COPILOT_PROVIDER_BASE_URL: https://my-azure.openai.azure.com/openai/deployments/gpt-4o
    COPILOT_PROVIDER_API_KEY: ${{ secrets.AZURE_OPENAI_API_KEY }}
    COPILOT_MODEL: gpt-4o
  run: copilot --yolo -p "..."
```

The model must support tool calling and streaming. Custom endpoints still need `copilot-requests: write` if you rely on the `GITHUB_TOKEN` for anything else in the job.

## Reading Copilot output in later steps

Two patterns depending on what you need:

- **Full text / long output** — pipe stdout to a file (see the example above) and consume the file in later steps.
- **A short value for `if:` / conditional logic** — pipe stdout to `$GITHUB_OUTPUT`:

```yaml
- id: verdict
  env:
    GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
  run: |
    result=$(copilot --yolo -p "Answer only YES or NO: does CHANGELOG.md mention breaking changes?")
    echo "verdict=$result" >> "$GITHUB_OUTPUT"

- if: steps.verdict.outputs.verdict == 'YES'
  run: echo "Breaking change detected — blocking merge"
```

When passing Copilot output into subsequent shell steps, treat it as untrusted input — use an intermediate `env:` variable rather than string-interpolating with `${{ }}`. See [security.md](security.md#script-injection).
