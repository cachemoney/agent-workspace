# Research: Sandcastle `parallel-planner` Mechanics vs. Machinist Native Primitives

- **Issue:** [cachemoney/agent-workspace#37](https://github.com/cachemoney/agent-workspace/issues/37)
- **Parent Map:** [cachemoney/agent-workspace#35](https://github.com/cachemoney/agent-workspace/issues/35)
- **Primary sources inspected:**
  - `repositories/sandcastle/` (local submodule checkout)
  - `repositories/machinist/` (local submodule checkout)
  - `cachemoney/homelab-infra` (`main`, read via `gh api`)

---

## Executive Summary

Sandcastle's `parallel-planner` is a **client-side TypeScript loop** driving three ephemeral phases (`Plan` → parallel `Execute` → serial `Merge`) inside one local repo checkout with deterministic branch naming (`sandcastle/issue-{id}`), local `git merge` conflict resolution, and direct `gh issue close`. Machinist is a **control-plane + ephemeral-pod job runner** whose native unit is a single linear pipeline per job on a random-ID branch (`machinist/<job-id>`), with declarative DAG edges (`trigger:`, `on_merge:`) only across *completed* jobs, asynchronous PR-based delivery, and PR Steward recovery.

Porting `parallel-planner` onto Machinist exposes six structural mismatches that downstream design decisions (#39, #40) must resolve explicitly:
1. **No native loops, branches, or parallel steps** inside a single Machinist pipeline (`docs/factory.md:148-150`).
2. **Non-deterministic job branches (`machinist/<job-id>`)** instead of `sandcastle/issue-{id}` (`internal/tickets/store.go:365`); partial progress survives only via rerun/reply/steward on the *same job ID*, never by re-planning a fresh job onto a pre-existing issue branch.
3. **No `base_branch` propagation in `trigger:` / `on_merge:`** (`internal/sources/run.go:96-107`, `internal/engine/engine.go:943-995`) — only Run API, automations, and `github_issues` (`base:<branch>` label or `github_issues.base`) can set `base_branch`.
4. **No structured stdout extraction (`Output.object`)** — steps communicate with Machinist exclusively through bounded (`<= 64 KiB`) single-segment files in `$MACHINIST_DIR` (`result.md`, `ship.json`, `review.json`, `merge-gate.json`, `assumptions.md`, gate `details`, plus `<= 4 MiB` `change.patch`).
5. **1-issue-1-job invariant in `github_issues`** (`internal/sources/github_issues.go:180`, `internal/sources/tracker.go:31`, `internal/sources/tracker.go:585-589`) prevents spawning a separate Planner job and Implementer job from the same trigger-labeled issue.
6. **Observe-mode interaction (`github.auto_merge: false`)**: Machinist's `LookOnce` still invokes **PR Steward** on `DIRTY` merge conflicts and failing CI checks even when `auto_merge: false`, **but skips GitHub's `UpdateBranch` call** (`internal/ship/watch.go:200-258`). On `slots: 3`, concurrent PRs touching overlapping files will NOT auto-update each other behind `auto_merge: false` until a human merges one and the remaining PR becomes `DIRTY` (or fails CI) or a human updates the branch.

---

## 1. Sandcastle `parallel-planner` Mechanics

All template files live in `repositories/sandcastle/src/templates/parallel-planner/`.

### 1.1 Outer Loop & Three-Phase Contract (`main.mts`)

| Phase | Lines | Model / Iterations | Sandbox & Branch Strategy | Input / Output Contract |
| --- | --- | --- | --- | --- |
| **Loop** | `main.mts:68, 86` | `MAX_ITERATIONS = 10` | Host driver loop | Repeats Plan → Execute → Merge until `issues.length === 0` (`main.mts:123-127`) or 10 cycles finish. |
| **Phase 1: Plan** | `main.mts:99-114` | `claudeCode("opus")`, `maxIterations: 1` | `docker()` with **no `branchStrategy`** (bind-mounts host checkout via default `head` strategy; `run.ts:608-612`) | Reads `plan-prompt.md`; extracts & validates `<plan>` JSON via `Output.object({ tag: "plan", schema: planSchema })`. Throws `StructuredOutputError` on failure, aborting the whole loop (`main.mts:109-112`). |
| **Phase 2: Execute** | `main.mts:169-192` | `claudeCode("sonnet")`, `maxIterations: 100` | `docker()`, `copyToWorktree: ["node_modules"]`, `onSandboxReady: ["npm install"]`, `branchStrategy: { type: "branch", branch: issue.branch }` | Runs `wave` concurrently via `Promise.allSettled`. Substitutes `TASK_ID`, `ISSUE_TITLE`, `BRANCH` into `implement-prompt.md`. Rejections are logged and skipped without cancelling siblings (`main.mts:199-207`). |
| **Phase 3: Merge** | `main.mts:237-250` | `claudeCode("sonnet")`, `maxIterations: 1` | `docker()` with **no `branchStrategy`** (bind-mounts host checkout) | Substitutes markdown lists `BRANCHES` and `ISSUES` into `merge-prompt.md`. Merges each branch ahead of `HEAD`, runs checks, closes merged issues. |

**Note on `installHooks` / `copyToWorktree`:** `main.mts:70-81` restricts `npm install` and `copyToWorktree: ["node_modules"]` strictly to Phase 2 worktree runs because Phase 1 and Phase 3 bind-mount the host working tree directly (`head` strategy).

### 1.2 Issue Fetching, Filtering & Tracker Command Substitution

Sandcastle scaffolds prompt placeholders via `ISSUE_TRACKER_REGISTRY` in `repositories/sandcastle/src/InitService.ts:989-1043`:

- **GitHub Issues (`github-issues`, default):**
  - `LIST_TASKS_COMMAND` (`InitService.ts:994`):
    ```sh
    gh issue list --state open --label Sandcastle --limit 100 --json number,title,body,labels,comments,blockedBy,blocking --jq '[.[] | {number, title, body, labels: [.labels[].name], comments: [.comments[].body], blockedBy: [.blockedBy.nodes[] | {number, state}], blocking: [.blocking.nodes[] | {number, state}]}]'
    ```
    When the user declines label creation (`createLabel: false`), `InitService.ts:1589-1615, 2186-2189` strips every occurrence of `" --label Sandcastle"` from scaffolded prompt files.
  - `VIEW_TASK_COMMAND` (`InitService.ts:995`): `gh issue view <ID>`
  - `CLOSE_TASK_COMMAND` (`InitService.ts:996`): `gh issue close <ID> --comment "Completed by Sandcastle"`
- **Beads (`beads`):** `bd ready --json`, `bd show <ID>`, `bd close <ID> --reason="Completed by Sandcastle"` (`InitService.ts:1017-1019`).
- **Custom (`custom`):** sentinel failing shell command for `LIST_TASKS_COMMAND` and placeholder markers for view/close (`InitService.ts:1033-1036`).
- **Check commands (`CHECK_COMMANDS`):** `InitService.ts:1695, 1757-1778` replaces `{{CHECK_COMMANDS}}` with detected project checks joined by `" and "`, or deletes the entire line (renumbering ordered lists / pruning emptied headings) if none are detected.

**How `!` command blocks execute:** `plan-prompt.md:7` uses `` !`{{LIST_TASKS_COMMAND}}` ``. `repositories/sandcastle/src/PromptPreprocessor.ts:16-22, 36-64, 86-127` marks shell blocks in the *raw template* with `\u0001` (`SHELL_BLOCK_MARKER`) so substituted `promptArgs` cannot inject commands, executes each block **inside the sandbox** with a default **30-second timeout** (`PROMPT_EXPANSION_TIMEOUT_MS = 30_000`), and fails the run with `PromptError` on non-zero exit or `PromptExpansionTimeoutError` on timeout.

### 1.3 Planner Contract & Runner-Enforced Dependency Gate (`plan-prompt.md`, `main.mts`)

- **Schema (`main.mts:31-42`):**
  ```ts
  const planSchema = z.object({
    issues: z.array(
      z.object({
        id: z.string(),
        title: z.string(),
        branch: z.string(),
        blockedBy: z.array(z.string()).default([]),
      }),
    ),
  });
  ```
- **Prompt rules (`plan-prompt.md:17-41`):**
  - Native tracker `blockedBy` edges are **ground truth** ("an issue with a blocker that is still open is blocked, whatever your reading of the code suggests").
  - Inferred blockers cover: (1) required code/infra introduced by another open issue, (2) overlapping files/modules likely to conflict, (3) decisions/API shapes established by another open issue.
  - Deterministic branch name format: `sandcastle/issue-{id}` (no slug or suffix; `plan-prompt.md:27`).
  - If every issue is blocked, emit the single highest-priority candidate (fewest/weakest dependencies; `plan-prompt.md:37`).
  - If no issues remain, emit `<plan>{"issues": []}</plan>` (`plan-prompt.md:41`).
  - `blockedBy` in the emitted JSON lists still-open recorded blocker IDs verbatim (`plan-prompt.md:39`).
- **Runner enforcement & all-blocked escape hatch (`main.mts:119-158`):**
  - Missing `blockedBy` (e.g., stub agent or hand edit bypassing validation) defaults to `[]` (`main.mts:119-121`).
  - `deferred = issues.filter(i => i.blockedBy.length > 0)`.
  - If `deferred.length === issues.length` (every planned issue has an open recorded blocker), **all-blocked escape hatch** triggers and `wave = issues` (dispatches anyway with a warning, rather than stalling forever).
  - Otherwise `wave = issues.filter(i => i.blockedBy.length === 0)` (drops any issue whose recorded `blockedBy` is non-empty, deferring it to the next iteration after blockers merge).
  - **Important caveat:** The runner only trusts the `blockedBy` strings echoed in the `<plan>` JSON — it does **not** independently re-query GitHub's `blockedBy` API in TypeScript (`main.mts:136-157`).

### 1.4 `Output.object` Runtime Contract (`Output.ts`, `extractStructuredOutput.ts`, `run.ts`)

- Requires `maxIterations === 1` (`run.ts:473-482`).
- Verifies that the literal opening tag `<plan>` appears in the resolved prompt text before launching the agent (`run.ts:624-631`).
- Extraction (`extractStructuredOutput.ts:41-86, 114-162`):
  - Takes the **last** `<tag>...</tag>` pair in combined stdout (`findLastTagContent`).
  - Strips an optional ```` ```json ... ``` ```` or ```` ``` ... ``` ```` fence (`unwrapFences`).
  - `JSON.parse()` → Standard Schema `~standard.validate(parsed)`.
  - Throws `StructuredOutputError` with `tag`, `rawMatched`, `cause`, `commits`, `branch`, `sessionId`, `sessionFilePath` on missing tag, invalid JSON, or schema failure (`Output.ts:94-118`).
- Optional retry: if `maxRetries > 0` and `error.sessionId !== undefined`, `withStructuredOutput` (`run.ts:854-905`) resumes the same agent session with feedback. `parallel-planner/main.mts:112` does **not** set `maxRetries`, so any extraction error aborts immediately.

### 1.5 Deterministic Branches, Worktree Reuse & `isAheadOfHead`

- **`BranchStrategy` (`BranchStrategy.ts:10-72`):** `"head"` (host checkout, no worktree), `"merge-to-head"` (temp branch `sandcastle/<name>/<YYYYMMDD-HHMMSS>-<6-hex>` merged back into host branch), or `"branch"` (named branch with optional `baseBranch`, default `HEAD`).
- **Worktree management & locking (`WorktreeManager.ts` & `worktreeLock.ts`):**
  - Explicit branch worktrees live at `.sandcastle/worktrees/<branch-with-slashes-as-hyphens>/` (`WorktreeManager.ts:595`). Note collision edge case: `feature/x` and `feature-x` map to the same folder and fail with `folderTakenError` (`WorktreeManager.ts:461-469`).
  - Acquires an atomic hard-linked lockfile `.sandcastle/locks/<name>.lock` holding PID, branch, and timestamp (`worktreeLock.ts:1-19, 141-178`). Live owner fails fast; dead owner is cleared.
  - **Reusing `sandcastle/issue-{id}` across retries/waves (`WorktreeManager.ts:360-448, 474-497`):**
    - If a managed worktree already has the branch checked out: clean worktrees run `git fetch origin <branch>` (limit `min(10s, worktreeCreationMs/3)`) + `git merge --ff-only origin/<branch>` (non-fatal on failure/divergence); dirty worktrees are reused as-is with a warning (`WorktreeManager.ts:386-409`).
    - If no worktree holds it: tries `git worktree add <path> <branch>`, falling back on `"invalid reference"` to `git worktree add -b <branch> <path> <baseBranch ?? "HEAD">` (`WorktreeManager.ts:421-447`).
    - Commits stay on the named branch; `withSandboxLifecycle` returns `{ result, branch, commits }` without merging (`SandboxLifecycle.ts:242-255`).
- **`isAheadOfHead` merge gating (`main.mts:48-59, 194-224`):**
  - Runs `git rev-list --count HEAD..<branch>` on the host repo.
  - Gates Phase 3 on **every fulfilled Phase 2 issue whose branch has commits ahead of `HEAD`** — **not** on `result.commits.length > 0`.
  - Why: per `main.mts:44-47`, a branch that committed in an earlier cycle but failed to merge (or timed out) produces zero new commits if the issue re-runs cleanly; gating on `commits.length` would strand it forever.
  - **Note on rejected implementers:** `main.mts:200-207` only pushes `outcome.status === "fulfilled"` into `finishedIssues`, so a branch where an agent crashed *after* committing is not merged on that cycle — it waits until a future cycle fulfills on that same deterministic `sandcastle/issue-{id}` branch, where `isAheadOfHead` picks up the earlier commits.

### 1.6 `implement-prompt.md` and `merge-prompt.md` Expectations

- **`implement-prompt.md`:**
  - Pulls issue details via `{{VIEW_TASK_COMMAND}}` and any parent PRD (`implement-prompt.md:5`).
  - Injects last 10 commits via `` !`git log -n 10 ...` `` (`implement-prompt.md:17`).
  - Instructs RGR TDD workflow, running `{{CHECK_COMMANDS}}`, committing with `RALPH:` prefix, commenting progress on the issue if incomplete, **never closing the issue**, and emitting `<promise>COMPLETE</promise>` (`implement-prompt.md:28-59`).
  - Explicitly warns against silent commands > 10 minutes because Sandcastle's default `DEFAULT_IDLE_TIMEOUT_SECONDS = 600` (10m) aborts silent runs (`Orchestrator.ts:386`, `implement-prompt.md:63`).
- **`merge-prompt.md`:**
  - Expects local host checkout containing all `{{BRANCHES}}`.
  - Sequentially runs `git merge <branch> --no-edit`, resolves conflicts intelligently, runs `{{CHECK_COMMANDS}}` after each conflict resolution, makes a single summary commit after all merges, closes each merged issue with `{{CLOSE_TASK_COMMAND}}`, and emits `<promise>COMPLETE</promise>` (`merge-prompt.md:1-25`).
  - Note: Phase 3 has **no** PR creation, **no** remote CI verification, and **no** human merge gate — it commits and closes issues directly on the host's current branch.

---

## 2. Machinist Lifecycle Mapping & Gaps

All paths below are relative to `repositories/machinist/` unless marked `homelab-infra:`.

| Dimension | Sandcastle `parallel-planner` | Machinist Native Primitive | Primary Source Citation | Gap / Implication |
| --- | --- | --- | --- | --- |
| **Execution unit & control flow** | Single TS loop with `for`, `Promise.allSettled`, conditional merge | Linear list of steps (`run`, `agent`, `gate`, `trigger`); failed step stops run; no branches, loops, or parallel steps inside a pipeline | `docs/factory.md:146-152` | Wave looping and parallel fan-out must live **outside** a single job (orchestrator job/trigger, external cron/automation, or Run API caller). |
| **Branch naming & progress preservation** | Deterministic `sandcastle/issue-{id}`; reused across cycles/retries | Fixed `machinist/<job-id>` (`t_<16-hex>`): `func (t Ticket) Branch() string { return "machinist/" + t.ID }` | `internal/tickets/store.go:365`, `store.go:1185-1188` | **Hard gap.** Two distinct jobs cannot share a branch. Progress persists across retries/replies/PR Steward *only on the same job ID* (because `checkout.sh` checks out existing `$MACHINIST_BRANCH` on origin). |
| **Base branch (`base_branch`)** | `NamedBranchStrategy.baseBranch` (default `HEAD`); Phase 3 merges directly to current host branch | Supported on Run API (`POST /machinist/run`), automations, and `github_issues` (`github_issues.base` or `base:<branch>` label). Sets `MACHINIST_BASE_BRANCH` and `MACHINIST_BASE_REF=origin/<base_branch>`. Validated by `protocol.ValidateBaseBranch`. | `docs/run-api.md:21`, `docs/github-issues.md:45, 117-127`, `internal/protocol/branch.go:19-76`, `internal/runner/workspace.go:154-155` | **Gap in triggers:** `sources.TriggerRequest` (`internal/sources/run.go:96-107`) and `tickets.PendingTrigger` (`internal/tickets/triggers.go:14-26`) have **no `BaseBranch` field**. Child jobs triggered by `trigger:` or `on_merge:` always target the repository's default branch. Also note: `merge-gate` **always** reads `.machinist/merge-policy.md` from `origin/HEAD`, never from `base_branch` (`docs/factory.md:540-544`, `docs/merge-policies.md:8-11`). |
| **Issue intake (`github_issues`)** | `gh issue list --label Sandcastle` with `blockedBy`/`blocking` JSON; agent closes issue directly | REST polling (`Assignments`) excludes PRs, verifies latest `labeled`/`unlabeled` timeline actor against `allowed_users` (fails closed if timeline > 20 pages / 2,000 events). `Key = "github:<repo>#<num>"`. **1-issue-1-job invariant:** "One issue starts one job, ever." Follow-up comments by `allowed_users` append to the log and rerun the **same job** on the same branch once ended; comments posted while `working` or `waiting` are deferred via cursor rewind (`repliesCursor`). | `internal/sources/github_issues.go:23-38, 129-243`, `internal/sources/tracker.go:31, 463-521`, `internal/tickets/store.go:92-93, 2006-2065`, `docs/github-issues.md:6-8, 92-99, 152-158` | **Three gaps:** (1) `github_issues` does **not** fetch native GitHub `blockedBy` / `blocking` relationships (GraphQL-only fields not in REST `/repos/{repo}/issues`). (2) Because one issue maps to one job permanently (`source_key = "github:<repo>#<num>"`), a Planner cannot trigger `github_issues` intake directly for an issue that already owns a job — and Run API cannot pass `issue_number` either (`sources.RunRequest` has no `issue_number`). (3) Agents never close issues directly; the control plane closes an issue only when its PR merges (`github_issues.Finish`, `internal/sources/github_issues.go:425-449`). Note: `Reply()` clears `steward_retries=0` and resets `pr_number` if the previous PR merged/closed (`store.go:2065-2085`). |
| **PR creation & delivery** | Phase 3 runs `git merge <branch> --no-edit` locally + closes issue | Each job pushes `machinist/<job-id>`, opens its own PR (`publish.sh`), runs `merge-gate --tripwire`, and hands off via `$MACHINIST_DIR/ship.json` (`machinist merge`). Control plane polls open PRs every `1m` (`defaultPRInterval`). | `docs/factory.md:455-510`, `internal/engine/pulls.go:67`, `internal/ship/merge.go:50-89` | Delivery is **per-job PR**, not batch local merge. A job with zero commits ahead of `base_ref` skips `publish` cleanly with no PR (`publish.sh`). |
| **PR Steward conflict / CI requeue** | N/A (Phase 3 resolves conflicts inside a single `merger` agent) | Up to `github.steward_retries` (default `2`, max `5`, persisted on ticket, reset on human `Reply()`/`Rerun()`). Triggered on check `fail`/`cancel` (`StewardCheckFailed`), `mergeStateStatus == "DIRTY"`, or `UpdateBranch` error containing `"conflict"` (`StewardMergeConflict`). Appends `EntryCI` prompt telling agent to `git fetch origin` + **`git merge origin/<base>`** (not rebase, keeping push fast-forward). Refuses to run if `pr.HeadRefOid != watch.Head` (human pushed commits) or PR is closed/merged. Does not count as human `rerun` metric. | `internal/tickets/pulls.go:219-280`, `internal/engine/pulls.go:255-289, 381-443`, `internal/ship/watch.go:196-326`, `internal/config/config.go:38, 185, 887` | **Subtle interaction with `auto_merge: false`:** `LookOnce` checks `DIRTY` (`watch.go:200`) and failing CI checks (`watch.go:215`) *before* checking `watch.Hold != ""` (`watch.go:252`). So in observe mode (`auto_merge: false`), **PR Steward still retries conflicts and CI failures**, whereas **`UpdateBranch` (for merely `BEHIND` PRs) is skipped** because `watch.Hold` returns `LeftOpen`. Also: when `UpdateBranch` *does* run (`auto_merge: true`), it calls `gh pr update-branch` (`internal/ghclient/client.go:598-603`), which is capped at `maxBranchUpdates = 3` (`watch.go:23`) and `StartGrace = 150s` (`watch.go:19`) for checks/mergeability/new head. |
| **Approval gates (`gate:`) & `details` rendering** | None in `parallel-planner` (runs autonomously end-to-end) | Pauses job between steps (`state: waiting`), captures full workspace checkpoint (`<= 4 MiB` hard fail if exceeded — unlike failure checkpoints which fail silently), frees runner slot & deletes workspace. Cannot be first or last step; must be after `checkout`. Automated jobs (`source: schedule:*`) **must** set `gate.timeout` or fail immediately. Approving resumes from next step on exact pinned `BaseSHA`. **`details`**: single safe filename in `$MACHINIST_DIR` matching `^[A-Za-z0-9][A-Za-z0-9_.-]*$` (no `/`, `..`, symlinks), max `64 KiB`. Rendered in the web UI inside `<pre className="gate-details">{gate.details}</pre>` (plain escaped monospace text, `white-space: pre-wrap`, `max-height: 360px; overflow: auto`) — **NOT Markdown**. Never posted to GitHub Issues or webhook notifications. | `docs/factory.md:277-340`, `internal/runner/workspace.go:256-306`, `internal/controlplane/web/src/job-page.jsx:572, 614`, `internal/controlplane/web/src/styles.css:347`, `internal/controlplane/web/src/job-page.test.js:614, 673` | **UX gap:** Gate `details` is escaped plain text (`<pre>`), so markdown tables/links do not render as rich HTML; keep wave plans compact, readable plain text (or JSON/bulleted text) under `64 KiB`. |
| **`trigger:` & `on_merge:`** | N/A | Declarative static edges in `factory.yaml` (validated acyclic at load/reload). **Sandbox-safe:** `trigger:` steps do not call the API mid-run; runner appends `protocol.TriggerRequest` to `Completion.Triggers`, and the control plane persists `pending_triggers` rows in the same DB transaction as run completion/gate pause (`SourceKey = "trigger:" + run.ID + ":" + trig.Step`). `on_merge:` fires once idempotently when the parent PR transitions to `merged` (unless parent is `cancelled`), with `SourceKey = "on_merge:<parentID>:<idx>:<preset>"` and injects **`MACHINIST_MERGE_SHA`** + `MACHINIST_PARENT_JOB_ID`. Child inherits parent's `repo`, initial `prompt`, and matching declared `inputs:` overlaid with explicit `vars:`. | `docs/factory.md:342-406`, `internal/engine/engine.go:930-1005`, `internal/tickets/triggers.go:11-50`, `internal/runner/workspace.go:158-163, 308-341` | **Key gaps:** (1) `trigger:` steps are **static** (declared pipeline name + static `vars:` in YAML) — an agent cannot dynamically decide *how many* child jobs (0, 1, 2, or 3) to fan out at runtime via a `trigger:` step! (2) `trigger:` does not wait for children (fire-and-forget); there is no native join/barrier primitive to trigger a "merge wave" or "next wave" job when N children finish. (3) `on_merge:` cannot carry `base_branch` (see above). (4) **No cycles allowed** (`A -> B -> A` fails factory load/reload), so wave-loop recursion via `on_merge:` back to the same planner pipeline is rejected at validation time. |
| **Control files (`$MACHINIST_DIR`)** | Structured output parsed from stdout `<plan>` XML tag | Control dir sits **outside** the git workspace (`$MACHINIST_DIR`). Single-segment regular files capped at `64 KiB` (`protocol.MaxControlFileBytes`, except `change.patch` at `4 MiB` `MaxPatchBytes`). Recognized files: `prompt.md` (input), `result.md` (job summary), `ship.json` (`machinist merge` → control plane), `change.patch` (saved unpushed diff), `usage.json` (agent tokens/cost, deleted after each step), checkpointed control files `review.json`, `first-review.json`, `assumptions.md`, `merge-gate.json` (`protocol.CheckpointControlFiles`), plus any configured `gate.details` file. | `internal/protocol/protocol.go:75-80, 108, 134-142`, `internal/runner/workspace.go:63-95, 391-470`, `docs/factory.md:629-646` | `$MACHINIST_DIR` files are **not** exposed to the control plane API as arbitrary structured artifacts except via `result.md` (text summary), `gate.details` (paused job only), `ship.json`, and `change.patch`. Custom files like `plan.json` are discarded when the ephemeral pod terminates unless passed through `gate.details`, `result.md`, or committed/commented elsewhere. |
| **Structured output & retries** | `Output.object({ tag, schema, maxRetries })` validated in TS | No built-in JSON schema validation for arbitrary agent outputs (only `review.json`, `merge-gate.json`, and scorer `result.md` have Go validators). | `repositories/sandcastle/src/Output.ts`, `repositories/machinist/internal/ship/gate.go` | A Planner step must validate its own JSON output in a shell step (e.g., `jq` / Python / script) before pausing at a gate or dispatching. |
| **Issue tracker write access** | Sandbox receives `GH_TOKEN` and runs `gh issue view` / `gh issue close` | Runner receives scoped `GH_TOKEN` (GitHub App installation token refreshed between steps via `freshToken`; `internal/runner/workspace.go:494-514`). In `homelab-infra`, permissions are: `contents:write`, `issues:write`, `pull_requests:write`, `checks:read`, `statuses:read`, `actions:read`, `metadata:read` (**no `workflows` permission**). | `homelab-infra:gitops/platforms/machinist/config.yaml:40-44` | `homelab-infra` bot token *can* read issues/GraphQL `blockedBy` (subject to App perms) and post comments, though `merge-gate.sh` explicitly unsets `GH_TOKEN`/`GITHUB_TOKEN` during risk judgment. **Note:** `machinist` docs emphasize keeping tracker mutation in the control plane (`docs/github-issues.md:131-133`), and the runner has **no** Machinist API token by default (sandbox network egress goes through `machinist-egress:3128` proxy; `runner-configmap.yaml:53`). |

### Homelab Deployment Baseline (`cachemoney/homelab-infra`)

Confirmed directly from `cachemoney/homelab-infra` on `main`:
- **`slots: 3`** (`gitops/platforms/machinist/runner-configmap.yaml:45`), matched by Kubernetes `ResourceQuota` `count/pods: "3"` (excluding the egress proxy via `PriorityClass: machinist-egress`) and `count/jobs.batch: "3"` (`gitops/platforms/machinist/agents/quota.yaml:22-45`).
- **`run_timeout: 50m`** (`gitops/platforms/machinist/config.yaml:20` and `factory/factory.yaml:15`), explicitly documented as *"Strictly below the 1-hour GitHub App installation token ceiling."*
- **`idle_timeout: 15m`** on every non-gate step in `factory/factory.yaml:19-60` (also Machinist's `runner.DefaultIdleTimeout = 15 * time.Minute`, `internal/runner/request.go:44`).
- **`steward_retries: 2`** (`gitops/platforms/machinist/config.yaml:39`).
- **`auto_merge: false`** (`gitops/platforms/machinist/config.yaml:38`) — observe mode; `merge-gate` comments and labels PRs, leaving merge authority to a human.
- **`github_issues` config** (`gitops/platforms/machinist/config.yaml:49-54`): `label: ready-for-agent`, `allowed_users: [cachemoney]`, `poll_seconds: 45`, `max_jobs_per_hour: 10`.
- **Important pipeline detail:** `homelab-infra`'s `default` pipeline runs `machinist merge --require-gate` (requiring **both** accepted `review.json` and `merge-gate.json`, cross-model `pi` implement + `opencode` review), whereas upstream Machinist's shipped `default` uses `--without-review --require-gate` (`homelab-infra:gitops/platforms/machinist/factory/factory.yaml:55-60`).

---

## 3. Concurrent Wave Mechanics on `slots: 3`

Tracing what happens when **2–3 Machinist jobs run concurrently on the same repository** in the homelab deployment (`slots: 3`, `50m` run / `15m` idle timeout, `steward_retries: 2`, `auto_merge: false`):

### 3.1 Workspace & Branch Isolation

- **Zero shared git state during execution:** Unlike Sandcastle (which shares one host `.git` object store and worktree lock directory under `.sandcastle/locks/`), each Machinist job runs in its own Kubernetes agent pod with an ephemeral `10Gi` workspace (`homelab-infra:runner-configmap.yaml:55`) and performs a fresh `gh repo clone` (`homelab-infra:factory/scripts/checkout.sh:10`).
- **Disjoint branches:** Each job gets a random 16-hex-char ID `t_<hex>` (`internal/tickets/store.go:1185-1188`) and works exclusively on `machinist/<job-id>`. Two concurrent jobs can never collide on branch name, worktree folder path, or `.git/config.lock`.
- **Pod resource envelope:** Each pod requests `500m CPU / 1Gi RAM` (limits `2 CPU / 4Gi RAM`), and the `machinist-agents` namespace quota caps concurrency at `3` simultaneous agent pods (`count/pods: "3"`, `count/jobs.batch: "3"`). If a wave dispatches 3 implementer jobs, **all 3 slots are occupied** — a 4th job (e.g., an ad-hoc job, a PR Steward retry for an earlier PR, or a Planner run) queues in `working` until a slot frees up.

### 3.2 What Happens When PR #1 Merges Before PR #2

Trace the exact sequence in `internal/engine/pulls.go` and `internal/ship/watch.go`:

1. Both Job A (`machinist/t_a`) and Job B (`machinist/t_b`) finish their runs, open PR #1 and PR #2, write `ship.json`, enter `pr_ready`, and **release their runner slots immediately** while CI runs (`docs/factory.md:458-460`, `internal/ship/merge.go:42-43`).
2. Control plane polls open PRs every **1 minute** (`defaultPRInterval = time.Minute`, `internal/engine/pulls.go:67`).
3. **PR #1 merges** (either by human under `auto_merge: false`, or by Machinist under `auto_merge: true`):
   - `SetPRState` transitions Job A to `done`, `pr_state: merged`, persists `on_merge` `pending_triggers` if configured, and (for `github_issues` jobs) closes the originating issue on the next poll (`internal/engine/pulls.go:167-187`, `internal/sources/github_issues.go:425-449`).
4. **PR #2 is checked on the next 1-minute tick (`lookAt` → `ship.LookOnce`):**
   - **Case A — PR #2 has a merge conflict (`MergeStateStatus == "DIRTY"`):**
     - **Both `auto_merge: false` and `auto_merge: true`:** `LookOnce` hits `watch.go:200` *before* `watch.Hold`, returning `LeftOpen` with `Steward: {Reason: StewardMergeConflict}`.
     - `engine.go` calls `Store.StewardRequeue` (`internal/engine/pulls.go:258-262`), incrementing `steward_retries` (1 of 2), appending `EntryCI` telling the agent to `git fetch origin` and **`git merge origin/<base>`** (NOT rebase — preserving fast-forward non-force push; `internal/engine/pulls.go:404-407`), and returning Job B to `working` on `machinist/t_b`.
     - Job B reclaims a runner slot, re-runs the full pipeline from `checkout` (`checkout.sh` checks out the existing remote `machinist/t_b` branch), merges the base branch, resolves conflicts, re-runs `verify`/`review`/`revise`/`publish`/`merge-gate`/`merge`, and re-enters `pr_ready`.
     - **Caveat on full-pipeline cost:** `StewardRequeue` clears `resume_from_step` (`internal/tickets/pulls.go:258`), so the retry executes **every** step in the pipeline under a fresh `50m` run deadline (subject to `github.steward_retries: 2`).
     - **Caveat on `github_issues`:** if a human also pushed a commit to `machinist/t_b`, `pr.HeadRefOid != watch.Head` fires first (`watch.go:196-198`), disabling PR Steward and leaving PR #2 open for the human.
   - **Case B — PR #2 is clean (`BEHIND`, no conflict) and CI passes:**
     - **Under `auto_merge: false` (current homelab default):** `LookOnce` hits `if watch.Hold != ""` (`watch.go:252`) and transitions PR #2 to `LeftOpen` ("checks passed; left open: auto-merge is off"). Machinist does **not** call `UpdateBranch` and stops watching checks (`shipping` cleared to `NULL`). Semantic conflicts introduced by PR #1 will **not** be caught unless branch protection requires up-to-date branches (forcing GitHub CI re-run after human update) or a human rebases/updates PR #2.
     - **Under `auto_merge: true`:** `LookOnce` calls `github.UpdateBranch` (`gh pr update-branch`, `internal/ghclient/client.go:602` — GitHub's update-branch **merge**, not a rebase unless repo requires rebase; capped at `maxBranchUpdates = 3`). If `UpdateBranch` returns an error containing `"conflict"`, PR Steward triggers `StewardMergeConflict`. Otherwise `watch` saves `OldHead`, `Seen` (previously passed check names), and waits up to `StartGrace = 150s` for the new head and checks to reappear (`watch.go:187-194, 240-248, 303-325`). Every previously seen check must pass again; a failure triggers `StewardCheckFailed` (up to `steward_retries: 2`).
   - **Case C — PR #2 fails CI (e.g., after PR #1 merged and repo re-ran checks):**
     - **Both `auto_merge: false` and `auto_merge: true`:** `LookOnce` hits `watch.go:215` (`case "fail", "cancel"`), returning `CheckFailed` with `Steward: {Reason: StewardCheckFailed}`. PR Steward requeues Job B on `machinist/t_b` (up to `steward_retries: 2`). After retries are exhausted, Job B is marked `failed` with `"PR Steward exhausted 2/2 retries"` (`internal/engine/pulls.go:281-285, 373-379`).

**Important `homelab-infra` PR Steward caveat:** Look closely at `internal/engine/pulls.go:196-206`: when `lookAt` returns `LeftOpen` under `auto_merge: false` (Case B above), `setShipping` clears `shipping = NULL`. If PR #1 merges *after* PR #2 already entered `LeftOpen` (checks passed, auto-merge off), Machinist **no longer invokes `lookAt` / PR Steward** on PR #2 — it only tracks `pr_state` until merged/closed! Therefore, in a concurrent wave under `auto_merge: false`, **PR Steward only rescues PR #2 if PR #1 merges *while* PR #2's checks are still pending (or within the `shipping` watch window)**.

### 3.3 Duplicate-Dispatch Prevention (`key` Idempotency vs. `github_issues` Dedupe)

Machinist has **three distinct uniqueness guards**, and they do **not** cross-protect each other:

1. **Run API (`POST /machinist/run`):**
   - Stores `source_key = "run:" + request.Key` in `ticket_entries.source_key` (`UNIQUE` index; `internal/sources/run.go:81`, `internal/tickets/store.go:98`).
   - Re-sending the same `key` returns `200 OK` with the existing job (instead of `201 Created`) without starting a second run (`internal/controlplane/run_http.go:165-182`).
   - **Limit:** `maxRequestIDBytes = 200` (`internal/sources/intake.go:17`).
   - **Gap:** `RunRequest` does **not** set `issue_number` (`internal/sources/run.go:37-50`), so `one_active_ticket_per_issue` does **not** apply to Run API jobs. Two Run API calls with *different* keys (e.g., `wave1:issue-42` and `wave2:issue-42`) **will spawn two concurrent jobs for the same issue on different branches**.
2. **`github_issues` Intake:**
   - Stores `source_key = "github:<owner/repo>#<issueNumber>"` (`internal/sources/github_issues.go:180`), enforcing 1-issue-1-job permanently across restarts (`internal/sources/tracker.go:31, 585-589`).
   - Also backed by partial unique index `one_active_ticket_per_issue` on `tickets(repo, issue_number) WHERE issue_number IS NOT NULL AND state IN ('working','waiting','needs_you','pr_ready')` (`internal/tickets/store.go:92-93, 719`).
   - Rate-limited by `max_jobs_per_hour: 10` (`homelab-infra:config.yaml:54`).
   - **Cross-namespace gap:** `"github:owner/repo#42"` ≠ `"run:owner/repo#42"` ≠ `"run:planner-42"`. Calling Run API for an issue already labeled `ready-for-agent` creates a **duplicate job**.
3. **Trigger & `on_merge` Intents:**
   - `pending_triggers.source_key` is `UNIQUE` (`internal/tickets/store.go:220`):
     - Step trigger: `"trigger:" + run.ID + ":" + trig.Step` (`internal/engine/engine.go:944`). Note: re-running a parent job creates a new `run.ID`, so pre-gate triggers **can fire again** on a full rerun (not on post-gate resume; `docs/factory.md:402-406`).
     - `on_merge`: `"on_merge:<parentID>:<idx>:<preset>"` (`internal/engine/engine.go:986`) — fires **at most once per parent job ID** when its PR merges.
4. **Per-job & per-schedule guards:**
   - `one_active_agent_run` (`runs(ticket_id) WHERE kind='agent' AND status IN ('queued','running')`; `internal/tickets/store.go:105`).
   - `one_active_ticket_per_schedule` (`tickets(source) WHERE source LIKE 'schedule:%' AND state IN ('working','waiting')`; `internal/tickets/store.go:721`).

### 3.4 Timeout Implications (`50m` Run / `15m` Idle Timeout)

- **Step `idle_timeout` vs. remaining run time (`internal/runner/workspace.go:545-555`):**
  ```go
  timeout := remaining
  if step.TimeoutMillis > 0 {
      timeout = min(timeout, time.Duration(step.TimeoutMillis)*time.Millisecond)
  }
  idle := DefaultIdleTimeout // 15m
  if step.IdleTimeoutMillis > 0 {
      idle = time.Duration(step.IdleTimeoutMillis) * time.Millisecond
  }
  if idle >= timeout {
      idle = 0
  }
  ```
  - Machinist's `15m` idle timeout is **50% more forgiving** than Sandcastle's `10m` (`Orchestrator.ts:386`), and `machinist agent` sets `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` for Claude Code so background subagents wait cleanly (`docs/factory.md:162-167`).
  - Subtle edge case: if a step has `< 15m` remaining (e.g., `timeout: 10m` on `plan`, `publish`, `merge-gate`), `idle >= timeout` silently disables `idle_timeout` and relies solely on the step/run wall-clock timeout.
- **Total `50m` run budget vs. Sandcastle's `maxIterations: 100`:**
  - In `homelab-infra`'s `default` pipeline, the step caps sum to `5+15+15+15+10+10+5 = 75m` (plus unbounded `implement`!) — all sharing **one `50m` run ceiling** (`factory.yaml:15`).
  - An `implement` step taking `25m` plus `verify` (`5m`) + `review` (`10m`) + `revise` (`10m`) **hits `50m` and times out** before `publish` runs.
  - Because `run_timeout: 50m` is constrained by the **1-hour GitHub App installation token ceiling** (`homelab-infra:config.yaml:19-20`), any long-running wave cannot wait inside a single job for 3 child jobs or CI checks — it must release the slot immediately (just as `machinist merge` does) or split phases into separate jobs / gate-paused runs.
- **Gate wait time does NOT burn `50m`:** `docs/factory.md:332-334` confirms overall job timeout counts *running time only*; pausing at a `gate:` saves `remaining_timeout_ms` and frees the runner slot.
- **No mid-run timeout on `PR` checks:** `machinist merge` finishes at once, so CI latency (e.g., 5–15m per PR × 3 concurrent PRs + `UpdateBranch` reruns) does **not** consume any runner slot or the `50m` budget.
- **Checkpointing on failure/timeout:** When a step after `checkout` fails or hits `50m` timeout, Machinist saves a checkpoint (up to `4 MiB`) if possible (`internal/runner/workspace.go:363-367`), allowing human resume from a later step. Unlike Sandcastle's `branchStrategy: { type: "branch" }`, however, **unpushed commits in a timed-out pod are lost unless captured in that `<= 4 MiB` checkpoint or `change.patch`**.
- **Failure visibility on `homelab-infra`'s `default` pipeline:** Because `publish` runs *after* `verify`, `review`, and `revise`, a job that hits `50m` during `revise` never pushes `machinist/<job-id>` to GitHub — unlike Sandcastle, which keeps partial commits on local `sandcastle/issue-{id}` for the next cycle.

---

## 4. Summary of Key Architectural Implications for #39 and #40

1. **Deterministic issue-branch reuse is NOT native in Machinist.** If cross-wave retry preservation is desired, either: (a) keep reusing the **same Machinist job ID** (via `rerun` / `Reply` / `StewardRequeue`), (b) push partial commits from a step before exiting, or (c) accept fresh `machinist/<new-job-id>` attempts per wave with idempotent Run API keys (e.g. `planner:<repo>:issue-<id>:wave-<n>` vs. `planner:<repo>:issue-<id>`).
2. **Dynamic fan-out (0..3 issues per wave) requires a caller outside YAML `trigger:`.** Static `trigger:` steps cannot conditionally fan out N jobs from runtime JSON, and Machinist forbids cycles in `trigger:`/`on_merge:`. Any Planner agent that dispatches child jobs dynamically needs Run API access (via control plane / bridge / scoped runner token) rather than static `trigger:` steps.
3. **Avoid double-dispatch with `github_issues`.** Do **not** label issues with `ready-for-agent` if an external/Planner orchestrator also calls `POST /machinist/run`, because `github:<repo>#<num>` and `run:<key>` live in separate `source_key` namespaces and `RunRequest` bypasses `one_active_ticket_per_issue`.
4. **Watch the `auto_merge: false` + PR Steward window.** Under `auto_merge: false`, Machinist stops watching a PR once its checks pass (`LeftOpen`), so PR Steward won't re-run for a *later* merge conflict introduced by a sibling PR in the same wave. Wave-level convergence under `auto_merge: false` requires either human conflict resolution/branch updates, a wave-watcher/bridge, or enabling `auto_merge: true` on selected pipelines/repos.
5. **Respect `50m` wall-clock budget and `64 KiB` gate details.** Keep Planner jobs lightweight (`plan` only, no implementation inside the Planner job), avoid waiting inside any pod for child jobs or CI, and format any approval gate `details` file as concise plain text (rendered via `<pre>`, not Markdown).
6. **Do not rely on `on_merge:` / `trigger:` for non-default `base_branch` targets.** Neither supports passing `base_branch` today; integration-branch waves require Run API dispatch or `github_issues` `base:<branch>` labels.
