# Cost control for Copilot CLI in Actions

Copilot CLI in Actions bills AI credits, and each credit is $0.01 USD. Left uncontrolled, a scheduled or per-push workflow can consume thousands of credits per day. **User-level Copilot budgets do not apply** when billing goes directly to the organization, so you must set controls at the workflow level, the org level, or both.

## Table of contents

1. [Layered controls](#layered-controls)
2. [Session limits — `--max-ai-credits`](#session-limits---max-ai-credits)
3. [Cost centers](#cost-centers)
4. [Model, context window, and reasoning trade-offs](#model-context-window-and-reasoning-trade-offs)
5. [Trigger discipline](#trigger-discipline)
6. [Monitoring and alerting](#monitoring-and-alerting)

## Layered controls

Pick at least one layer before enabling a workflow on a busy trigger:

| Layer | Enforcement | Best for |
|---|---|---|
| `--max-ai-credits <n>` | Per Copilot run — Copilot stops when the limit is hit | Fastest guardrail, no admin needed |
| Cost centers | Per org / group of orgs — hard budget cap | Multi-org, shared spend, chargeback |
| Model + context/reasoning choice | Structural — cheaper models cost fewer credits per turn | Long-running or high-frequency workflows |
| Trigger scoping | Structural — fewer runs = less spend | Any workflow that fires too often |
| Monitoring + alerts | Detective — post-hoc | Everything |

The first two are the only *enforcement* layers; the rest reduce cost or catch runaways.

## Session limits — `--max-ai-credits`

Currently in public preview. Caps AI credits Copilot can spend on a single non-interactive run.

```bash
copilot --yolo --max-ai-credits 30 -p "..."
```

Rules:

- Documented tip from GitHub: **> 30 credits works best** — most model calls cost more than 20 credits, so smaller limits truncate the first useful turn.
- **Soft limit**: an in-progress response completes before the session stops. Actual usage can slightly exceed the configured number.
- In non-interactive mode, hitting the limit ends the run cleanly with a stop message on stdout. Design your workflow to detect an incomplete response and either alert or retry with a larger budget.
- In interactive mode (irrelevant to Actions but useful locally), users see a `/limits set` prompt and can raise the cap.

For Agentic Workflows, `--max-ai-credits` is not a first-class frontmatter field. Set it via `engine.args` if the engine block supports arg passthrough, or wrap `copilot` in an inline run step for the same effect.

## Cost centers

Cost centers group organizations and let you attach a hard budget that applies to Copilot CLI usage billed to the org. Configure at **Enterprise → Billing → Cost centers** (enterprise-admin scope required).

Use them when:

- Multiple orgs share Copilot spend and you need chargeback.
- A single org's spend needs a *hard* cap (a session limit alone can't guarantee this — every run can hit its own cap).
- You want to reserve part of the enterprise budget for a specific team.

Cost centers are the correct answer to "how do I stop the CLI from ever costing more than $X per month across our org?" — session limits alone cannot enforce a monthly total.

## Model, context window, and reasoning trade-offs

AI credit consumption scales with:

- The model — some models cost dramatically more per turn than others.
- Context window size — the newest models offer a 1M-token extended window, which costs more.
- Reasoning level — higher reasoning consumes more credits before the first token.

For CI workflows, prefer:

- The default model unless you have proof a larger one is required.
- The regular context window (not extended 1M).
- The default reasoning level.

Set the model explicitly in Actions so a change to the account default does not silently shift cost:

```bash
copilot --yolo --model <cheaper-model-id> --max-ai-credits 30 -p "..."
```

Model IDs available to your subscription can be listed with `copilot /model` locally.

## Trigger discipline

Trigger choice is the biggest structural lever on cost. Rank order for Copilot workflows:

1. **`workflow_dispatch`** — cheapest by far, human-initiated.
2. **`schedule` at a low frequency** (daily, weekly) — bounded, easy to reason about.
3. **`push` on a specific branch** with `paths:` filters — bounded to relevant changes.
4. **`pull_request` from the same repo** — one run per PR + push, tightly scope with `paths:`.
5. **`push` to any branch, `pull_request` from forks, `pull_request_target`** — unbounded and hazardous. Use only with strict `if:` gating and a session limit.

Combine with `concurrency:` to auto-cancel superseded runs so rapid pushes do not stack Copilot invocations:

```yaml
concurrency:
  group: copilot-${{ github.ref }}
  cancel-in-progress: true
```

## Monitoring and alerting

- **Copilot usage dashboard** — org owners can inspect Copilot CLI spend over time at **Organization → Copilot → Usage**. Not real-time — expect delay.
- **GitHub Actions usage** — sudden cost spikes usually correlate with a runaway workflow; check **Insights → Actions → Usage**.
- **Cost-center budget alerts** — configure email alerts at 50 %, 75 %, 90 % of the monthly budget so runaway spend surfaces before it exhausts the cap.
- **Session-limit exit signal** — parse the CLI stdout for the "session limit reached" message and emit a repo notification (issue, Slack webhook) so the team sees when a prompt is being truncated.

None of these prevent cost — they surface it early enough that you can respond. Combine with `--max-ai-credits` and a cost center for defense in depth.
