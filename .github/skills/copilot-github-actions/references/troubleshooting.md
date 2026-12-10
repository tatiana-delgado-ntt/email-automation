# Troubleshooting Copilot CLI in Actions

Symptom → likely cause → fix. Check items top-down; earlier entries are more common.

## Auth failures

| Symptom | Likely cause | Fix |
|---|---|---|
| `401 Unauthorized` at the inference step | Old Copilot CLI version | Reinstall the latest (`npm install -g @github/copilot`). `GITHUB_TOKEN` auth requires a recent CLI. |
| `403 Forbidden` at `/copilot_internal/v2/token` | `copilot-requests: write` missing | Add the permission at workflow or job level. |
| `403 Forbidden` even with the permission set | Org policy **Allow use of Copilot CLI billed to the organization** is disabled | Enable the policy (org owner: **Copilot → Policies**). |
| `403 "Resource not accessible by personal access token"` | Fine-grained PAT missing `Copilot Requests: Read` | Regenerate the PAT with `Account permissions → Copilot Requests: Read`, owned by a **personal** account. |
| `Error: Personal access token required` | Workflow still passes a PAT with insufficient scopes | Remove the PAT env var; use `secrets.GITHUB_TOKEN` and grant `copilot-requests: write`. |
| Copilot ignores `copilot-requests: write` | `COPILOT_GITHUB_TOKEN` also set — precedence wins | Remove `COPILOT_GITHUB_TOKEN` from the env / secrets when using the token route. |
| `Error loading models: 400 Bad Request` (GHES) | Copilot not licensed at enterprise level, or proxy misrouted | Follow the [Copilot on GHES prerequisites](https://github.github.com/gh-aw/troubleshooting/common-issues/#copilot-engine-prerequisites-on-ghes). |

## Runtime failures

| Symptom | Likely cause | Fix |
|---|---|---|
| Step hangs indefinitely | Missing `--yolo` — Copilot is waiting for interactive confirmation | Add `--yolo`. Combine with `-p "<prompt>"` for one-shot mode. |
| Step exits immediately with no output | Prompt missing (`-p` not passed) | Pass `-p "..."` or pipe a prompt via stdin. |
| `EACCES: permission denied` on `npm install -g` | Runner requires elevated install for global packages | Use `sudo npm install -g @github/copilot` or the install script with `sudo`. |
| Copilot refuses every tool call | `--deny-tool` catching too much (`shell` matches everything) | Narrow the deny list — use `'shell(rm)'` instead of `'shell'`. |
| `Error: unknown flag --max-ai-credits` | CLI version too old (session limits are a recent addition) | Reinstall the latest CLI. |
| Prompt cut off mid-response | `--max-ai-credits` hit — soft limit reached | Raise the limit, or design the workflow to detect + retry. |

## Billing surprises

| Symptom | Likely cause | Fix |
|---|---|---|
| Credits billed to a user, not the org | `COPILOT_GITHUB_TOKEN` (PAT) in use — precedence wins over `GITHUB_TOKEN` | Remove the PAT env var. Verify `permissions: copilot-requests: write` is set. |
| Credits billed to fork owner, not upstream org | Workflow ran in the fork | Do not run Copilot workflows on fork PRs. Restrict with `if: github.event.pull_request.head.repo.full_name == github.repository`. |
| Higher credit usage than expected | Extended context window / higher reasoning enabled by default on the account | Set the model explicitly (`--model`) so account defaults don't silently shift cost. See [cost-control.md](cost-control.md#model-context-window-and-reasoning-trade-offs). |
| Credits exceed `--max-ai-credits` value | Soft limit — an in-progress response completes before session ends | Expected behaviour. If a hard cap is required, use a cost center. |
| Runaway spend on `push`-triggered workflow | Every push triggers a full Copilot run and multiple pushes stack | Add `concurrency:` with `cancel-in-progress: true`. Consider `paths:` filters. |

## Agentic Workflows (`gh-aw`) failures

| Symptom | Likely cause | Fix |
|---|---|---|
| `gh aw compile` fails on a `.md` change | Frontmatter YAML invalid | Run `gh aw compile --verbose`. Common issues: missing `---` fences, tabs in YAML, unquoted values with `:`. |
| `.lock.yml` out of sync with `.md` after PR | Author edited `.md` but did not commit the recompiled lock | Recompile locally (`gh aw compile`), commit both files. |
| `gh aw run` cannot find the workflow | Workflow name mismatch or not yet pushed | Use `gh aw status` to list registered workflows. Push the `.lock.yml` before running. |
| Safe output produces no side effect | Permission missing in `permissions:` block | Add the write permission for that resource (`issues: write`, `pull-requests: write`) — safe outputs mint per-job tokens but still need the top-level grant. |
| `COPILOT_GITHUB_TOKEN` ignored despite being set | `permissions: copilot-requests: write` is present in frontmatter — `gh-aw` overrides the PAT | Expected. If you need PAT auth, remove `copilot-requests: write` from the frontmatter. |

## Where to look next

- Full auth error list: [`gh-aw` auth troubleshooting](https://github.github.com/gh-aw/reference/auth/#troubleshooting-auth-errors)
- CLI installation issues: [Installing GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/install-copilot-cli)
- License / inference access: [Copilot License or Inference Access Issues](https://github.github.com/gh-aw/troubleshooting/common-issues/#copilot-license-or-inference-access-issues)
- Original announcement: [Copilot CLI no longer needs a PAT in GitHub Actions](https://github.blog/changelog/2026-07-02-copilot-cli-no-longer-needs-a-personal-access-token-in-github-actions/)
