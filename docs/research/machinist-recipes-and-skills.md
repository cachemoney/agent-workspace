# Research Report: Unadopted Machinist Recipes, Homelab GitOps/CI Overlap, and Headless Matt Pocock Skills

**Date:** 2026-12-29  
**Ticket:** [cachemoney/agent-workspace#38](https://github.com/cachemoney/agent-workspace/issues/38) (Parent: [#35](https://github.com/cachemoney/agent-workspace/issues/35), Blocking: [#41](https://github.com/cachemoney/agent-workspace/issues/41))  
**Scope:** Primary-source inventory across `repositories/machinist` (`9e9b52cf`), `cachemoney/homelab-infra`, `cachemoney/tools`, `cachemoney/agent-skills`, `cachemoney/picture-book-studio`, `cachemoney/misc`, workspace skills (`.agents/skills/`, `skills/`, `repositories/agent-skills/`), and pinned Pi `1.12.0` docs.

---

## Executive Summary

1. **Unadopted upstream Machinist recipes (`rsi-observe`, `ship-and-deploy`, `staged-deploy`, `release-cut`):**
   - `rsi-observe` + `examples/automations/rsi-nightly.md` fits the homelab factory's observe-mode posture (`github.auto_merge: false`), **but cannot be dropped in verbatim**: `homelab-infra`'s `default` pipeline already defines `verify`, `review`, and `revise` steps, so `rsi-observe.yaml`'s `after: implement` insertions for `review` and `revise` would fail `factory.Load` validation (`docs/factory.md` forbids `before:`/`after:` when overriding existing step names). Additionally, `machinist-factory-automations` is currently an empty ConfigMap in `homelab-infra/gitops/platforms/machinist/kustomization.yaml`, and `rsi-nightly.md` is hardcoded to `owainlewis/machinist`.
   - `ship-and-deploy` + `staged-deploy` + `release-cut` require a dedicated runner advertising `runs_on: [deploy]` plus custom `factory/scripts/deploy.sh` and `smoke-test.sh`. Today's `homelab-infra` cluster runner (`runner-configmap.yaml`) advertises **no `labels:`** and has no deploy credentials separate from coding agents.
2. **Overlap with existing homelab GitOps/CI:**
   - **Flux CD** (`gotk-sync.yaml`: 1m `GitRepository` poll, 10m `Kustomization` reconcile with `prune: true`) already deploys `cachemoney/homelab-infra`. **GitHub Actions** (`build-images.yml`, `daily-update.yml`) already builds/pushes digest-pinned amd64 GHCR images. `ship-and-deploy` / `staged-deploy` would duplicate Flux/GHA unless used strictly for non-Flux targets or manual `release-cut` approval workflows.
   - **`cachemoney/picture-book-studio`** already has a complete CI-gated CD pipeline (`.github/workflows/ci.yml` + `deploy.yml` deploying immutable `sha-<40>` tags over forced-command SSH to `root@192.168.1.54` on `[self-hosted, picture-book]`). `staged-deploy` duplicates that pipeline, though `release-cut` could optionally wrap manual versioned tags if ever needed.
   - **`cachemoney/tools`**, **`cachemoney/agent-skills`**, and **`cachemoney/misc`** have **CI-only** workflows (`ci.yml`) with no continuous deployment pipeline in GitHub Actions or Flux.
3. **Headless Matt Pocock / workspace skills & discovery gaps:**
   - The workspace installs **39 Matt Pocock skills** in `.agents/skills/` (per `skills-lock.json`) and **2 custom UI skills** in `repositories/agent-skills/skills/` (`grill-with-docs-ui`, `wayfinder-ui`). Note: **`write-a-prd` and `prd-to-issues` are not installed** in this workspace; their equivalents are `to-spec` and `to-tickets`.
   - Only **9 skills** are genuinely **AFK-headless** out of the box (with minor prompt-framing caveats for `code-review` and `prototype`), **11 skills** are **gate-assisted** (require pre-agreed seams, `gate:` sign-off, or non-interactive scoping), and **21 skills** are **interactive-HITL-only** (interview/grilling, browser UI, teaching, handoff, or writing-workshop flows; note `triage`'s read-only gather/verify subset can be gate-assisted).
   - **Three critical runtime discovery traps** were verified in primary sources:
     1. **Machinist does NOT bundle `.agents/skills/` or `.claude/skills/`.** `internal/factory/factory.go:550-553` only bundles `agents/*.md`, `prompts/*.md`, and `scripts/*` (4 MiB total cap). Skills must live inside the target repository or be embedded in factory `agents/*.md`/`prompts/*.md`.
     2. **Pi `1.12.0` silently skips `.agents/skills/` and `.pi/skills/` in headless `--print` mode** unless `--approve` (`-a`) or `defaultProjectTrust: "always"` is set! `homelab-infra/images/machinist-runner/config/pi/settings.json` sets neither, `bin/pi` does not pass `--approve`, and `kuberunner` mounts a fresh `emptyDir` over `/home/agent` (so `~/.pi/agent/trust.json` never exists).
     3. **Claude Code does NOT scan `.agents/skills/`** (only `.claude/skills/`). In `cachemoney/agent-workspace`, `.claude/skills/` and `.opencode/skill/` only symlink `grill-with-docs-ui` and `wayfinder-ui` — none of the 39 Matt Pocock skills. Across connected repos, only `picture-book-studio` and `misc` have `.agents/skills/` committed; `homelab-infra`, `tools`, and `agent-skills` have none.

---

## 1. Unadopted Upstream Machinist Recipes

All upstream recipes live in `repositories/machinist/examples/pipelines/` and are documented in `repositories/machinist/docs/pipelines.md` and `repositories/machinist/docs/factory.md`. The fork's current `HEAD` is `9e9b52cfcaff5c862e0a43f45d2f0bbde0116415`, whereas `homelab-infra/images/machinist-runner/Dockerfile` currently pins `MACHINIST_COMMIT=55596de92d8c5bed2f245d55d990490f6993b9bd` (updated by `daily-update.yml`).

`homelab-infra/gitops/platforms/machinist/factory/factory.yaml` currently defines 6 pipelines (`default`, `opencode`, `claude`, `codex`, `infra-gated`, `meta-submodules`) using `schema_version: "1"` and `agent_defaults: { harness: pi }`. None of the four recipes below are adopted yet.

### 1.1 `rsi-observe` (+ `examples/automations/rsi-nightly.md` & `RSI.md`)

**Primary sources:**
- `repositories/machinist/examples/pipelines/rsi-observe.yaml` (lines 1–40)
- `repositories/machinist/examples/automations/rsi-nightly.md` (lines 1–15)
- `repositories/machinist/RSI.md` (lines 1–63)
- `repositories/machinist/.agents/skills/self-improvement/SKILL.md` (lines 1–34)
- `repositories/machinist/examples/factory/scripts/{review,revise,publish,merge-gate}.sh`
- `repositories/machinist/examples/factory/agents/{review,revise,publish,merge-gate}.md`

| Field | Value |
| --- | --- |
| `extends` | `default` |
| `runs_on` | None (matches any runner) |
| `inputs:` | None |
| `timeout` | Inherited from `default` (`60m` upstream; `50m` in `homelab-infra`) |
| `on_merge` | None |
| Companion files | `factory/automations/rsi-nightly.md` (adapted per repo); `RSI.md` and `.agents/skills/self-improvement/SKILL.md` referenced by prompt |

**Exact steps added/overridden on upstream `default` (`checkout`, `implement`, `publish`, `merge-gate`, `merge`):**

| Step | Placement | Timeout | Command / Script | Behavior |
| --- | --- | --- | --- | --- |
| `review` | `after: implement` | `15m` | Conditional `review.sh` | Runs only if `git rev-list --count "${MACHINIST_BASE_REF:-origin/HEAD}..HEAD" > 0`. `review.sh` removes stale `$MACHINIST_DIR/review.json`, runs `machinist agent review`, validates with `machinist verdict`. |
| `revise` | `after: implement` | default | Conditional `revise.sh` | Runs only if `$MACHINIST_DIR/review.json` exists. `revise.sh` checks `verdict = revision_needed`, runs `machinist agent revise`, moves `review.json` → `first-review.json`, re-runs `machinist agent review` + `machinist verdict`. |
| `label-rsi` | `after: publish` | default | Inline `gh label create` + `gh pr edit` | If commits ahead > 0, creates `RSI` label (`#0E8A16`, best-effort `\|\| true`) and runs `gh pr edit "$MACHINIST_BRANCH" --add-label RSI`. |
| `merge` | override | inherited (`5m`) | `MACHINIST_AUTO_MERGE=false machinist merge --require-gate` | Always leaves PR open for human review even when `github.auto_merge: true`. Requires both accepted `review.json` and valid `merge-gate.json` (omits `--without-review`). |

**Automation front matter (`examples/automations/rsi-nightly.md`):**
```yaml
schedule: "0 3 * * 1-5"
timezone: UTC
repo: owainlewis/machinist
pipeline: rsi-observe
```
Prompt instructs the agent to: (1) stay on `$MACHINIST_BRANCH` without pushing/opening PRs/merging; (2) verify baseline checks (`just check` or explicit Python/npm/Go commands); (3) inspect recent `RSI` PRs via `gh pr list --label RSI --state all --limit 10` and pick an underrepresented pillar from `.agents/skills/self-improvement/SKILL.md` (7 pillars: Correctness & Reliability, Security & Trust Boundaries, Speed & Resource Efficiency, UX & Craft, Onboarding/Deployments/Docs, Test Coverage Depth, Structural Simplicity), skipping browser-requiring UI edits on headless runners; (4) apply 1 bounded high/medium-impact fix passing all 5 Selection criteria or leave 0 commits + audit summary in `$MACHINIST_DIR/result.md`; (5) measure before editing for perf/coverage; (6) re-run checks and commit with Conventional Commits; (7) never weaken checks, break schemas/APIs, or deploy.

**Secrets / env & `config.yaml` prerequisites:**
- `GH_TOKEN` (from GitHub App installation token or runner Secret) with `issues: write`, `pull_requests: write`, `contents: write` (to create/apply `RSI` label and inspect PRs). `homelab-infra`'s GitHub App (`id: 6425073`, `config.yaml`) already documents these permissions.
- `github.repositories` must contain the target automation `repo`.
- Works with either `github.auto_merge: true` or `false` (`MACHINIST_AUTO_MERGE=false` overrides per pipeline).
- **No auto-pause on consecutive failures:** `RSI.md:62` explicitly warns that Machinist does not auto-pause failing scheduled automations; operators must pause manually after 2 consecutive failed/unmerged runs.

**Compatibility delta vs. `homelab-infra`:**
- **Step collision:** `homelab-infra/gitops/platforms/machinist/factory/factory.yaml` `default` already contains `checkout`, `implement`, `verify`, `review`, `revise`, `publish`, `merge-gate`, `merge`. Copying upstream `rsi-observe.yaml` verbatim would fail `factory.Load` because `before:`/`after:` is only permitted on *new* steps, not existing step names (`repositories/machinist/docs/factory.md`, "Extending pipelines"). In `homelab-infra`, `rsi-observe` only needs to guard `review`/`revise` for zero-commit ticks (or keep `verify`/`review`/`revise` and add `label-rsi` `after: publish` + `MACHINIST_AUTO_MERGE=false machinist merge --require-gate`).
- **Automations ConfigMap:** `homelab-infra/gitops/platforms/machinist/kustomization.yaml` declares `machinist-factory-automations` with **no `files:`** yet, though `sync-factory.py` (`FACTORY_SUBDIRS = ("agents", "prompts", "scripts", "automations")`) and `deployment.yaml` (mounted at `/etc/machinist/gitops/automations`) are already wired for it.
- **No `RSI.md` / `self-improvement` skill:** Target repos in `cachemoney/*` do not carry `owainlewis/machinist`'s `RSI.md` or `.agents/skills/self-improvement/SKILL.md`.
- **No browser in runner image:** `homelab-infra/images/machinist-runner/Dockerfile` installs `typst`, `ghostscript`, `poppler-utils`, `go`, `gh`, `uv`, `node`, `python3`, `ripgrep`, `shellcheck`, `jq` — **no Playwright/Chromium**, matching `rsi-nightly.md` step 3's warning to skip browser-requiring Web UI changes.

---

### 1.2 `ship-and-deploy` + `staged-deploy`

**Primary sources:**
- `repositories/machinist/examples/pipelines/ship-and-deploy.yaml` (lines 1–14)
- `repositories/machinist/examples/pipelines/staged-deploy.yaml` (lines 1–46)
- `repositories/machinist/docs/pipelines.md` (lines 95–111)
- `repositories/machinist/docs/factory.md` (lines 396–470)

#### `ship-and-deploy.yaml`
| Field | Value |
| --- | --- |
| `extends` | `default` |
| `runs_on` | Inherited (none) |
| `inputs:` | None |
| `steps:` | Inherited verbatim from `default` |
| `on_merge:` | `{ pipeline: staged-deploy, vars: { environment: staging } }` |

Triggers an independent, idempotent child job of `staged-deploy` once the PR transitions to merged (auto-merged or human-merged), passing `MACHINIST_PARENT_JOB_ID` and `MACHINIST_MERGE_SHA` (works for merge commits, squash merges, and rebase merges). Does not fire if the PR stays open, closes unmerged, was never opened, or the parent job was `cancelled`.

#### `staged-deploy.yaml`
| Field | Value |
| --- | --- |
| `extends` | None (standalone) |
| `runs_on` | `[deploy]` |
| `timeout` | `30m` (time spent paused at `gate:` does not consume `timeout`) |
| `inputs:` | `environment` (optional, `default: staging`, injected as `$MACHINIST_INPUT_ENVIRONMENT`) |
| Extra scripts needed | `factory/scripts/deploy.sh` and `factory/scripts/smoke-test.sh` (not shipped upstream — must be authored) |
| Agent prompts used | **None** (pure shell + human gate) |

**Exact steps:**

| Step | Timeout | Command / Gate | Notes |
| --- | --- | --- | --- |
| `checkout` | `5m` | `checkout.sh && git checkout --detach "${MACHINIST_MERGE_SHA:-origin/HEAD}"` | Pins exact merged commit |
| `deploy-staging` | `10m` | `deploy.sh "$MACHINIST_INPUT_ENVIRONMENT"` | Requires user-supplied `deploy.sh` |
| `smoke-staging` | `5m` | `smoke-test.sh "$MACHINIST_INPUT_ENVIRONMENT" > "$MACHINIST_DIR/smoke.md"` | Output captured as gate details (max `64 KiB`, regular file, no symlinks) |
| `approve-production` | gate `24h` | `message: Promote this release to production?`, `details: smoke.md` | Checkpoints workspace (max `4 MiB`), frees runner slot, moves job to `waiting`. Safe for automations because `timeout: 24h` is set. |
| `deploy-production` | `10m` | `deploy.sh production` | Resumes on any runner matching `runs_on: [deploy]` against pinned commit |
| `smoke-production` | default | `smoke-test.sh production` | Post-promotion verification |

**Secrets / env & `config.yaml` prerequisites:**
- Dedicated runner(s) advertising `labels: [deploy]` in `runner.yaml`, holding deployment credentials isolated from coding runners (`docs/runners.md:70-82`).
- `homelab-infra/gitops/platforms/machinist/runner-configmap.yaml` currently configures **no `labels:`** and mounts only `machinist-agent` Secret (CLIProxyAPI, Archestra MCP, `GH_TOKEN`). A `runs_on: [deploy]` job would stay queued indefinitely until a deploy-labeled runner is added.
- Note on `machinist-agents` isolation: `docs/runners.md:190` notes Kubernetes runners take any job matching their advertised `runs_on` labels, and `internal/kuberunner/connector.go` mounts the single configured `kubernetes.secret` into every spawned Job — so isolating deploy credentials requires a separate runner daemon/namespace/Secret.
- `server.public_url` (optional, already set to `https://machinist.home.mezmo.dev` in `homelab-infra`) populates child job `source_url` links.
- No cycle allowed across `trigger:` / `on_merge:` graph (checked at load/reload).

---

### 1.3 `release-cut`

**Primary sources:**
- `repositories/machinist/examples/pipelines/release-cut.yaml` (lines 1–41)
- `repositories/machinist/docs/pipelines.md` (lines 113–133)
- `repositories/machinist/docs/factory.md` (lines 285–325)

| Field | Value |
| --- | --- |
| `extends` | None (standalone) |
| `runs_on` | None |
| `timeout` | `30m` |
| `inputs:` | `release_tag` (**required**, no `default:`, `$MACHINIST_INPUT_RELEASE_TAG`); `environment` (optional, `default: staging`, `$MACHINIST_INPUT_ENVIRONMENT`) |
| Agent prompts used | **None** (pure shell + human gate + `trigger:`) |
| Downstream dependency | `staged-deploy` pipeline must exist in `factory.yaml` |

**Exact steps:**

| Step | Timeout | Command / Gate / Trigger | Notes |
| --- | --- | --- | --- |
| `checkout` | `5m` | `checkout.sh` | Standard clone/branch |
| `prepare-release` | `10m` | Writes header + `git log -n 20 --oneline` to `$MACHINIST_DIR/release-notes.md` | Pure demo; does not create git tags, GitHub releases, or changelogs |
| `approve-release` | gate `24h` | `message: Cut this release and start staged-deploy?`, `details: release-notes.md` | Pauses with `release-notes.md` |
| `start-deploy` | — | `trigger: staged-deploy` | Sandbox-safe: runner records trigger and reports to control plane at run end; forwards matching parent input (`environment`) |

**Secrets / env & `config.yaml` prerequisites:**
- Because `release_tag` has no `default:`, `release-cut` **cannot** be assigned to `server.default_pipeline`, `linear.pipeline`, or `github_issues.pipeline` (returns load error / `400 Bad Request` if callers omit `vars.release_tag`).
- Callers must supply `vars: { release_tag: "vX.Y.Z" }` via Web UI **New job**, `POST /machinist/run`, MCP `run_job`, or automation front matter.
- Input constraints: `^[a-z][a-z0-9_]*$`, UTF-8, no NUL bytes, max `1024` bytes; `repo` is reserved.
- Upstream recipe does **not** actually push a git tag or publish a GitHub Release; `prepare-release` only writes `release-notes.md`. Using it for real releases requires extending `prepare-release` (and granting `GH_TOKEN` tag/release rights — note `contents: write` already exists on App `6425073`).

---

## 2. Overlap with Existing Homelab GitOps / CI

Every repository listed in `homelab-infra/gitops/platforms/machinist/config.yaml` (`github.repositories`) was inspected via `gh api`:

| Repository | GitHub Actions Workflows | Current Deploy Mechanism | `ship-and-deploy` / `staged-deploy` | `release-cut` |
| --- | --- | --- | --- | --- |
| `cachemoney/homelab-infra` | `ci.yml` (`tofu` validate/fmt, `ansible-lint`, `kustomize`+`kubeconform`, `sops` decrypt fixture, `pytest` contracts, `shellcheck`); `build-images.yml` (push to `main` touching `images/**`, builds 7 amd64 GHCR images with digest output); `daily-update.yml` (cron `0 9 * * *` resolves exact `t3code`, `opencode`, `machinist`, `pi` versions, builds/smokes, opens auto-merged standing `daily-update` PR with updated digest pins) | **Flux CD** (`gitops/clusters/homelab/flux-system/gotk-sync.yaml`: polls `main` every `1m0s`, reconciles `./gitops/clusters/homelab` every `10m0s`, `prune: true`). `sync-factory.py` sidecar reloads Machinist ConfigMaps in place. | **Duplicates Flux & GHA.** Merging to `main` already triggers Flux reconciliation and image builds. Adding `staged-deploy` would create a second deploy authority and require cluster-admin credentials inside a runner Secret (violating ADR 0013 / `merge-policy.md` boundaries). | **No current fit** (no versioned releases; images are digest-pinned per commit/daily channel). |
| `cachemoney/picture-book-studio` | `ci.yml` (self-hosted `[self-hosted, picture-book]`: `npm run build/lint/typecheck/test/test:e2e`, typst `0.15.1` pin check, builds `Dockerfile.app`/`Dockerfile.worker`, smoke-tests migration + `/health` + worker ready line); `deploy.yml` (`workflow_run` on CI success for `main` + `workflow_dispatch` with optional `sha-<40>` redeploy tag); `ghcr-cleanup.yml`; `runner-sweep.yml` | **GitHub Actions CD** (`deploy.yml`): builds/pushes `sha-<40>` + `:main` to GHCR, then SSHes with `secrets.PBS_DEPLOY_SSH_KEY` to forced command `/usr/local/bin/pbs-deploy` on `root@192.168.1.54` (no staging environment). | **Duplicates `deploy.yml`.** Only adds value if a separate staging environment + human promotion gate is desired *before* production — and even then, keeping staging/prod promotion inside GHA avoids duplicating `PBS_DEPLOY_SSH_KEY` into a Machinist deploy runner. | **Marginal value:** `deploy.yml` already supports `workflow_dispatch` rollback/redeploy by `image_tag: sha-<40>`, not semver tags. |
| `cachemoney/tools` | `ci.yml` (matrix: `aihero-dl`, `fortune-clean`, `kdp-books`, runs `uv sync --locked && uv run pytest -q` on `ubuntu-latest`) | **None** (CI-only CLI/Python tools monorepo). | **No deploy target** (`staged-deploy` has nothing to deploy). | **Low/potential niche:** Only adds value if a maintainer wants gated semver tag/release-note cuts across modules. |
| `cachemoney/agent-skills` | `ci.yml` (`npm ci && npm run test:unit` on `ubuntu-latest`) | **None** (CI-only skills catalog consumed via submodule/symlink). | **No deploy target.** | **Low/potential niche:** Same as `tools` — only useful if cutting versioned releases/changelogs. |
| `cachemoney/misc` | `ci.yml` (`align-workspace.py --check`, `actionlint`, `npm run typecheck`, `pytest` contract tests with private `homelab-infra` submodule via `SUBMODULE_READ_TOKEN` on `ubuntu-latest`) | **None** (CI-only meta-workspace). | **No deploy target.** | **Not applicable** (meta-repo tracking submodules). |

**Bottom line on overlap:** None of the five connected repos currently needs `ship-and-deploy` or `staged-deploy`. `homelab-infra` is owned by Flux CD + `build-images.yml` + `daily-update.yml`, `picture-book-studio` is owned by `deploy.yml`, and the other three repos have no deployment target. `rsi-observe` (adapted to `homelab-infra`'s existing `default` pipeline) is the only upstream recipe with immediate non-duplicative value across the connected repos.

---

## 3. Headless-Suitable Matt Pocock / Workspace Skills & Discovery Verification

### 3.1 Inventory Scope Note

- `skills-lock.json` locks **39 Matt Pocock skills** (`mattpocock/skills`) installed directly into `.agents/skills/`.
- `repositories/agent-skills/skills/` defines **2 custom UI skills** (`grill-with-docs-ui`, `wayfinder-ui`), symlinked from `skills/` (and `wayfinder-ui` is also symlinked from `.agents/skills/wayfinder-ui`).
- **`write-a-prd` and `prd-to-issues` do not exist** anywhere in `skills-lock.json` or `.agents/skills/`. The installed equivalents are **`to-spec`** and **`to-tickets`**.

### 3.2 Classification Criteria

- **AFK-headless:** Can run end-to-end inside a Machinist step with zero human prompts, no local browser UI, and no unanswerable decisions (may note minor prompt framing needed to suppress optional "ask the user" branches).
- **Gate-assisted:** Can run non-interactively **if** paired with a Machinist `gate:` step, pre-approved seams/inputs in the job prompt, or an explicit follow-up human step (e.g., `to-spec` → `gate:` → `implement-spec`).
- **Interactive-HITL-only:** Fundamentally depends on multi-turn user interviews/grilling, live browser UI interaction, human teaching/coaching, or session handoffs that make no sense inside an ephemeral headless pod.

### 3.3 Complete Skill Classification Table (41 Skills)

#### A. Engineering, Misc & Routing Skills (24 skills)

| Skill | `dmi` | Class | Primary-Source Basis (`SKILL.md`) |
| --- | :---: | --- | --- |
| `research` | `false` | **AFK-headless** | Investigates primary sources and writes a single cited Markdown file; zero user prompts. (Subagent optional if harness lacks delegation.) |
| `resolving-merge-conflicts` | `false` | **AFK-headless** | Reads conflict state + primary sources, resolves hunks, runs automated checks, commits. Aligns directly with Machinist PR Steward conflict retries. |
| `pr` | `false` | **AFK-headless** | Template for PR body (`Summary`, `Evidence`, `Merge Danger`). Zero user prompts; overlaps with `factory/agents/publish.md`. |
| `domain-modeling` | `false` | **Gate-assisted** | Passive glossary/ADR edits work headless, but active mode challenges terms and "offers ADRs" in conversation; best used with explicit instructions or a PR review gate. |
| `codebase-design` | `false` | **AFK-headless** | Pure shared design vocabulary reference (`module`, `interface`, `depth`, `seam`, `adapter`, `leverage`, `locality`); zero user prompts. |
| `prototype` | `false` | **AFK-headless** | Builds a throwaway prototype to answer a design question; can run headless when the question is pinned in the prompt (typically reviewed via PR or `gate:`). |
| `migrate-to-shoehorn` | `false` | **AFK-headless** | Mechanical TypeScript test migration replacing `as` with `@total-typescript/shoehorn`; zero user prompts. |
| `setup-pre-commit` | `false` | **Gate-assisted** | Configures Husky/lint-staged; no interview required, but modifies repo tooling/hooks and warrants human PR review (merge-gate would flag). |
| `setup-ts-deep-modules` | `true` | **Gate-assisted** | Wires `dependency-cruiser` into TS repos; deterministic once scope is given, but `dmi: true` (must be invoked explicitly by prompt). |
| `git-guardrails-claude-code` | `false` | **Interactive-HITL-only** | Explicitly "Ask the user" to choose hook scope/commands; targets local interactive Claude Code hooks, not ephemeral pods. |
| `code-review` | `false` | **AFK-headless** *(with caveat)* | Two-axis (`Standards` + `Spec`) diff review via parallel subagents. Needs fixed point + spec ref in prompt (otherwise falls back to "ask the user"). Note: Machinist's `review` step uses a single-agent `review.json` contract (`verdict`, `findings`), so wrapping `code-review` needs an adapter or prompt tweak. |
| `tdd` | `false` | **Gate-assisted** *(or AFK if seams pre-agreed)* | Explicitly requires: *"Test only at pre-agreed seams... confirm them with the user. No test is written at an unconfirmed seam."* Works headless **only** if the ticket/plan/`gate:` pre-specifies seams. |
| `diagnosing-bugs` | `false` | **Gate-assisted** | Phases 1–2/4–6 are headless-friendly, but Phase 3 shows ranked hypotheses to the user (*"proceed with your ranking if the user is AFK"* — explicitly AFK-tolerant!) and step 10 (`hitl-loop.template.sh`) or missing repro loop stops to ask the user. |
| `implement` | `true` | **Gate-assisted** | Fetches ticket/spec, calls `tdd` at pre-agreed seams, runs checks, calls `code-review`, commits. Works headless when ticket is unambiguous and seams are pre-supplied (`dmi: true`). |
| `implement-spec` | `true` | **Gate-assisted** | Orchestrates fresh implementer subagents over a spec/ticket DAG on an integration branch, runs `code-review`, opens PR. Requires harness subagent delegation + worktree support and pre-approved spec/tickets (`dmi: true`). |
| `to-spec` | `true` | **Gate-assisted** | States *"no interview, just synthesis"*, **but** step 2 says *"Check with the user that these seams match their expectations"* before publishing with `ready-for-agent`. Fits a `plan`/`spec` step followed by a `gate:` step before `to-tickets` or `implement`. |
| `to-tickets` | `true` | **Gate-assisted** | Step 4 is *"Quiz the user"* on granularity and blocking edges before step 5 publishes issues. Needs a `gate:` approval step before creating tracker issues. |
| `triage` | `true` | **Interactive-HITL-only** *(read-only verify/brief subset is Gate-assisted)* | Full flow waits for maintainer direction, grills if needed, and asks before quick overrides. Only the read-only gather/redundancy/reproduction verification subset is safe headless (posting draft triage notes). |
| `improve-codebase-architecture` | `true` | **Interactive-HITL-only** *(scan phase could be Gate-assisted)* | Generates HTML report with `open`/`xdg-open` + Tailwind/Mermaid CDN, then enters a mandatory **grilling loop** (`grilling` + `domain-modeling`). Headless runner has no browser and cannot grill. |
| `retro` | `true` | **Gate-assisted** | Reads session logs and outputs prioritized environment improvement candidates (navigation, checks, standards, tool economy). Can run headless as a report generator (e.g., paired with RSI), though it expects a human to accept changes. |
| `wayfinder` | `true` | **Interactive-HITL-only** | Plans multi-session efforts via interviewing/grilling users one decision ticket at a time. (Individual *research* child tickets like #38 can run headless once scoped!) |
| `wizard` | `false` | **Interactive-HITL-only** | Generates an interactive bash wizard for steps only a human can perform; asks the user about environment details. |
| `setup-matt-pocock-skills` | `true` | **Interactive-HITL-only** | One-time repo setup that asks/confirms tracker, triage labels, and domain doc layout with the human. |
| `ask-matt` | `true` | **Interactive-HITL-only** | Conversational router recommending which skill to run next. |

#### B. Productivity, Handoff, Writing & Custom UI Skills (17 skills)

| Skill | Source | `dmi` | Class | Primary-Source Basis (`SKILL.md`) |
| --- | --- | :---: | --- | --- |
| `scaffold-exercises` | `mattpocock/skills` (`misc`) | `false` | **AFK-headless** | Deterministic exercise directory scaffolding; zero user prompts. |
| `writing-for-agents` | `mattpocock/skills` (`productivity`) | `false` | **AFK-headless** | Pure reference guide for writing skills/`AGENTS.md`/`CLAUDE.md`; zero user prompts. |
| `chief-of-staff` | `mattpocock/skills` (`in-progress`) | `true` | **Interactive-HITL-only** | Long-running single-session strategic orchestrator accruing tribal knowledge via subagents/schedules. |
| `claude-handoff` | `mattpocock/skills` (`in-progress`) | `true` | **Interactive-HITL-only** | Launches `claude --bg` for local interactive handoff; tied to local `claude agents` management. |
| `handoff` | `mattpocock/skills` (`productivity`) | `true` | **Interactive-HITL-only** | Compacts current interactive conversation for another human-started session. |
| `grill-me` | `mattpocock/skills` (`productivity`) | `true` | **Interactive-HITL-only** | Relentless multi-turn user interview. |
| `grill-with-docs` | `mattpocock/skills` (`engineering`) | `true` | **Interactive-HITL-only** | Relentless multi-turn user interview producing ADRs/glossary. |
| `grilling` | `mattpocock/skills` (`productivity`) | `false` | **Interactive-HITL-only** | Core interview engine ("ask the user", "wait for" answer). |
| `loop-me` | `mattpocock/skills` (`in-progress`) | `true` | **Interactive-HITL-only** | Grills user about workflow specs. |
| `teach` | `mattpocock/skills` (`productivity`) | `true` | **Interactive-HITL-only** | Teaches user interactively across turns. |
| `to-questionnaire` | `mattpocock/skills` (`productivity`) | `true` | **Gate-assisted** | Generates a static questionnaire artifact for a human to fill out later; output could feed a `gate:`. |
| `wait-what` | `mattpocock/skills` (`productivity`) | `true` | **Interactive-HITL-only** | Re-pitches previous conversational message. |
| `writing-beats` | `mattpocock/skills` (`in-progress`) | `true` | **Interactive-HITL-only** | Writing workshop ("ask once" for output path, iterative shaping). |
| `writing-fragments` | `mattpocock/skills` (`in-progress`) | `true` | **Interactive-HITL-only** | Grilling session mining raw writing fragments. |
| `writing-shape` | `mattpocock/skills` (`in-progress`) | `true` | **Interactive-HITL-only** | Iterative paragraph-by-paragraph shaping session. |
| `grill-with-docs-ui` | `cachemoney/agent-skills` | `false` | **Interactive-HITL-only** | Runs local browser UI server (`node $SKILL/scripts/server.mjs`) for real-time design interviews. |
| `wayfinder-ui` | `cachemoney/agent-skills` | `false` | **Interactive-HITL-only** | Runs local browser UI server (`node $SKILL/scripts/server.mjs`) for interactive DAG planning. |

*(Total verified: 39 Matt Pocock skills from `skills-lock.json` + 2 `agent-skills` UI skills = **41 skills**. Counts: **9 AFK-headless** [`research`, `resolving-merge-conflicts`, `pr`, `codebase-design`, `prototype`, `migrate-to-shoehorn`, `code-review`, `scaffold-exercises`, `writing-for-agents`], **11 Gate-assisted** [`domain-modeling`, `setup-pre-commit`, `setup-ts-deep-modules`, `tdd`, `diagnosing-bugs`, `implement`, `implement-spec`, `to-spec`, `to-tickets`, `retro`, `to-questionnaire`], and **21 Interactive-HITL-only** [`git-guardrails-claude-code`, `triage`, `improve-codebase-architecture`, `wayfinder`, `wizard`, `setup-matt-pocock-skills`, `ask-matt`, `chief-of-staff`, `claude-handoff`, `handoff`, `grill-me`, `grill-with-docs`, `grilling`, `loop-me`, `teach`, `wait-what`, `writing-beats`, `writing-fragments`, `writing-shape`, `grill-with-docs-ui`, `wayfinder-ui`]. Note `triage` is counted as Interactive-HITL-only for its full state machine, though its read-only verify/draft-brief subset is Gate-assisted.)*

### 3.4 How Machinist Harnesses Discover Skills vs. Factory-Bundled Files

#### What Machinist itself ships per run
From `repositories/machinist/internal/factory/factory.go:550-553` (`loadFiles`):
```go
for _, kind := range []struct{ directory, pattern string }{{"agents", "*.md"}, {"prompts", "*.md"}, {"scripts", "*"}}
```
- Machinist bundles **only** `agents/*.md`, `prompts/*.md`, and `scripts/*` (under a `4 MiB` total limit) into `$MACHINIST_DIR` on the runner. (`scorers/*.md` is frozen separately for post-merge scoring; `automations/*.md` stays on the control plane.)
- `internal/cli/agent.go:59-92` (`agentTurn`) builds the system prompt solely from: (1) repo/branch/`$MACHINIST_DIR` header, (2) `$MACHINIST_DIR/prompts/rules.md`, and (3) `$MACHINIST_DIR/agents/<name>.md`.
- Machinist **never** installs, copies, or injects `.agents/skills/` or `.claude/skills/` (`docs/pipelines.md:30-35`). It passes no `--skill` or `--add-dir` flags to any harness.

#### Exact headless harness invocations (`repositories/machinist/internal/harness/*.go`) and `homelab-infra` wrappers (`images/machinist-runner/`)

| Harness | Machinist CLI Invocation (`internal/harness/`) | `homelab-infra` Wrapper / Config (`images/machinist-runner/`) | Project Skill Discovery | Headless Discovery Gotcha |
| --- | --- | --- | --- | --- |
| **`pi`** (`1.12.0`, primary) | `pi --print --mode json --no-session --append-system-prompt <sys> [--model <m>] -- <prompt>` | `bin/pi` copies `models.json`, `settings.json`, `mcp.json` into writable `PI_CODING_AGENT_DIR=/home/agent/.pi/agent` (ephemeral `emptyDir`). | `.pi/skills/` and `.agents/skills/` (per Pi 1.12.0 `docs/skills.md:61`). User: `~/.agents/skills/`. | **BLOCKED BY PROJECT TRUST:** Pi 1.12.0 `docs/security.md:41-88` classifies `.agents/skills` and `.pi/skills` as trust-protected. Without `--approve`, saved `trust.json`, or `defaultProjectTrust: "always"`, `--print` mode uses `"ask"` and **silently skips** project skills! Neither `bin/pi` nor `config/pi/settings.json` enables trust. Also `disable-model-invocation: true` hides skills from auto-selection. |
| **`opencode`** (`1.19.6`, primary) | `opencode run --format json [--model <m>]` (sys+prompt on stdin) | `bin/opencode` injects `run --auto`; `OPENCODE_CONFIG=/etc/machinist/runner/opencode.json` sets `"*": "allow"` and `external_directory: allow`. | `.opencode/skills/`, `.opencode/skill/`, `.agents/skills/`, `.claude/skills/` (per `docs/research/skill-discovery-paths.md` §4.1). | Requires `metadata` to be flat `map[string]string`; `name` must match dir name (`^[a-z0-9]+(-[a-z0-9]+)*$`). |
| **`claude`** (`2.1.358`, secondary) | `claude --print --verbose --output-format stream-json --dangerously-skip-permissions --append-system-prompt <sys> [--model <m>]` (+ `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` from `internal/cli/agent.go:42-45`) | `bin/claude` injects `--mcp-config /etc/machinist/runner/claude-mcp.json --strict-mcp-config` when `ARCHESTRA_MCP_URL` is set. | **`.claude/skills/` only** (per `docs/pipelines.md:31-32` & `docs/research/skill-discovery-paths.md` §1.1). Does **not** scan `.agents/skills/`. | Enforces `allowed-tools` frontmatter. Cannot see `.agents/skills/*` unless symlinked into `.claude/skills/`. |
| **`codex`** (`0.180.0`, secondary) | `codex exec --json --skip-git-repo-check --dangerously-bypass-approvals-and-sandbox [--model <m>] -` (or `-a never exec --sandbox workspace-write` when `codex_sandbox: workspace-write`) | `bin/codex` overrides `mcp_servers.archestra_factory.url` via `-c`; `/etc/codex/config.toml` baked from template; `CODEX_HOME=/home/agent/.codex`. | `.agents/skills/` (per `docs/pipelines.md:32`). | No separate system prompt flag; Machinist prepends `System` before `# The task`. |
| **`agy`** *(upstream only, not in `homelab-infra` runner)* | `agy --print <sys+prompt> --output-format stream-json --dangerously-skip-permissions [--model <m>]` | Not installed in `images/machinist-runner/Dockerfile`. | `.agents/skills/` and `.gemini/skills/` (per `docs/research/skill-discovery-paths.md` §3.1). | Not available on the homelab cluster runner. |

#### Current skill presence across target repos

| Repo | `.agents/skills/` | `.claude/skills/` | `.opencode/skill/` |
| --- | :---: | :---: | :---: |
| `cachemoney/agent-workspace` | 39 Matt Pocock skills + `wayfinder-ui` | `grill-with-docs-ui`, `wayfinder-ui` only | `grill-with-docs-ui`, `wayfinder-ui` only |
| `cachemoney/homelab-infra` | None | None | None |
| `cachemoney/tools` | None | None | None |
| `cachemoney/agent-skills` | None | None | None |
| `cachemoney/picture-book-studio` | Present (Matt Pocock pack) | None observed in tree scan | None observed in tree scan |
| `cachemoney/misc` | Present (Matt Pocock pack + `book-to-skill`) | None observed in tree scan | None observed in tree scan |

*Implication for adoption:* For any headless Machinist pipeline to use a Matt Pocock skill reliably across `pi`, `opencode`, `claude`, and `codex`, either (a) distill the needed procedure into factory-bundled `factory/agents/<step>.md` or `factory/prompts/<name>.md` (guaranteed on every runner regardless of repo or trust settings), **or** (b) commit the skill in the repo under `.agents/skills/` **and** symlink it to `.claude/skills/`, **and** enable Pi project trust (`--approve` in `bin/pi` or `defaultProjectTrust: "always"` in `config/pi/settings.json`), while noting that `disable-model-invocation: true` prevents automatic invocation unless the agent prompt explicitly tells the model to read `.agents/skills/<name>/SKILL.md`.
