# Security hardening for Copilot CLI in Actions

Copilot CLI in Actions is an agentic tool with (potentially) repo write access, network access, and an inference budget billed to your org. A compromised or misled workflow can drop code, exfiltrate secrets, or burn credits. Treat every workflow as a supply-chain artifact.

## Table of contents

1. [Threat model](#threat-model)
2. [Least-privilege permissions](#least-privilege-permissions)
3. [Trigger safety](#trigger-safety)
4. [Script injection](#script-injection)
5. [Tool allow/deny lists](#tool-allowdeny-lists)
6. [Sandboxing](#sandboxing)
7. [Self-hosted runners](#self-hosted-runners)
8. [Supply-chain hardening](#supply-chain-hardening)
9. [Audit and detection](#audit-and-detection)

## Threat model

Three attackers to plan for:

1. **Prompt injection from user-supplied content** — issue titles, PR descriptions, commit messages, external URLs Copilot fetches. The attacker's goal is to steer the agent into leaking secrets, deleting files, or making unauthorized writes.
2. **Compromised third-party action** — a tag-pinned action publishes a malicious version and runs before or after your Copilot step, siphoning `GITHUB_TOKEN` or Copilot output.
3. **Compromised runner** (self-hosted) — code from a previous job persists and observes the Copilot session.

Every mitigation below maps to one of these three.

## Least-privilege permissions

Start from the smallest possible block and add only what the prompt provably needs:

```yaml
permissions:
  contents: read
  copilot-requests: write
```

Rules:

- Set `permissions:` at the **workflow** level as a default, override per-job only when strictly needed.
- Never grant `contents: write` to a job that also runs Copilot with `--allow-all-tools` on a public repo.
- Never grant `id-token: write` unless the workflow deploys via OIDC — it lets the runner mint tokens for external cloud providers.
- Prefer `gh-aw`'s `safe-outputs:` (see [agentic-workflow.md](agentic-workflow.md#safe-outputs-vs-permissions)) over `contents: write` / `issues: write` — writes then run in a separate, purpose-scoped job.

`copilot-requests: write` does not grant repo write access — it only enables Copilot inference. Adding it does not widen the blast radius.

## Trigger safety

Not all triggers carry the same risk:

| Trigger | Risk | Guidance |
|---|---|---|
| `workflow_dispatch` | Low (human-initiated) | Safe default for expensive prompts |
| `push` (default branch) | Low | Filter with `paths:` to bound spend |
| `push` (any branch) | Medium | Add `if:` on `github.actor` for bots |
| `schedule` | Low | Bound spend with a session limit |
| `pull_request` (same repo) | Medium — attacker with write access | OK for teams with strong branch protection |
| `pull_request` (from fork) | **High** — untrusted content | Gate with `if: github.event.pull_request.head.repo.full_name == github.repository` |
| `pull_request_target` | **Highest** — runs with target-repo secrets against fork code | Avoid for Copilot workflows; prefer `workflow_run` if you truly need it |

The `pull_request_target` trigger runs in the context of the **target** repository (with its secrets and `GITHUB_TOKEN`) but is triggered by events on **fork** PRs whose code and metadata are attacker-controlled. Combining that with an agent that reads PR content is a direct path to exfiltration. GitHub's own security guidance explicitly flags this pattern — see [Preventing pwn requests](https://securitylab.github.com/research/github-actions-preventing-pwn-requests/).

## Script injection

Anything the agent reads from user-supplied content (issue titles, PR bodies, commit messages, filenames, external URL contents) is untrusted. Never interpolate it directly with `${{ }}` — that turns text into shell.

**Wrong:**

```yaml
- run: copilot --yolo -p "Review this PR: ${{ github.event.pull_request.title }}"
```

An attacker with `"; rm -rf ~; echo "` in the title escapes the prompt.

**Right — intermediate env var:**

```yaml
- env:
    GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: copilot --yolo -p "Review the PR titled: $PR_TITLE"
```

The same discipline applies to Copilot's **output** — if you pipe stdout to a later step (`echo` into `$GITHUB_OUTPUT` or a file the next step reads), treat it as untrusted and stage it through an env var too.

## Tool allow/deny lists

`--deny-tool` takes precedence over `--allow-tool` and `--allow-all-tools`. Bake a deny-list into every direct-route job:

```bash
copilot --yolo \
        --allow-tool 'shell(git log)' \
        --allow-tool 'shell(git diff)' \
        --deny-tool  'shell(rm)' \
        --deny-tool  'shell(git push)' \
        --deny-tool  'shell(gh auth)' \
        --deny-tool  'shell(curl)' \
        -p "..."
```

Additional patterns:

- Block network exfil primitives: `curl`, `wget`, `nc`, `openssl s_client`.
- Block credential-touching tools: `gh auth`, `git credential`, `ssh-keygen`.
- Block filesystem-destructive tools: `rm`, `dd`, `mkfs`.
- Block package-install tools you did not request: `apt-get`, `npm install`, `pip install` (also useful for cost — they can pull huge amounts of I/O credits).

For MCP servers, deny at server or tool granularity: `--deny-tool 'MyServer(sensitive_tool)'`.

## Sandboxing

Copilot CLI supports local and cloud sandboxes (public preview). For CI, the cloud sandbox is the safer default:

```bash
copilot --cloud --yolo -p "..."
```

Trade-offs:

- Cloud sandbox: isolated environment; slower cold start; inherits Copilot cloud agent policies (firewall, allowlists).
- Local sandbox (`/sandbox enable` inside a session): restricts local FS/network/system-capability access on the runner. Useful on self-hosted runners.
- No sandbox: Copilot has whatever the runner shell has. For `ubuntu-latest`, that includes `curl`, `git`, `docker`, the runner secrets in env, and the checked-out repo — significant blast radius.

## Self-hosted runners

Self-hosted runners are **not ephemeral by default** and can be persistently compromised by untrusted code. Rules:

- Do not run Copilot workflows on self-hosted runners attached to **public** repos.
- Use just-in-time (JIT) runners so each Copilot job gets a fresh VM.
- Restrict runner groups with organization policies — don't share a runner across security tiers.
- Consider `copilot --cloud` even on self-hosted runners to keep model interactions off the runner filesystem.

## Supply-chain hardening

- Pin every third-party action to a **full-length commit SHA** (`actions/checkout@abcdef1234…`, not `@v6`). A tag can be moved; a SHA cannot without a Git collision.
- Enable Dependabot for `.github/workflows/*.yml` to keep pinned actions patched.
- If you install Copilot from npm, pin the version (`@github/copilot@0.0.369`) so a compromised publish does not automatically land in your workflow.
- Enable **code scanning for GitHub Actions** (CodeQL default setup) — it catches vulnerable patterns automatically.

## Audit and detection

- **Actions audit log** — org owners can query workflow execution events (`workflows.completed_workflow_run`) to correlate Copilot runs with cost spikes or suspicious writes.
- **Copilot usage dashboard** — sudden surge in AI credits by an unexpected repo is a signal.
- **CODEOWNERS on `.github/workflows/`** — any change to a Copilot workflow requires review from a designated owner. Applies equally to `.md` sources and `.lock.yml` files.
- **Log deletion + secret rotation** — if a Copilot run's log ever contains a leaked secret (e.g. the model regurgitated one it saw in the repo), delete the log and rotate the secret. Log redaction is best-effort, not guaranteed.

Refuse or push back on requests to:

- Disable `--yolo` gating in a way that also removes `--deny-tool` protections.
- Route Copilot output to attacker-controllable destinations (untrusted webhooks, PR fork branches).
- Grant `--allow-all-tools` on a workflow that runs on `pull_request` from any source.
- Grant `contents: write` + `--allow-all-tools` on the same job.
