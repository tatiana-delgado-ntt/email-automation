# Authentication and billing

Choosing the right token for Copilot CLI in GitHub Actions is a security and billing decision — get it right once and the workflow stays stable.

## Table of contents

1. [Token options at a glance](#token-options-at-a-glance)
2. [`GITHUB_TOKEN` with `copilot-requests: write`](#github_token-with-copilot-requests-write)
3. [Personal vs organization repo billing](#personal-vs-organization-repo-billing)
4. [`COPILOT_GITHUB_TOKEN` fallback (PAT)](#copilot_github_token-fallback-pat)
5. [Token precedence inside `copilot`](#token-precedence-inside-copilot)
6. [Enabling the organization policy](#enabling-the-organization-policy)
7. [GitHub App authentication](#github-app-authentication)
8. [GHES / data residency](#ghes--data-residency)
9. [Migrating from PAT-based workflows](#migrating-from-pat-based-workflows)

## Token options at a glance

| Option | Where credentials live | Bills to | Best for |
|---|---|---|---|
| **`GITHUB_TOKEN` + `copilot-requests: write`** | Auto-minted per run, not stored | Org (org repo) / repo owner (personal repo) | Default for org repos with a Copilot subscription |
| **`COPILOT_GITHUB_TOKEN` (fine-grained PAT)** | Repo secret | The PAT owner's Copilot seat | Personal repos, or when centralized org billing is unavailable |
| **GitHub App installation token** | App private key in repo secret + variable | Whoever the app runs as | Fleet workflows across many repos; not currently valid for the Copilot inference secret itself |

The `GITHUB_TOKEN` route is preferred whenever possible — no PAT lifecycle, per-run revocation, works in forked repos and org workflows without sharing a user's token.

## `GITHUB_TOKEN` with `copilot-requests: write`

Minimal wiring in a raw workflow:

```yaml
permissions:
  contents: read
  copilot-requests: write

jobs:
  copilot:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - run: npm install -g @github/copilot
      - run: copilot --yolo -p "..."
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

`copilot-requests` currently only accepts `write` as a value. It is a Copilot-specific permission on top of the built-in `GITHUB_TOKEN` — it does not grant repo write access.

## Personal vs organization repo billing

`GITHUB_TOKEN` authenticates as a GitHub App installation (no individual user). Where the resulting AI credits are drawn from depends on the repo owner:

- **Organization-owned repo** → credits are metered directly to the org, provided the **Allow use of Copilot CLI billed to the organization** policy is enabled. User-level Copilot budgets are **not** applied (see [cost-control.md](cost-control.md)).
- **Personally-owned repo** → credits are billed to the repo owner's Copilot seat entitlements.
- **Fork of an org repo running in the fork** → billing follows the fork owner (usually a personal account); the org policy does not extend to the fork.

The org billing policy is separate from Copilot licensing. Enterprises that license seats through one org but do work in another need the **policy** in the working org, not necessarily a Copilot license.

## `COPILOT_GITHUB_TOKEN` fallback (PAT)

Use a PAT only when `copilot-requests: write` is unavailable — for example, a personal repo with no org billing, or a hardened enterprise where the policy is not yet enabled.

1. Create a fine-grained PAT at <https://github.com/settings/personal-access-tokens/new>:
   - **Resource owner**: your personal account (not an org — `Copilot Requests` is only offered on user-owned PATs).
   - **Repository access**: minimum needed (public / all / selected).
   - **Permissions → Account permissions**: `Copilot Requests: Read`.
2. Copy the token and add it as a repo secret named `COPILOT_GITHUB_TOKEN` (or `GH_TOKEN` / `GITHUB_TOKEN` if that fits the surrounding workflow — see precedence below).
3. Pass it to `copilot` via `env:` in the run step.

Fine-grained tokens are required — classic PATs, GitHub App tokens, and OAuth tokens are not accepted for Copilot inference.

## Token precedence inside `copilot`

When multiple auth env vars are set, Copilot CLI picks the first non-empty one in this order:

1. `COPILOT_GITHUB_TOKEN`
2. `GH_TOKEN`
3. `GITHUB_TOKEN`

Implication: if you set `COPILOT_GITHUB_TOKEN` (a PAT) **and** also grant `copilot-requests: write`, the PAT wins and billing lands on the PAT owner instead of the org. Do not layer both.

For `gh-aw`, the rule is inverted at the framework level: when `permissions: copilot-requests: write` is set in frontmatter, `gh-aw` **ignores** `COPILOT_GITHUB_TOKEN` for inference regardless of the CLI-level precedence.

## Enabling the organization policy

Org owner path: **Organization → Settings → Copilot → Policies → Allow use of Copilot CLI billed to the organization → Enabled**.

Notes:

- Enabled by default when the older **Copilot CLI** policy is on.
- Applies per organization — you cannot toggle it per repo.
- Takes effect immediately for new workflow runs; no propagation delay.

If disabled, workflows using `copilot-requests: write` fail at the inference step with a `403`. Fall back to `COPILOT_GITHUB_TOKEN`.

## GitHub App authentication

A GitHub App is a good fit for multi-repo automation, but has one limit for Copilot: **`COPILOT_GITHUB_TOKEN` must be a fine-grained PAT** — a GitHub App installation token is not accepted for Copilot inference today.

You can, however, use a GitHub App for the surrounding GitHub API access (creating issues, opening PRs, cross-repo reads). In `gh-aw`, wire it under `tools.github.github-app` and `safe-outputs.github-app`:

```yaml
tools:
  github:
    toolsets: [repos, issues, pull_requests]
    github-app:
      client-id: ${{ vars.APP_ID }}
      private-key: ${{ secrets.APP_PRIVATE_KEY }}
      owner: my-org
      repositories: [repo1, repo2]
```

The app token is minted at workflow start, scoped to the declared permissions and repositories, and auto-revoked at workflow end.

## GHES / data residency

For GitHub Enterprise Server or GHE Cloud with data residency, route Copilot CLI through the enterprise-specific base URL:

```yaml
env:
  GITHUB_COPILOT_BASE_URL: https://api.githubcopilot.mycompany.ghe.com
  GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

Copilot must be licensed at the enterprise level. Diagnostic errors (`Error loading models: 400 Bad Request`) usually indicate a missing enterprise license or misrouted proxy.

## Migrating from PAT-based workflows

Checklist when converting an existing `COPILOT_PAT`-based workflow to `GITHUB_TOKEN`:

- [ ] Enable **Allow use of Copilot CLI billed to the organization** in the org policy.
- [ ] Add `copilot-requests: write` to the workflow's `permissions:` block.
- [ ] Replace `env: GITHUB_TOKEN: ${{ secrets.COPILOT_PAT }}` with `env: GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}`.
- [ ] Remove `COPILOT_PAT` (or equivalent) from repo secrets **and** every workflow's `env:` block.
- [ ] Bump the install step to the current CLI (`npm install -g @github/copilot`) — older versions try to consume the PAT and fail with `401`.
- [ ] Delete unrelated Copilot env vars (`COPILOT_GITHUB_TOKEN`, `GH_TOKEN`) that would win against `GITHUB_TOKEN` via precedence.
- [ ] Trigger a run and verify billing shows up on the org's Copilot dashboard, not the PAT owner's account.
- [ ] Revoke the retired PAT from the user account that created it.

Do not skip the revocation step — a leaked PAT that is "no longer used" is still a live credential until you revoke it.
