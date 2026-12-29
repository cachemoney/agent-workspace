# Machinist Homelab Dispatch Seams, Archestra MCP, and Webhook Bridge

- **Ticket:** [cachemoney/agent-workspace#36](https://github.com/cachemoney/agent-workspace/issues/36)
- **Date:** 2026-12-29
- **Primary sources inspected:**
  - `repositories/machinist` at commit `9e9b52cfcaff5c862e0a43f45d2f0bbde0116415` (fork `main`, synced with upstream `owainlewis/machinist` `0f337e75`)
  - `cachemoney/homelab-infra` on branch `main` at commit `7f490f544bca8bab756fc1e3159566709e15cff4`
  - Note: `homelab-infra` image Dockerfiles currently pin `MACHINIST_COMMIT=55596de92d8c5bed2f245d55d990490f6993b9bd` (earlier than submodule `HEAD` `9e9b52cf`; see [Drift note](#commit-pin-drift)).
  - GitHub REST API docs and live probe against `repos/cachemoney/agent-workspace/issues/36/dependencies/blocked_by`.

## Executive Summary

- **Hard concurrency ceiling in homelab is 3 jobs** (`slots: 3` in `runner-configmap.yaml`, `count/jobs.batch: "3"` and `count/pods: "3"` excluding the resident egress proxy in `agents/quota.yaml`). Dispatching `N > 3` jobs queues the remainder.
- **No agent-pod path to Machinist exists today, and adding a `run`-scoped token to Archestra carries a self-approval hazard.** Machinist's `run` scope bundles `run_job`, `cancel_job`, `approve_job`, `deny_job`, and `rerun_job` together with no spawn-only scope; handing it to an agent pod would let a prompt-injected agent approve its own `gate:` steps. `tests/gitops/test_machinist_images.py` explicitly forbids referencing `machinist-control-plane` or `machinist-run` in baked runner configs, and `agent-isolation` NetworkPolicy blocks egress from `machinist-agents` to `machinist-control-plane:7341`.
- **`machinist-webhook-bridge` (`bridge.py`) is currently PR-feedback-only** (`pull_request_review_comment.created`, `pull_request_review.submitted`, `issue_comment.created` on PRs; non-PR issues are dropped with `not_pull_request`). Its `MACHINIST_TIMEOUT_SECONDS` is capped at `<= 4.5s` (deployed `4s`), making synchronous fan-out of `N` serial `POST /machinist/run` calls fragile without redesigning it to queue/respond fast or run async.
- **Machinist's control-plane primitives do not support dynamic `N`-child fan-out or native `blockedBy` dependencies.** `trigger:` and `on_merge:` are static YAML validated verbatim against `factory.yaml`. `github_issues` enforces 1-issue-1-job, `allowed_users: [cachemoney]` verified via timeline events (so bot-applied labels fail closed), and an in-memory rolling `max_jobs_per_hour: 10` cap. `POST /machinist/run` accepts `key`, `pipeline`, `base_branch`, `vars`, `runs_on`, `prompt`, `harness`, and `model`, but **not** `parent_id`.
- **GitHub App tokens inside runners (`issues:write`) can read/write native `blocked_by` and `sub_issues` APIs for the job's single repo**, though cross-repo dependencies/sub-issues require access to both repos, which a single-repo installation token lacks.

## Commit Pin Drift

| Location | Commit | Notes |
| --- | --- | --- |
| `repositories/machinist` submodule `HEAD` | `9e9b52cfcaff5c862e0a43f45d2f0bbde0116415` | Fork `main` after merging upstream `0f337e75` (includes `codex_sandbox`, setup/capacity docs). |
| `homelab-infra` `images/machinist-control-plane/Dockerfile` & `images/machinist-runner/Dockerfile` | `55596de92d8c5bed2f245d55d990490f6993b9bd` | Predates upstream `0f337e75`. Does not contain commits from `9e9b52cf` (e.g., `codex_sandbox`). |

Both commits lack native `blockedBy` / `blocked_by` / sub-issue handling.

---

## 1. Machinist MCP Server & Archestra MCP Gateway

### Machinist MCP server (`POST /mcp`)

- **Endpoint & transport:** `mux.HandleFunc("/mcp", s.handleMCP)` in `repositories/machinist/internal/controlplane/server.go:611`; Streamable HTTP JSON-RPC 2.0 (`POST` only) supporting protocol versions `2025-11-25`, `2025-06-18` (default), `2025-03-26`, and `2024-11-05` (`internal/controlplane/mcp_http.go:25-44, 259-290`). Supports single requests, notifications, and JSON-RPC batch arrays.
- **Auth & token scopes:** Uses the same bearer tokens as the Run API (`Authorization: Bearer <token>`):
  - Rejects missing/invalid tokens with `401`.
  - Rejects legacy unscoped `RoleAll` (`""`) tokens with `403` when `publicAuthActive(cfg)` is true (`cfg.Auth.GitHub.Enabled || isPublicNonLoopback(cfg.Server.PublicURL)` — `internal/controlplane/auth.go:72-74`, `mcp_http.go:277-280`). Homelab sets `server.public_url: https://machinist.home.mezmo.dev` (`config.yaml:14`), so `publicAuthActive` is **true** and typed scoped tokens are required.
  - Rejects runner tokens (needs `tickets.RoleOperator` / `ScopeRead` — `mcp_http.go:281-284`, `internal/tickets/store.go:2859-2860`).
  - `canonicalHostOnly` explicitly exempts Bearer-authenticated requests to `/api/`, `/machinist/`, and `/mcp` (`internal/controlplane/host.go:106-110`), so cluster-internal calls to `http://machinist-control-plane.machinist-system.svc.cluster.local:7341` work.
  - Scopes defined in `internal/tickets/store.go:2845-2851`:
    - `read` (`ScopeRead`): read-only tools.
    - `run` (`ScopeRun`): includes `read` **plus** all mutating job/gate actions. There is **no** spawn-only (`run_job`-only) scope and **no** repo-restricted token scope.
    - `""` / full operator (`ScopeAll`): required for token/project management and `DELETE`.
- **Exposed tools (`internal/controlplane/mcp_http.go:93-250`, `docs/mcp.md:36-49`):**

| Tool | Scope | Notable Arguments / Behavior |
| --- | --- | --- |
| `list_jobs` | `read` | `repo`, `state` (`queued`, `running`, `waiting`, `waiting_for_ci`, `needs_you`, `done`, `failed`, `cancelled`), `source`, `limit` (`1–200`, default `50`). |
| `list_automations` | `read` | No args. Lists automations with `schedule`, `next_due`, `last_job`. |
| `run_job` | `run` | Either `automation` (mutually exclusive with `repo`/`prompt`/`pipeline`/`key`/`vars`) OR custom job (`repo`, `prompt`, optional `base_branch`, `pipeline`/`preset`, `vars`, `harness`, `model`, `key`). `repo` is top-level (rejected inside `vars`, `mcp_http.go:903-905`). Sets `Origin: tickets.OriginMCP`. Does **not** accept `parent_id` or `runs_on`. |
| `get_job` | `read` | `id`. Returns state, `vars`, `steps`, `current_step`, `latest_action`, `gate`, `parent_id`, `children`, `pr_url`, `merge_gate`, `summary`, `tokens`, `cost_usd`, `scores`. |
| `get_job_output` | `read` | `id`, optional `step`, `after`, `run_id`, `max_bytes` (`1–131072`, default `32768`). |
| `cancel_job` | `run` | `id`. Cancels `queued`, `running`, or `waiting` job; leaves PR open. |
| `approve_job` | `run` | `id`, optional `reason` (`<= 1024` bytes). Resumes a `waiting` approval gate. |
| `deny_job` | `run` | `id`, optional `reason` (`<= 1024` bytes). Cancels a `waiting` approval gate. |
| `rerun_job` | `run` | `job_id`. Starts a new attempt for an ended job. |
| `get_stats` | `read` | `days` (`1–90`, default `14`), optional `repo`. |

### Archestra MCP Gateway in `cachemoney/homelab-infra`

- **Deployment & config:** [`gitops/platforms/archestra/helmrelease.yaml`](https://github.com/cachemoney/homelab-infra/blob/7f490f544bca8bab756fc1e3159566709e15cff4/gitops/platforms/archestra/helmrelease.yaml) deploys `archestra-platform` chart `1.5.0-rc.30` in namespace `archestra` (`replicaCount: 1`, `worker.enabled: false`, `codeRuntime.enabled: false`, `ARCHESTRA_AGENT_RUNTIME_ALLOW_PRIVILEGED: "false"`, `ARCHESTRA_PROCESS_TYPE: all`).
- **Database-backed config & secrets:** `ARCHESTRA_FILE_STORAGE_PROVIDER: db` and `ARCHESTRA_SECRETS_MANAGER: DB`. Its `ExternalSecret` (`gitops/platforms/archestra/external-secret.yaml`) syncs only `auth-secret`, `session-secret`, `secrets-encryption-secret`, `offer-signing-secret`, and LLM proxy keys (`vllm-api-key`, `openai-api-key`, `anthropic-api-key`, `gemini-api-key`). **No GitOps manifest or test in `cachemoney/homelab-infra` registers Machinist's `/mcp` server or a Machinist token in Archestra** — any gateway/tool bindings inside Archestra live solely in its PostgreSQL DB and cannot be verified from GitOps alone.
- **How `machinist-agents` pods reach Archestra:**
  - `gitops/platforms/machinist/agents/networkpolicy.yaml:44-49` permits TCP egress from `app: machinist-agent` pods to `namespaceSelector: kubernetes.io/metadata.name: archestra` on port **`9000`**.
  - `images/machinist-runner/Dockerfile:184` defaults `ARCHESTRA_MCP_URL` to `http://archestra-platform.archestra.svc.cluster.local:9000/v1/mcp/${ARCHESTRA_FACTORY_GATEWAY_ID}` (default build arg `ARCHESTRA_FACTORY_GATEWAY_ID=factory`, line `53`). Both `ARCHESTRA_MCP_URL` and `ARCHESTRA_MCP_TOKEN` are also injected via the `machinist-agent` `ExternalSecret` (`gitops/platforms/machinist/agents/external-secret.yaml:36-39`, from OpenBao key `machinist/agent`).
  - `NO_PROXY` / `no_proxy` bypass `machinist-egress` for `archestra-platform.archestra.svc.cluster.local` (`Dockerfile:185-186`).
  - All 4 harnesses wire the single `archestra_factory` server with `Authorization: Bearer ${ARCHESTRA_MCP_TOKEN}`:
    - Claude: `images/machinist-runner/config/claude-mcp.json` + wrapper `bin/claude` (`--mcp-config ... --strict-mcp-config`)
    - OpenCode: `images/machinist-runner/config/opencode.json` (`OPENCODE_CONFIG=/etc/machinist/runner/opencode.json`) + wrapper `bin/opencode` (`run --auto`)
    - Pi: `images/machinist-runner/config/pi/mcp.json` + wrapper `bin/pi` (copies configs into writable `PI_CODING_AGENT_DIR`)
    - Codex: `images/machinist-runner/config/codex-config.toml.tmpl` rendered to `/etc/codex/config.toml` + wrapper `bin/codex` (`-c mcp_servers.archestra_factory.url=...`)
- **Explicit anti-coupling contract:** `tests/gitops/test_machinist_images.py:249-252` fails CI if any baked runner config contains `"machinist-control-plane"` or `"machinist-run"`.
- **Can an agent pod safely dispatch child jobs via Archestra today?**
  - **Not safely without a new narrow dispatch seam.** Even if Archestra exposed only `run_job` (blocking `approve_job`/`deny_job`/`cancel_job`/`rerun_job` at the gateway layer), three gaps remain:
    1. Archestra's backing Machinist credential would still hold full `run` scope (including `approve_job`), so security would depend entirely on Archestra gateway ACL correctness and prompt/DB isolation rather than least-privilege tokens.
    2. `run_job` has no repo scoping, no rate limit / fan-out cap, and no `parent_id` linking.
    3. Direct pod-level prompt injection could call `run_job` arbitrarily across all connected repositories (including `homelab-infra` and `misc`) with arbitrary `harness`/`model`/`pipeline` overrides.
  - Because Archestra's `factory` gateway tool allowlist is DB-managed (not in GitOps), verify its live contents out-of-band before assuming anything about what is currently exposed there.

---

## 2. `machinist-webhook-bridge`

Sources in `cachemoney/homelab-infra` (`7f490f54`):
- [`images/machinist-webhook-bridge/bridge.py`](https://github.com/cachemoney/homelab-infra/blob/7f490f544bca8bab756fc1e3159566709e15cff4/images/machinist-webhook-bridge/bridge.py) (753 lines, zero-dependency Python 3.13 stdlib HTTP server)
- [`images/machinist-webhook-bridge/tests/test_bridge.py`](https://github.com/cachemoney/homelab-infra/blob/7f490f544bca8bab756fc1e3159566709e15cff4/images/machinist-webhook-bridge/tests/test_bridge.py)
- [`images/machinist-webhook-bridge/Dockerfile`](https://github.com/cachemoney/homelab-infra/blob/7f490f544bca8bab756fc1e3159566709e15cff4/images/machinist-webhook-bridge/Dockerfile)
- `gitops/platforms/machinist/webhook-bridge-{deployment,ingress,service,serviceaccount}.yaml`

### Deployment & Exposure

- **Public ingress:** `hooks.orcl.mezmo.dev` `path: /webhooks/github` (`pathType: Exact`) via Traefik `web` entrypoint (`webhook-bridge-ingress.yaml:16-30`); TLS terminated at Cloudflare Tunnel. All other paths return `404`; non-`POST` on `/webhooks/github` returns `405`.
- **Pod posture:** `replicas: 1`, `automountServiceAccountToken: false`, `runAsNonRoot: true`, UID/GID `1000`, `readOnlyRootFilesystem: true`, `capabilities.drop: [ALL]`, `10m/32Mi` req, `100m/64Mi` limit (`webhook-bridge-deployment.yaml`).
- **Configured env (`webhook-bridge-deployment.yaml:65-91`):**
  - `LISTEN_ADDR=0.0.0.0:8080`
  - `MACHINIST_URL=http://machinist-control-plane.machinist-system.svc.cluster.local:7341`
  - `ALLOWED_USERS=cachemoney`
  - `ALLOWED_AUTHOR_ASSOCIATIONS=OWNER,MEMBER,COLLABORATOR`
  - `ALLOWED_REPOS=cachemoney/tools,cachemoney/homelab-infra,cachemoney/agent-skills,cachemoney/misc` (note: `cachemoney/picture-book-studio` is in `config.yaml` `github.repositories` but **not** in `ALLOWED_REPOS` here!)
  - `MACHINIST_TIMEOUT_SECONDS="4"` (hard-validated in `(0, 4.5]` in `bridge.py:299-303`)
  - `MACHINIST_PIPELINE` is **unset** in the Deployment (defaults to `""`, so Machinist picks `default_pipeline`).
  - Secrets from `machinist-webhook-bridge-secrets`: `GITHUB_WEBHOOK_SECRET`, `MACHINIST_TOKEN`.

### Handled GitHub Events & Actions Today (`bridge.py:55-169, 608-617`)

| `X-GitHub-Event` | `action` | Conditions | Result |
| --- | --- | --- | --- |
| `ping` | any | valid HMAC | `200 {"status": "pong"}` |
| `pull_request_review_comment` | `created` | integer PR number | Parsed & dispatched |
| `pull_request_review` | `submitted` | integer PR number; non-empty body OR `review.state == "changes_requested"` | Parsed & dispatched |
| `issue_comment` | `created` | **`issue.pull_request` dict must exist** (plain issues rejected with `"not_pull_request"`, `bridge.py:139-140`) | Parsed & dispatched |
| Everything else | any | — | `200 {"status": "ignored", "reason": "unsupported_event_or_action"}` |

### Auth, Authorization, & Deduplication Rules

1. **Request validation (`bridge.py:567-606`):** Requires explicit `Content-Length` (rejects `Transfer-Encoding` with `411`), `<= 1 MiB` body (`MAX_BODY_BYTES=1048576`), valid JSON object.
2. **GitHub HMAC auth (`bridge.py:222-228`):** Verifies raw body against `GITHUB_WEBHOOK_SECRET` using `X-Hub-Signature-256` (`^sha256=[0-9a-f]{64}$`) and `hmac.compare_digest`. Returns `401` on mismatch.
3. **Actor/noise filtering (`bridge.py:626-634`):** Ignores `actor_type == "bot"`, bodies containing `<!-- machinist -->`, and PRs with `state != "open"`.
4. **Fail-closed authorization (`bridge.py:189-219`):**
   - `repo` non-empty and in `ALLOWED_REPOS` (case-insensitive).
   - `actor_login` AND `sender_login` AND `pr_author_login` all in `ALLOWED_USERS`.
   - `author_association` (and `pr_author_association` if present on `issue_comment`) in `ALLOWED_AUTHOR_ASSOCIATIONS`.
   - Same-repo anti-fork check (`_check_same_repo_pr`, `bridge.py:172-186`): requires `head.repo.full_name == base.repo.full_name` and matching repo IDs when present.
5. **Deduplication (`bridge.py:331-373`):**
   - In-memory thread-safe LRU `IdempotencyCache` (`DEDUPE_MAX_ENTRIES=4096`), cleared on restart.
   - Key format: `gh-pr-hook:{repo}:{pr_number}:{event}:{entity_id}` (fallback `:delivery:{delivery_id}`, or `sha256:` content hash). Over 200 bytes compacted deterministically to `gh-pr-hook:sha256:<hex>`.
   - Sent both as `X-Idempotency-Key` header and `body.key` on `POST /machinist/run` (so Machinist's DB provides durable idempotency across bridge restarts).
6. **Machinist dispatch (`bridge.py:451-519`):**
   - First runs `GET /machinist/jobs?repo={repo}` using `Authorization: Bearer $MACHINIST_TOKEN`.
   - Matches most recently updated job with `pr_number == evt.pr_number` and matching `vars.repo`.
   - If found: `POST /machinist/jobs/{id}/rerun` (`409` → `200 {"status": "already_active"}`).
   - Otherwise: `POST /machinist/run` with `key`, `vars: {"repo": evt.repo}`, `prompt`, optional `base_branch`, optional `pipeline`.
   - Upstream timeout → `504`; non-2xx → `502` without leaking token.

### Fit for Wave Dispatch

- **Cannot dispatch a wave as-is:** It ignores non-PR `issue_comment`, `issues`, `pull_request` (e.g., `closed`/`merged`), `workflow_run`, and `label` events, and does not parse structured payloads or issue artifacts.
- **Strong existing foundation if extended:** It already sits on the public webhook ingress (`hooks.orcl.mezmo.dev`), holds a Machinist Bearer token inside `machinist-system`, and enforces strict HMAC + fail-closed user/repo/anti-fork checks.
- **Key constraints when extending `bridge.py`:**
  1. **Timeout budget:** `MACHINIST_TIMEOUT_SECONDS` is capped at `4.5s`; dispatching `N` jobs synchronously in one webhook request risks `504` retries. An async background queue/worker (or higher-budget decoupled consumer) should ack GitHub quickly and call `POST /machinist/run` with deterministic per-wave/per-item `key`s (`wave:<plan_id>:<item_id>`).
  2. **GitHub read access:** `bridge.py` currently has **no GitHub API token** — it only receives webhook payloads. Reading issue bodies, comments, `blocked_by` state, or repo artifacts would require either embedding the manifest in the triggering webhook event or adding a least-privilege read token/App key to the bridge (avoid widening its blast radius unnecessarily).
  3. **Repo list drift:** Add `cachemoney/picture-book-studio` to `ALLOWED_REPOS` if it is in scope for webhook dispatch.

---

## 3. Machinist Control-Plane Primitives

### `trigger:` steps & `on_merge:`

Sources: `docs/factory.md:360-427`, `internal/engine/engine.go:915-999, 1000-1070`, `internal/tickets/triggers.go`.

- **Strictly static, declared in `factory.yaml`:** Load-time validation checks target existence, required inputs, no reserved `repo` override, and DAG acyclicity across combined `trigger:` + `on_merge:` edges.
- **Control plane enforces exact declaration match (`internal/engine/engine.go:924-931`):**
  ```go
  declared, ok := allowed[trig.Step]
  if !ok { ... continue }
  if trig.Preset != declared.Preset || !maps.Equal(trig.Vars, declared.Vars) {
      ... continue
  }
  ```
  An agent or script **cannot** dynamically choose `N`, target pipelines, prompts, or `vars` values at runtime.
- **What child jobs inherit:** Parent's `repo`, initial `prompt`, `source: "trigger"`, `parent_id`, `source_url`, matching parent `vars` overlaid with declared trigger `vars`, `MACHINIST_PARENT_JOB_ID`, and (for `on_merge`) `MACHINIST_MERGE_SHA`.
- **Execution & durability:** Sandbox-safe (no mid-run control-plane callback); runner records triggered intents and reports them at run completion or gate pause. Persisted transactionally in `pending_triggers` with idempotent `SourceKey`:
  - `trigger:<run_id>:<step>` (`internal/engine/engine.go:944`)
  - `on_merge:<parent_id>:<idx>:<preset>` (`internal/engine/engine.go:986`)
  - Drained best-effort after transitions and on every `1s` engine tick (`tickInterval = time.Second`, `engine.go:24, 410`).
- **Rerun nuance:** Rerunning a parent from scratch can re-fire `trigger:` steps (new `run_id`); resuming past a gate does not re-fire pre-gate triggers. `on_merge:` fires once per parent job when its PR merges (never if parent is `cancelled` or PR closes unmerged).

### `github_issues` Poller

Sources: `docs/github-issues.md`, `internal/sources/github_issues.go`, `internal/sources/tracker.go`, `internal/controlplane/server.go:381-453`, homelab `config.yaml:44-50`.

- **Homelab settings (`config.yaml:44-50`):**
  - `label: ready-for-agent`
  - `allowed_users: [cachemoney]` (matched case-insensitively)
  - `poll_seconds: 45` (code min `10`, default `60`)
  - `max_jobs_per_hour: 10`
  - Watches all 5 repos in `github.repositories`. Uses `github.app` cached installation tokens (`app.CachedToken`, `server.go:433-436`).
- **Actor verification (fails closed):** Calls `GET /repos/{owner}/{repo}/issues/{number}/timeline?per_page=100` (up to `20` pages = `2,000` events, `github_issues.go:26, 200-239`). Finds the latest `labeled`/`unlabeled` event for the trigger label; returns empty actor (ignored) if missing, subsequently unlabeled, not in `allowed_users`, or timeline exceeds 20 pages. **If an agent/bot applies `ready-for-agent`, the poller ignores it** because `machinist-homelab-bot[bot]` is not in `allowed_users`.
- **Per-issue labels:**
  - `pipeline:<name>` (or legacy `preset:<name>`): case-insensitive prefix; conflicts, unknown names, or pipelines with required inputs (no `default:`) block pickup and post one error comment per trigger labeling (`tracker.go:200-236, 560-574`).
  - `base:<branch>`: case-insensitive prefix; overrides `github_issues.base`; conflicts or invalid git branch names block pickup with one error comment (`tracker.go:243-280`).
- **1-issue-1-job dedupe:** `Assignment.Key` is `"github:<owner>/<repo>#<number>"` (`github_issues.go:175`). Follow-up comments from `allowed_users` after job start (and once job ends) rerun the *same* job on the *same* branch (`tracker.go:400-467`). Status comments carry `<!-- machinist -->` so Machinist ignores its own comments.
- **Rate limit (`max_jobs_per_hour`) caveat:** Tracked in an **in-memory** rolling slice `started []time.Time` on `Poller` (`internal/sources/tracker.go:322, 650-672`). Restarting the control plane resets this counter.
- **Cancel on unlabel/close:** Removing the trigger label or closing/deleting the issue cancels the active job (`docs/github-issues.md:148-150`).
- **No dynamic `vars`:** Pipelines used via `github_issues` cannot declare required inputs without defaults (`server.go:404-406`).

### Automations

Sources: `docs/factory.md:729-800`, `internal/sources/schedule.go`.

- File-based (`factory/automations/*.md`; **empty** in homelab today — `machinist-factory-automations` ConfigMap has no files) or DB-backed via UI/API.
- Polled every `30s` (`scheduleInterval`, `schedule.go:23`); supports optional `schedule` (cron), `timezone`, `repo`, `base_branch`, `pipeline`/`preset`, `harness`, `model`, `runs_on`, `vars`.
- **One active job per automation:** Will not start a new job while its previous job is active or `waiting` at a gate; missed cron runs collapse into one.
- **Gate restriction:** An automated job reaching a `gate:` step without `timeout:` fails immediately.
- Manual trigger via `POST /api/v1/automations/{name}/run` or MCP `run_job(automation=...)`.

### Run API (`POST /machinist/run`)

Sources: `docs/run-api.md`, `internal/sources/run.go:37-94`, `internal/controlplane/run_http.go:164-184`.

- **Auth:** Requires `ScopeRun` (`run` or full operator token) via `Authorization: Bearer` (`server.go:631`).
- **Request fields (`sources.RunRequest`, `internal/sources/run.go:37-49`):**
  - `key` (required, `<= 200` bytes; stored as `run:<key>`). Duplicate key returns existing job with `200`; new job returns `201`.
  - `pipeline` (optional, legacy alias `preset`).
  - `base_branch` (optional, validated via `protocol.ValidateBaseBranch`).
  - `vars` (string map; `vars.repo` required and must be connected; pipeline inputs `<= 1024` bytes each, undeclared or missing required inputs return `400`).
  - `runs_on` (optional runner label override).
  - `prompt` (required; first line becomes title, capped at 80 runes).
  - `harness`, `model` (optional overrides).
  - **Does NOT accept `parent_id`** — `ParentTicketID` is only populated by internal `Intake.Trigger` (`internal/sources/run.go:110-135`), not `Intake.Run`.
- **Other relevant routes (`server.go:631-640`):** `GET /machinist/jobs` (note: `?repo=...&source=...`, default/max limit `200` — `tickets/store.go:372`), `GET /machinist/jobs/{id}` (returns `children`), `POST /machinist/jobs/{id}/{approve,deny,cancel,rerun}`, `DELETE /machinist/jobs/{id}` (full operator token only).

### Native GitHub `blockedBy` / Sub-Issue Handling in Machinist

- **None.** Searching `repositories/machinist/internal` and `repositories/machinist/docs` for `blockedBy`, `blocked_by`, `sub_issue`, `sub-issue`, and `dependencies` returns **zero** GitHub issue dependency handling (only package dependency mentions and `rowid` DB docs).

---

## 4. Runner Sandbox, Tools, Egress, GitHub App Permissions, & `sync-factory.py`

### Sandbox Isolation & Concurrency (`cachemoney/homelab-infra`)

- **`machinist-agents/quota.yaml`:**
  - `machinist-agent-quota` (excludes `PriorityClass: machinist-egress`): `count/pods: "3"`, `requests.cpu: "1500m"`, `requests.memory: "3Gi"`, `limits.cpu: "6"`, `limits.memory: "12Gi"`.
  - `machinist-agents-namespace-quota`: `count/jobs.batch: "3"`, `count/pods: "4"` (3 agents + 1 egress proxy).
  - `machinist-agent-limits` LimitRange: default req `500m / 1Gi`, default/max limit `2 / 4Gi`.
- **`runner-configmap.yaml`:** `slots: 3`, `runtime_class_name: ""` (standard `runc`), `workspace_size_limit: 10Gi`, `proxy_url: http://machinist-egress:3128`.
- **`machinist-agents/networkpolicy.yaml`:**
  - `agent-isolation`: `ingress: []`; egress **only** to:
    1. `app: machinist-egress` TCP `:3128`
    2. `kube-system` `k8s-app: kube-dns` UDP/TCP `:53`
    3. `192.168.1.54/32` TCP `:8317` (CLIProxyAPI)
    4. namespace `archestra` TCP `:9000` (Archestra MCP Gateway)
  - LAN, NAS, Proxmox, Tailnet, Platform DB, Kubernetes API, and `machinist-control-plane:7341` remain blocked.
- **`machinist-agents/egress-deployment.yaml` (`machinist sandbox proxy`):**
  - Exact `--allow=` list (14 hosts, HTTPS `:443` only, private CIDRs denied by `proxy-isolation`):
    `chatgpt.com`, `auth.openai.com`, `api.openai.com`, `api.anthropic.com`, `registry.npmjs.org`, `proxy.golang.org`, `storage.googleapis.com`, `sum.golang.org`, `pypi.org`, `files.pythonhosted.org`, `github.com`, `codeload.github.com`, `api.github.com`, `uploads.github.com`.
- **`machinist-runner` RBAC (`agents/rbac.yaml`):** Least-privilege namespaced Role in `machinist-agents` (`batch/jobs`, `pods`, `pods/exec`, `pods/log`, `secrets/machinist-agent`, `deployments/machinist-egress`, `networkpolicies/{agent-isolation,proxy-isolation}`).

### Installed Tools in `images/machinist-runner/Dockerfile`

- **Base image:** `node:22.22.2-bookworm-slim` (provides `node`, `npm`). Runs as UID/GID `1000` (`agent`).
- **System packages (`apt`):** `build-essential`, `ca-certificates`, `curl`, `ghostscript`, `git`, `jq`, `openssh-client`, `poppler-utils` (`pdfimages`), `procps`, `python3`, `python3-yaml`, `ripgrep`, `shellcheck`, `xz-utils`.
- **Pinned binaries/toolchains:**
  - `machinist` (built from `MACHINIST_COMMIT`)
  - `go` / `gofmt` (`1.26.6`)
  - `gh` (`2.102.0`, SHA-256 verified)
  - `uv` / `uvx` (`0.13.12`, SHA-256 verified)
  - `typst` (`0.15.1`)
- **Harnesses (npm global, wrapped under `/usr/local/lib/machinist-runner/bin`):**
  - `@earendil-works/pi-coding-agent@1.12.0` (`pi`)
  - `opencode-ai@1.19.6` (`opencode`)
  - `@anthropic-ai/claude-code@2.1.358` (`claude`)
  - `@openai/codex@0.180.0` (`codex`)
- **Note:** `machinist-control-plane/Dockerfile` additionally installs `kubectl` (`v1.36.4`) and `gh` (`2.102.0`, verified `--slurp`), `ca-certificates`, `curl`, `git`, `procps`, `python3` — it does **not** run agent steps.

### GitHub App Permissions & Native `blockedBy` / Sub-Issues API Access

- **App config (`config.yaml:36-42`, `repositories/machinist/internal/githubapp/app.go:39-48`):**
  - Homelab App: `machinist-homelab-bot` (ID `6425073`).
  - Token lifetime: `1 hour` (`TokenLifetime = time.Hour`). Kubernetes runs keep the single startup token for the entire run (`run_timeout: 50m` in `config.yaml:19`); kuberunner fails any run whose timeout exceeds 1 hour before launching a pod (`docs/github-app.md:160-163`).
  - Scoped to **one repository** per run (`repositories: [name]`).
  - Exact requested permissions (`githubapp/app.go:41-48`):
    - `contents`: `write`
    - `pull_requests`: `write`
    - `issues`: `write`
    - `checks`: `read`
    - `statuses`: `read`
    - `actions`: `read`
    - (`metadata`: `read`, implicit)
    - **No** `workflows` permission (pushes touching `.github/workflows/` are rejected).
- **Token injection in kuberunner (`internal/kuberunner/sandbox.go:177-244`):**
  - `stepEnvironment` strips `HOME`, `GH_TOKEN`, `GITHUB_TOKEN`, and `KUBERNETES_*` from the pod's inherited environment.
  - `readToken` reads the per-run GitHub App installation token delivered over `pods/exec` stdin (and immediately deletes the exchange file). Falls back to Secret `GH_TOKEN` only when no per-run token was supplied.
- **Can a runner query/mutate GitHub native `blockedBy` & sub-issues APIs?**
  - **Yes, within the job's single repo.** Per GitHub REST API docs:
    - Issue dependencies (`GET/POST/DELETE /repos/{owner}/{repo}/issues/{issue_number}/dependencies/blocked_by` and `/dependencies/blocking`) require **Issues: `read`** (for `GET`) / **`write`** (for `POST`/`DELETE`).
    - Sub-issues (`POST /repos/{owner}/{repo}/issues/{issue_number}/sub_issues`) require **Issues: `write`** (and read for listing).
    - Both support GitHub App installation access tokens.
    - Verified live: `gh api repos/cachemoney/agent-workspace/issues/36/dependencies/blocked_by` returned HTTP 200 (`0`).
  - **Single-repo limit:** Because each run token is scoped to `[name]` only, **cross-repo** `blocked_by` links or sub-issues (e.g., `homelab-infra` blocked by `agent-workspace`) cannot be read or written from a single runner pod's GitHub App token.
  - **Egress check:** `api.github.com` is in `machinist-egress`'s `--allow` list, so `gh api` (REST & GraphQL) works from inside runner pods.

### How `sync-factory.py` Deploys Factory Changes

Source: `gitops/platforms/machinist/sync-factory.py`, `deployment.yaml:59-185`, `kustomization.yaml:24-66`.

1. **In-place ConfigMaps:** `kustomization.yaml` sets `generatorOptions.disableNameSuffixHash: true` for `machinist-config` (`config.yaml`, `factory/factory.yaml`), `machinist-factory-agents`, `machinist-factory-prompts`, `machinist-factory-scripts`, `machinist-factory-automations`, and `machinist-factory-sync` so Flux updates them in place without restarting the `Recreate` control-plane pod.
2. **Startup (`factory-sync-init`):** Runs `sync-factory.py --once --source /etc/machinist/gitops --target /var/lib/machinist`. Stages files into a temp dir, runs `machinist factory validate --config <staged>/config.yaml`, atomically writes (`mkstemp` + `fsync` + `chmod` + `os.replace`) changed files (`0755` for `scripts/`, `0644` otherwise), and prunes stale files strictly under `/var/lib/machinist/factory/` (never touching `.machinist/`, `home/`, or other PVC state).
3. **Live reload (`factory-sync` native sidecar):** Runs `sync-factory.py --watch --interval 10`. Every `10s`, computes a SHA-256 snapshot digest across `root/` and `FACTORY_SUBDIRS` (`agents`, `prompts`, `scripts`, `automations`). On change (or startup drift), re-validates, atomically syncs, and runs `machinist reload --config /var/lib/machinist/config.yaml` (using `DATABASE_URL` from `machinist-control-plane-secrets` for reload tokens). Invalid snapshots log an error and leave the running control plane untouched.
4. **Non-reloadable settings:** Per `docs/factory.md:20-24`, changes to `server.listen`, `server.public_url`, `server.trusted_proxy_hops`, `server.database`, `server.tls_*`, `auth.*`, `notify.webhook`, or process env vars still require a control-plane restart.

---

## Implications for #39 (Architecture Decision)

- **Best security boundary:** Keep `machinist-agents` pods isolated from Machinist's `run`-scoped token and `POST /mcp`. A planner run inside a pod can emit structured artifacts (e.g., GitHub issues + native `blocked_by`/sub-issues in the same repo, or a JSON/Markdown manifest on a PR/issue) without gaining job-dispatch or gate-approval authority.
- **Strongest dispatch seam options (to decide in #39):**
  1. **Human-gated `github_issues` label intake:** Works today with zero new infra, actor-verified fail-closed, 1-issue-1-job; requires human applying `ready-for-agent` (since bot labels fail closed) and respects `max_jobs_per_hour: 10` (in-memory) and `slots: 3`. Does not respect `blocked_by` today.
  2. **Extended `machinist-webhook-bridge` (or companion dispatcher in `machinist-system`):** Keeps Machinist `run` credentials outside agent pods, already has `hooks.orcl.mezmo.dev` HMAC ingress and internal `:7341` access, can call `POST /machinist/run` with deterministic `key`s and `vars`/`base_branch`. Requires adding async dispatch (to beat the `4.5s` timeout), non-PR event handling, and (if polling/verifying `blocked_by`) scoped read access to GitHub.
  3. **Upstream/fork enhancement to Machinist itself:** Native `blockedBy` awareness in `github_issues` poller, a spawn-only token scope (excluding `approve_job`/`deny_job`/`cancel_job`), and/or optional `parent_id` on `POST /machinist/run`.
- **Remember the homelab ceilings:** 3 concurrent jobs max (`slots: 3` + `count/jobs.batch: "3"`), 50m run timeout under 1h GitHub App token ceiling, single-repo runner tokens, and `MACHINIST_COMMIT` drift (`55596de9` vs `9e9b52cf`).
