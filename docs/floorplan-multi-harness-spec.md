# Floorplan Multi-Harness Parity Specification

**Status:** Implementation-ready specification (compiled from [Map: Multi-harness parity for Floorplan](https://github.com/cachemoney/agent-workspace/issues/15))  
**Target repository:** `repositories/floorplan` (`origin`: `cachemoney/floorplan`, `upstream`: `haydenschmitty/floorplan`, base `94f81b4` / `0.11.0`)  
**Target harnesses:** `opencode` (OpenCode), `pi` (Pi coding agent), `antigravity` (Google Antigravity / `agy`), and `copilot` (standalone GitHub Copilot CLI + repo skill/plugin discovery; legacy `gh copilot` excluded), at parity with `claude` and `codex`.

---

## 1. Overview, Destination & Security Invariants

### 1.1 Destination

Bring `opencode`, `pi`, `antigravity`, and `copilot` to first-class parity with `claude` and `codex` across all four of Floorplan's integration surfaces:

1. **Packaging & discovery:** Repo-native plugin/package manifests and single canonical `skills/floorplan/` portability across all target harnesses.
2. **Builder Agent detection & viewer branding:** Unified data-driven `Agent Registry` shared across `scripts/lib/agent.mjs`, `scripts/build.mjs`, `scripts/open.mjs`, `assets/serve.mjs`, `assets/viewer.html`, and `assets/ui/*.js`.
3. **Headless read-only Ask Engine (`assets/serve.mjs`):** CLI-enforced read-only execution for Ask, Flow, and (where `structured: true`) Blueprint Change, plus cross-platform binary resolution (`resolveCli()`).
4. **Documentation, offline tests & supply-chain guardrails:** Per-harness user guides, two-tier capability/caveat disclosure, `tests/fixtures/fake-cli/` offline fixtures, `noClis()` test isolation, `tools/checksums.mjs --skill`, and expanded `tests/supply-chain.test.mjs` / `tests/release.test.mjs` invariants.

### 1.2 Non-Negotiable Security & Scope Invariants

Every implementation branch must preserve Floorplan's security contract (`docs/is-it-safe.md` and `tests/supply-chain.test.mjs`):

- **Zero harness lifecycle hooks:** No `hooks.json`, `hooks/`, `com.github.copilot/hooks/`, or auto-refresh-on-session/edit/commit hooks.
- **Zero MCP servers:** No `.mcp.json`, `mcp.json`, `mcp_config.json`, or `lsp.json`.
- **Zero runtime npm dependencies:** `package.json` contains no `dependencies`, `devDependencies`, `optionalDependencies`, `peerDependencies`, or `bundledDependencies`, and no lockfiles are committed.
- **Zero mutations to shared/tracked project instruction files:** Never edit `AGENTS.md`, `GEMINI.md`, or `.github/copilot-instructions.md`. `writeClaudeMd()` (`CLAUDE.local.md`) remains strictly Claude-Code-only (`agent === 'claude'`).
- **Self-contained runtime copy:** Files placed into a target project's `floorplan/` folder (`serve.mjs`, `page-safety.mjs`, `agents.mjs`) have zero Node dependencies and zero external network calls (beyond the existing opt-in waitlist call in `serve.mjs`).

### 1.3 Long-Lived Downstream Fork Strategy & Fork URL Override

`cachemoney/floorplan` operates as a **long-lived downstream fork** tracking `upstream` (`haydenschmitty/floorplan`) rather than waiting on upstream PR acceptance for this multi-harness architecture.

- **Base & version alignment:** All 5 implementation branches start from `94f81b4` (`0.11.0`) and log user-visible changes under `## Unreleased` in `CHANGELOG.md` without bumping `version` or rewriting `CHECKSUMS.txt` during feature work. Version bumps and `node tools/checksums.mjs` regenerations happen only when cutting explicit fork release tags.
- **Fork URL override (superseding upstream repo URLs in tickets #22 and #24):**
  - **New install snippets & new guides** (`README.md`, `docs/antigravity.md`, `docs/opencode.md`, `docs/pi.md`, `docs/copilot.md`) and **new fork manifests** (`.antigravity-plugin/plugin.json`, root `plugin.json`, `.github/plugin/marketplace.json`) point `homepage`, `repository`, and install commands at `cachemoney/floorplan`, while explicitly crediting upstream `haydenschmitty/floorplan`.
  - **Existing upstream manifests** (`.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json`) retain their existing upstream metadata to minimize merge conflicts when syncing upstream releases forward.
- **Domain documentation boundary:** Keep `repositories/floorplan` free of workspace-only `CONTEXT.md` or `docs/adr/` files; canonical Floorplan domain vocabulary lives in `repositories/floorplan/docs/development.md`.

---

## 2. Canonical Domain Vocabulary

Document these canonical terms in `repositories/floorplan/docs/development.md` (contributor docs only; never expose internal terms like `structured: true` or `'files'` Tool Mode in user-facing copy):

| Term | Code Anchor | Definition |
|---|---|---|
| **Agent Registry** | `skills/floorplan/assets/agents.mjs` | Single pure-data catalog of supported harnesses shared by Builder Agent detection, viewer branding, `open.mjs`, and Ask Engine dispatch. |
| **Builder Agent** | `scripts/lib/agent.mjs` `DETECT` / `graph.json` `meta.agent` | The harness that ran the Floorplan skill to build the map (`claude`, `codex`, `antigravity`, `opencode`, `pi`, `copilot`, or `none`). |
| **Ask Engine** | `skills/floorplan/assets/serve.mjs` `ENGINES` | The headless, CLI-enforced read-only CLI that answers Ask, Flow, and (when structured) Blueprint Change requests from the map server. |
| **Tool Mode** | `'cli'` \| `'files'` \| `'page'` in `skills/floorplan/assets/graph-query.js` | Whether an Ask Engine uses scoped shell access to `node floorplan/query.mjs` (`'cli'`), built-in read-only file/search tools without shell (`'files'`), or browser-injected map tools (`'page'`). |
| **Structured Engine** | `structured: true` in `ENGINES` | An Ask Engine whose CLI enforces JSON Schema output natively, qualifying it to offer Blueprint Change on the map. |
| **Full Plugin Install** vs. **Skill-Only Install** | `tools/checksums.mjs --check` | Whole-repo plugin/package installs (Claude Code, Codex, Antigravity, Copilot plugin, Pi) versus standalone copies of `skills/floorplan/` (OpenCode, `gh skill`, `npx skills add`), defining the two verification modes of `--check`. |

---

## 3. Capability Matrix & Read-Only Enforcement Contracts

### 3.1 Six-Harness Capability Matrix (`ENGINE_ORDER`)

`ENGINE_ORDER` is `['claude', 'codex', 'antigravity', 'opencode', 'pi', 'copilot']`. `--engine` / `FLOORPLAN_ENGINE` overrides; otherwise `graph.json` `meta.agent` wins first, falling back in `ENGINE_ORDER` (prioritizing `structured: true` engines so Blueprint Change remains available on fallback, and keeping `copilot` last due to cold-cache `--version` and user-MCP caveats).

| `id` | `toolMode` | `structured` | `schemaFile` | `instructionsFile` | Follow-Up Session Mechanism | Personal Notes (`CLAUDE.local.md`) |
|---|---|---|---|---|---|---|
| `claude` | `'cli'` | `true` | `false` | `false` | Native `--resume <session_id>` | Yes (`writeClaudeMd()`, opt-in) |
| `codex` | `'cli'` | `true` | `'strict'` | `false` | Native `--ephemeral` + server `convos` (last 4 turns) | Skip |
| `antigravity` | `'files'` | `true` | `'raw'` | `false` | Native `--conversation <id>` (single thread per Ask/Change retry) | Skip |
| `opencode` | `'cli'` | `false` | `false` | `false` | Native `--archived` + `--session <ev.sessionID>` | Skip |
| `pi` | `'files'` | `false` | `false` | `true` | Native `--no-session` + server `convos` (last 4 turns) | Skip |
| `copilot` | `'files'` | `false` | `false` | `false` | Native `--sync-session=off` + `--resume=<sessionId>` | Skip |

### 3.2 Per-Harness CLI Enforcement & Stream Contracts

#### Antigravity (`antigravity` / `agy`)

- **Invocation:** `agy -p --mode plan --input-format stream-json --output-format stream-json --disable-slash-commands --settings <cache>/antigravity-settings.json --json-schema <mode.file>` (`if (body.session) args.push('--conversation', String(body.session))`; `if (model) args.push('--model', model)`).
  - **No positional prompt string** after `-p`: send the prompt via `stdin` as one NDJSON line: `JSON.stringify({ event: 'user', message: { content: promptText } }) + '\n'`.
  - Prepend `mode.instructions` above `body.question` in `content` (since `agy` has no `--append-system-prompt` flag).
- **Static `--settings` file (`<here>/.cache/antigravity-settings.json`):** Written in `load()`:
  ```json
  {
    "toolPermission": "request-review",
    "enableTerminalSandbox": false,
    "permissions": {
      "allow": ["read_file(*)"],
      "deny": [
        "write_file(*)",
        "command(*)",
        "mcp(*)",
        "read_url(*)",
        "execute_url(*)",
        "download_url(*)",
        "read_file(floorplan/index.html)",
        "read_file(floorplan/serve.mjs)",
        "read_file(floorplan/page-safety.mjs)",
        "read_file(floorplan/.cache/**)"
      ]
    }
  }
  ```
- **Schema & output:** `schemaFile: 'raw'` writes `JSON.stringify(mode.schema)` without OpenAI's `strict()` transform, avoiding Windows command-line quoting issues while preserving optional fields.
- **Event parsing (`onEvent`):**
  - `init` → capture `ev.conversation_id` if present.
  - `step_update` → map `ev.tool_name` + `ev.tool_info?.parameters` through `describeTool()` to `out.progress(...)`.
  - `result` → if `Array.isArray(ev.denied_actions) && ev.denied_actions.length > 0` and no `ev.structured_output` / non-empty `ev.response`, call `out.fail(...)` naming the denied action instead of treating `status: 'SUCCESS'` with empty response as a valid answer. Otherwise extract `ev.structured_output ?? ev.result?.structured_output` (or fallback `ev.response`) via `parseAnswer()`, and resolve `out.answer({ ...ans, session: ev.conversation_id || body.session })`.
- **Caveats to document plainly:** Every `agy -p` run persists to Antigravity's local SQLite conversation store (no `--ephemeral`), and user-configured MCP tool descriptions still load into prompt context even though `mcp(*)` tool calls are blocked.

#### OpenCode (`opencode`)

- **Invocation:** `opencode run --standalone --format json --archived` (`if (body.session) args.push('--session', String(body.session))`; `if (model) args.push('--model', model)`). Never pass `--auto`.
  - Prompt passed via `stdin` (or `--` / `stdin` input matching `opencode run` contract; `run.input` contains `${mode.instructions}\n\nThe question:\n${question}`).
- **Read-only enforcement (`run.env.OPENCODE_CONFIG_CONTENT`):** Inject a JSON string via `runAgent()` env merge defining a locked-down primary agent `floorplan_ask`:
  - `agent.floorplan_ask.permission`: `'*': 'deny'`, `read: { '*': 'allow', 'floorplan/index.html': 'deny', 'floorplan/serve.mjs': 'deny', 'floorplan/page-safety.mjs': 'deny', 'floorplan/.cache/**': 'deny' }`, `grep: 'allow'`, `glob: 'allow'`, `bash: { '*': 'deny', 'node floorplan/query.mjs *': 'allow' }` (plus `shell` scoped strictly to `'node floorplan/query.mjs *'` if OpenCode maps tool key `shell`/`bash`), and `policies` / permission denies for `mcp.use`, `skill.use`, `plugin.use`, `websearch.use`.
  - Pass `--agent floorplan_ask` on `args` and set `OPENCODE_CONFIG_CONTENT` in `run.env`.
  - Note: OpenCode's built-in `plan` agent allows `shell: *` by default and must **not** be used.
- **Event parsing & `onClose(code, out)`:**
  - `step_start` / `tool_use` (`part.tool`, `part.state?.input`) → `out.progress(describeTool(...))`.
  - `text` → accumulate assistant response text; capture `ev.sessionID`.
  - `error` → store `ev.error?.message || ev.message` and call `out.fail(...)` on auth/quota/fatal errors.
  - `step_finish` → record completion state; because `opencode run --format json` exits `0` without a separate terminal `result` event, `onClose(0, out)` parses accumulated text via `parseAnswer({ result: lastText })` and calls `out.answer({ ...ans, session: sessionId })` (or `out.fail(...)` if empty/errored).

#### Pi (`pi`)

- **Invocation:** `pi -p --mode json --no-session --no-extensions --no-mcp --no-skills --no-prompt-templates --no-themes --no-context-files --no-approve --tools read,grep,find,ls --append-system-prompt <mode.instructionsFile>` (`if (model) args.push('--model', model)`).
  - **No `bash` tool** (`toolMode: 'files'`).
  - **No bare `-` positional arg** (`pi` rejects `-` as a file path). Send prompt via `stdin` (or `-p <prompt>` / `stdin` prompt delivery consistent with `pi -p` — verify in `fake-pi.mjs` that bare `-` is never passed).
  - `instructionsFile: true`: `load()` writes `<here>/.cache/{ask,flow,change}-instructions.txt` so `--append-system-prompt <path>` never hits Windows command-line length limits.
- **Follow-ups:** Because `--no-session` writes zero files to disk, `piRun` shares the server-side `convos` Map pattern with `codexRun` (replaying up to the last 4 `{ q, a }` turns in the prompt).
- **Event parsing (`onEvent`):**
  - `tool_execution_start` (`ev.toolName`, `ev.args`) → `out.progress(describeTool(ev.toolName, ev.args))`.
  - `message_end` → capture assistant text; if `ev.message?.stopReason === 'error' || ev.message?.stopReason === 'aborted'`, capture `ev.message?.errorMessage || 'Pi reported an error'` as `lastErr` (cleared if a later turn succeeds cleanly).
  - `agent_end` / `agent_settled` → if `lastErr` and no valid response text, call `out.fail(lastErr)` (crucial because `pi` can exit `0` after an error `message_end`); otherwise resolve `out.answer({ ...parseAnswer({ result: lastText }), session })`.

#### GitHub Copilot CLI (`copilot`)

- **Invocation:** Piped `stdin` (**never** `-p` or `--prompt`) with `--output-format json --available-tools=view,grep,glob --deny-tool=write --deny-tool=url --allow-tool=read --disable-builtin-mcps --disable-mcp-server=computer-use --no-custom-instructions --no-ask-user --sync-session=off` (`if (body.session) args.push('--resume=' + String(body.session))`; `if (model) args.push('--model', model)`).
  - **Single subprocess only:** Never run pre-flight `copilot mcp list` (too slow; `--disable-builtin-mcps` + `--disable-mcp-server=computer-use` run inline).
  - `toolMode: 'files'`, `structured: false`.
- **Event parsing (`onEvent`):**
  - `session.start` → capture `sessionId = ev.data?.sessionId` (never trust `result.sessionId` because of Copilot issue `#5692` where `result.sessionId` can be redacted to `'******'`).
  - `tool.execution_start` (`ev.data?.toolName`, `ev.data?.arguments`) → `out.progress(describeTool(...))`.
  - `assistant.message` → capture `lastText = ev.data?.content`.
  - `session.error` → capture `lastErr = ev.data?.message || ev.data?.errorType`.
  - `result` → if `ev.exitCode && ev.exitCode !== 0` or `lastErr` without text, call `out.fail(...)`; otherwise resolve `out.answer({ ...parseAnswer({ result: lastText }), session: sessionId || body.session })`.
- **Caveats to document plainly:** Copilot CLI persists session state locally under `~/.copilot/session-state/` (used by `--resume`), and user-configured MCP servers in `~/.copilot/mcp-config.json` may still start in the background even though tool calls are restricted (`#5336`).

### 3.3 `'files'` Tool Mode Contract (`skills/floorplan/assets/graph-query.js`)

Update `floorplanAskInstructions(G, engine)`, `floorplanFlowInstructions(G, engine)`, and `floorplanChangeInstructions(G, engine)` to support `'cli' | 'files' | 'page'`:

1. **Inlined capped `overview()` snapshot (`'files'` Ask & Flow):**
   - Assemble `const overviewJson = JSON.stringify(createGraphQuery(G).overview())`, capped to ~12,000 bytes (`12288` chars/bytes) by truncating/dropping `recentWork`, then `flows`, then module lists with a clear truncation marker if needed so prompts never blow context on large monorepos.
   - Include the snapshot directly in `'files'` Ask and Flow instructions so no-shell engines know systems, `n:<id>` module IDs, and existing flows on turn 0.
2. **File/search guidance & self-protection denies (`'files'` Ask, Flow & Change):**
   - Direct `'files'` engines to use built-in grep/search and file-read tools on `floorplan/graph.json` (to resolve exact `f:`, `r:`, `s:` IDs) and project source files (or `floorplan/plan.json` + PRD on blueprints).
   - **Explicitly forbid** reading `floorplan/index.html`, `floorplan/serve.mjs`, `floorplan/page-safety.mjs`, or anything inside `floorplan/.cache/`.
3. **Blueprint hint fix & Change instructions:**
   - In `floorplanAskInstructions` line 252, replace `engine === 'cli'` with `engine !== 'page'` so `'files'` engines receive the `floorplan/plan.json` + PRD blueprint reading hint.
   - In `floorplanChangeInstructions(G, engine = 'cli')`, omit the `node floorplan/query.mjs` shell hint when `engine === 'files'` (`antigravity`), directing it to read `floorplan/plan.json`, `floorplan/architecture.json`, and the PRD directly via file tools.

---

## 4. Unified Data-Driven Agent & Engine Registry Architecture

### 4.1 Pure-Data Registry (`skills/floorplan/assets/agents.mjs`)

Zero Node I/O imports (`node:fs`, `node:path`, etc.). Copied next to `serve.mjs` and `page-safety.mjs` on every build (`PLACED = ['serve.mjs', 'page-safety.mjs', 'agents.mjs']`).

**Exports:**
- `ENGINE_ORDER = ['claude', 'codex', 'antigravity', 'opencode', 'pi', 'copilot']`
- `AGENTS`: keyed dictionary for all 6 engines + `'none'`:

| `id` | `name` | `app` | `cli` | `bin` | `cliFlagAliases` | `versionPattern` | `docs` | `signIn` |
|---|---|---|---|---|---|---|---|---|
| `claude` | `Claude` | `Claude Code` | `the Claude Code CLI` | `claude` | — | `/claude/i` | `https://docs.claude.com/en/docs/claude-code/overview` | `Run <code>claude</code> in a terminal once to sign in, then ask again.` |
| `codex` | `Codex` | `Codex` | `Codex` | `codex` | — | `/codex/i` | `https://developers.openai.com/codex` | `Open the Codex app (or run <code>codex login</code> in a terminal) to sign in, then ask again.` |
| `antigravity` | `Antigravity` | `Antigravity` | `the Antigravity CLI (agy)` | `agy` | `['agy']` | `/antigravity\|agy/i` | `https://antigravity.google/docs` | `Run <code>agy login</code> in a terminal (or sign in via the Antigravity app), then ask again.` |
| `opencode` | `OpenCode` | `OpenCode` | `OpenCode` | `opencode` | — | `/opencode/i` | `https://opencode.ai/docs` | `Run <code>opencode auth login</code> in a terminal to sign in, then ask again.` |
| `pi` | `Pi` | `Pi` | `Pi` | `pi` | — | `/\bpi\b/i` | `https://pi.dev` | `Run <code>pi</code> in a terminal (or use <code>/login</code>) to sign in, then ask again.` |
| `copilot` | `Copilot` | `GitHub Copilot` | `GitHub Copilot CLI` | `copilot` | — | `/copilot/i` | `https://docs.github.com/en/copilot/how-tos/use-copilot-agents/use-copilot-cli` | `Run <code>copilot</code> in a terminal (or set <code>COPILOT_GITHUB_TOKEN</code>) to sign in, then ask again.` |
| `none` | `AI` | `your AI coding agent` | `a supported coding agent CLI` | `null` | — | `null` | `https://github.com/cachemoney/floorplan#install` | `Sign in to it in a terminal, then ask again.` |

- `VIEWER_AGENTS`: projected object containing **only** `{ id, name, app, cli, docs, signIn }` for every key in `AGENTS` (no `bin`, `scrubEnv`, `cliFlagAliases`, or `versionPattern` leaked into `index.html`).
- `cliLabel(engine, version = '')`: looks up `AGENTS[engine] || AGENTS.claude`; if `--version` prints `<OtherProgram> <semver>` and does not match `meta.versionPattern`, returns `${named}, found as the ${meta.bin} command`; otherwise returns `meta.cli`.
- `scrubAgentEnv(env = process.env)`: returns a shallow copy deleting all harness session/override vars (matching each entry's `scrubEnv` regexes plus shared `AGENT` and `AI_AGENT`) while preserving user auth/config directories:
  - **Claude:** `^CLAUDE_?CODE_(SESSION|ENTRYPOINT|CHILD|MESSAGING|HOST|SDK)`, `^CLAUDECODE$`
  - **Codex:** `^CODEX_(THREAD_ID|SESSION_ID|TOOL_CALL_ID|CI$|SANDBOX)`
  - **OpenCode:** `^OPENCODE$`, `^OPENCODE_SESSION_ID$`, `^OPENCODE_PASSWORD$`, `^OPENCODE_SERVER_PASSWORD$`, `^OPENCODE_CONFIG`, `^OPENCODE_CLIENT$`, `^OPENCODE_PTY_`
  - **Pi:** `^PI_SESSION_ID$`, `^PI_SESSION_FILE$`, `^PI_PROVIDER$`, `^PI_MODEL$`, `^PI_REASONING_LEVEL$`, `^PI_CODING_AGENT$` *(explicitly preserves `PI_CODING_AGENT_DIR`, `PI_OFFLINE`)*
  - **Antigravity:** `^ANTIGRAVITY_(AGENT|CONVERSATION_ID|ROOT_CONVERSATION_ID|TRAJECTORY_ID|LS_ADDRESS|LS_VERSION|CSRF_TOKEN|PROJECT_ID|APP_DATA_DIR|AGENTAPI_EXE|SOURCE_METADATA)$` *(explicitly preserves `ANTIGRAVITY_ADC_AUTH`, `ANTIGRAVITY_PYTHON`)*
  - **Copilot:** `^COPILOT_(CLI|ALLOW_ALL|ASSISTED_APPROVAL|PLAN_THEN_AUTOPILOT)$` *(explicitly preserves `COPILOT_GITHUB_TOKEN`, `GH_TOKEN`, `GITHUB_TOKEN`, `COPILOT_HOME`, `COPILOT_CACHE_HOME`)*
  - **Shared:** `^AGENT$`, `^AI_AGENT$`
- `engineFlagNames()`: returns `['engine', 'model', ...ENGINE_ORDER, ...all cliFlagAliases]` (or engine + alias flags specifically) so `open.mjs` forwards every `--<id>` and `--agy` override cleanly.

### 4.2 Integration Changes Across Runtime Files

- **`skills/floorplan/scripts/lib/agent.mjs`:**
  - Import `AGENTS as AGENT_REGISTRY`, `ENGINE_ORDER`, `cliLabel` from `'../../assets/agents.mjs'`.
  - Re-export `cliLabel` and `AGENTS = Object.keys(AGENT_REGISTRY)`.
  - `DETECT` precedence in `detectAgent(args, env)`:
    1. Explicit `args.agent || env.FLOORPLAN_AGENT` (case-insensitive, if in `AGENTS`).
    2. `isUnattended(env)` → `'none'`.
    3. Env-var predicates in fixed tie-break order:
       - `codex`: `Boolean(env.CODEX_THREAD_ID || env.CODEX_SESSION_ID)`
       - `opencode`: `Boolean(env.OPENCODE || env.OPENCODE_SESSION_ID || env.AI_AGENT === 'opencode')`
       - `pi`: `Boolean(env.PI_CODING_AGENT || env.PI_SESSION_ID || env.AI_AGENT === 'pi')`
       - `copilot`: `Boolean(env.COPILOT_CLI)`
       - `antigravity`: `Boolean(env.ANTIGRAVITY_AGENT || env.ANTIGRAVITY_CONVERSATION_ID)`
    4. Fallback: `'claude'` (never match `CLAUDECODE` ahead of other harnesses so launching another harness from a Claude Code shell is not shadowed; document `--agent` / `FLOORPLAN_AGENT` for nested overrides).
- **`skills/floorplan/scripts/build.mjs`:**
  - Copy `['serve.mjs', 'page-safety.mjs', 'agents.mjs']` into `outDir` and include `agents.mjs` in JSON `wrote`.
  - Inject `/*__FLOORPLAN_AGENTS__*/null` via `scriptJson(VIEWER_AGENTS)` **before** `/*__FLOORPLAN_DATA__*/null` (hostile-content invariant: `index.html` must never resolve the `/*__FLOORPLAN_AGENTS__*/` token out of user-controlled `FLOORPLAN_DATA`).
  - Replace `if (agent === 'codex')` with registry-driven `if (agent !== 'claude' && agent !== 'none') report.push(\`AGENT  ${AGENT_REGISTRY[agent].app}: questions on the map run through ${AGENT_REGISTRY[agent].app}\`)`.
  - Keep `writeClaudeMd()` strictly `else if (agent === 'claude' && !args['no-claude-md'])`.
- **`skills/floorplan/assets/viewer.html`:**
  - Replace lines 625–633 with:
    ```js
    const AGENTS = /*__FLOORPLAN_AGENTS__*/null;
    const AGENT_ID = window.FLOORPLAN_SERVER?.engine || window.FLOORPLAN_SERVER?.want || G?.meta.agent;
    const AGENT = AGENTS[AGENT_ID] || AGENTS.claude;
    ```
  - Line 1759: `"Ask ${h(AGENT.app)} to update the floorplan."` (replacing `"Ask Claude or Codex to update…"`).
  - Line 2310: `"Asking questions needs Floorplan in the codebase itself."` (removing `"with Claude Code or Codex"`).
  - Keep Claude-app-artifact (`AGENT.id === 'claude'`) hints strictly scoped to `claude`.
- **`skills/floorplan/assets/ui/50-cloud.js`:** Change `S.cli && S.engine !== 'codex'` → `S.cli && S.engine === 'claude'`.
- **`skills/floorplan/assets/ui/60-export.js`:** Lines 59 and 67 use `const A = SC.agent || { app: 'your AI coding agent' };` → `"Ask ${h(A.app)} to…"`.
- **`skills/floorplan/scripts/open.mjs`:**
  - Import `AGENTS as AGENT_REGISTRY`, `engineFlagNames` from `'../assets/agents.mjs'`.
  - Compute `selfHash` across `['serve.mjs', 'page-safety.mjs', 'agents.mjs']` (deterministic order, matching `serve.mjs`) so `open.mjs` restarts a running server if `agents.mjs` or `page-safety.mjs` changes.
  - Forward `['port', 'engine', 'model', 'editor', ...engineFlagNames()]` (deduplicated) to `serve.mjs`.
  - Remove hardcoded `CLI` object; read `name` (`cli`) and `docs` from `AGENT_REGISTRY[health?.want] || AGENT_REGISTRY.claude`.
  - Update line 5 usage comment to list all 6 `--engine` values and path overrides (`--antigravity`/`--agy`, `--opencode`, `--pi`, `--copilot`).
- **`skills/floorplan/assets/serve.mjs`:**
  - Import `{ AGENTS, ENGINE_ORDER, engineFlagNames, scrubAgentEnv } from './agents.mjs'`.
  - Compute `selfHash` across `['serve.mjs', 'page-safety.mjs', 'agents.mjs']` in the same deterministic order as `open.mjs`.
  - `cliEnv()` returns `scrubAgentEnv(process.env)` and is passed to the startup `--version` probe too (`env: cliEnv()`).
  - `ENGINES` built in `ENGINE_ORDER` order, spreading `AGENTS[id]` + `{ structured, toolMode, schemaFile, instructionsFile, find, run }`.
  - `load()` passes `ENGINES[engine]?.toolMode || 'cli'` to `floorplanAskInstructions`, `floorplanFlowInstructions`, and `floorplanChangeInstructions`; writes schema files when `schemaFile` is `'strict'` (`strict(m.schema)`) or `'raw'` (`m.schema`); writes `<here>/.cache/${k}-instructions.txt` when `instructionsFile` is `true`; writes `<here>/.cache/antigravity-settings.json` when `engine === 'antigravity'`.
  - `runAgent()` spawns with `env: { ...cliEnv(), ...(run.env || {}) }` and invokes `run.onClose?.(code, out)` in `child.on('close')` before the fallback `out.fail(...)`.
  - Replace hardcoded `"Claude or Codex"` copy on lines 5, 61 (`AGENTS[engine || want]?.app || 'your coding agent'`, or `'your coding agent'` during `--export`), and 457 (`AGENTS[engine || want]?.app || 'your coding agent'`).
  - **Normalized `describeTool(name, input = {})`:**
    - Read: `Read`, `read`, `read_file`, `view`, `view_file` → `input.file_path || input.filePath || input.path || input.Path || input.AbsolutePath` (keeping `/[\\/]tool-results[\\/]/` check).
    - Search: `Grep`, `grep`, `grep_search`, `rg` → `input.pattern || input.Query || input.query`.
    - List/find: `Glob`, `glob`, `find`, `find_by_name`, `ls`, `list_dir` → `input.pattern || input.Pattern || input.path || input.DirectoryPath`.
    - Shell: `Bash`, `bash`, `shell`, `run_command` → `describeCommand(input.command || input.CommandLine)`.
  - **Extended `failCode(msg)`:**
    - `not_logged_in`: add `provider\.auth`, `no api key`, `no models? (?:available|selected)`.
    - `rate_limited`: add `quota\s*limit`, `QUOTA_EXHAUSTED`, `RESOURCE_EXHAUSTED`, `provider\.(?:rate-limit|quota|free-limit|go-limit)`, `insufficient_quota`, `quota exceeded`, `out of budget`, `allowance reached`.

---

## 5. Cross-Platform Binary Resolution (`resolveCli()`)

Keep `resolveCli()` private inside `skills/floorplan/assets/serve.mjs` and upgrade its signature to:

```js
function resolveCli(candidates, { npmEntries = [], siblingLaunchers = [] } = {})
```

### 5.1 Resolution Rules (Zero `shell: true`)

1. Guard every candidate check with `isFile(p)` (`fs.statSync(p).isFile()` inside `try/catch`) instead of `fs.existsSync(p)` so directories never match as executables.
2. Direct JS entry points (`/\.[mc]?js$/i.test(c)`): return `{ cmd: process.execPath, args: [c], path: c }` (covers `.js`, `.mjs`, and OpenCode's `.cjs`).
3. `.cmd` / `.bat` / `.ps1` shims (on **all** platforms, so shim resolution is testable on Linux/macOS too) or extensionless files on `win32`:
   1. **Sibling launchers:** for each `name` in `siblingLaunchers`, check `isFile(path.join(dir, name))` → `{ cmd: process.execPath, args: [launcher], path: c }`.
   2. **Ordered `npmEntries`:** for each `entry` in `npmEntries`, check `isFile(path.join(dir, 'node_modules', ...entry))` → `{ cmd: process.execPath, args: [cli], path: c }`.
   3. **Sibling `.exe`:** `const exe = c.replace(/\.(cmd|bat|ps1)$/i, '.exe')`; if `exe !== c && isFile(exe)` → `{ cmd: exe, args: [], path: exe }`.
   4. **Package native `.exe`:** for each `entry` in `npmEntries`, check `isFile(path.join(dir, 'node_modules', ...entry.slice(0, 2), 'bin', path.basename(c).replace(/\.[^.]*$/, '') + '.exe'))` → `{ cmd: pkgExe, args: [], path: pkgExe }`.
   5. Otherwise `continue` (never fall back to spawning `.cmd` directly).
4. All other files: return `{ cmd: c, args: [], path: c }`.

### 5.2 Per-Engine Candidates & Path Overrides

`given(id, ...aliases)` resolves `--<name>` CLI arg first, then `FLOORPLAN_<NAME>` env var (canonical `--antigravity` / `FLOORPLAN_ANTIGRAVITY` takes precedence over `--agy` / `FLOORPLAN_AGY` if both are set).

| Engine | Discovery Candidates (after `given(...)`) | `npmEntries` & `siblingLaunchers` |
|---|---|---|
| `claude` | `which('claude')`, `~/.local/bin/claude(.exe)`, Win `%APPDATA%\npm\claude.cmd` | `npmEntries: [['@anthropic-ai', 'claude-code', 'cli.js']]` |
| `codex` | `which('codex')`, `codexApp()` | `npmEntries: [['@openai', 'codex', 'bin', 'codex.js']]` |
| `antigravity` | `which('agy')`, Unix `~/.local/bin/agy`, Win `%LOCALAPPDATA%\agy\bin\agy.exe` | `npmEntries: []` |
| `opencode` | `which('opencode')`, `~/.opencode/bin/opencode(.exe)`, Win `%APPDATA%\npm\opencode.cmd` *(intentionally ignores `OPENCODE_BIN_PATH`)* | `npmEntries: [['@opencode', 'cli', 'bin', 'opencode.cjs']]` |
| `pi` | `which('pi')`, Unix `[<piDir>/bin/pi, ~/.local/bin/pi, ~/bin/pi]`, Win `[<piDir>/bin/pi.cmd, %APPDATA%\npm\pi.cmd]` where `piDir = env.PI_CODING_AGENT_DIR \|\| ~/.pi/agent` | `siblingLaunchers: ['pi-launcher.js']`, `npmEntries: [['@earendil-works', 'pi-coding-agent', 'dist', 'bundle', 'cli.js'], ['@mariozechner', 'pi-coding-agent', 'dist', 'cli.js']]` |
| `copilot` | `which('copilot')`, Unix `[~/.local/bin/copilot, /opt/homebrew/bin/copilot, /usr/local/bin/copilot]`, Win `[%LOCALAPPDATA%\Microsoft\WinGet\Links\copilot.exe, %APPDATA%\npm\copilot.cmd]` | `npmEntries: [['@github', 'copilot', 'npm-loader.js']]` |

---

## 6. Repo-Native Packaging, `SKILL.md` Portability & Supply-Chain Guardrails

### 6.1 Manifests & Package Metadata

- **Canonical skill folder:** `skills/floorplan/` is the **only** skill folder in the repo. Do **not** add `.agents/skills/floorplan` symlinks (breaks Windows checkouts and causes duplicate-skill warnings) and do **not** add any `.opencode/plugins/` JS/TS plugin.
- **Antigravity (`.antigravity-plugin/plugin.json`):**
  - `$schema`: `"https://antigravity.google/schemas/v1/plugin.json"`
  - Keys (exact whitelist): `$schema`, `name` (`"floorplan"`), `displayName` (`"Floorplan"`), `version` (in lockstep with `.claude-plugin/plugin.json`), `description`, `logo` (`".codex-plugin/icon.png"` — reuses existing icon with zero duplicate PNG), `suggestedPrompts` (the 3 prompts matching `.codex-plugin/plugin.json`'s `defaultPrompt`), `author`, `homepage` (`"https://github.com/cachemoney/floorplan"`), `repository` (`"https://github.com/cachemoney/floorplan"`), `license` (`"MIT"`), `keywords`.
  - Passes `agy plugin validate .` with 0 errors and 0 notes.
- **Root Agent Plugins 1.0 manifest (`plugin.json`):**
  - `$schema`: `"https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"`
  - Closed top-level key whitelist: `$schema`, `name`, `version`, `description`, `author`, `homepage` (`"https://github.com/cachemoney/floorplan"`), `repository` (`"https://github.com/cachemoney/floorplan"`), `license`, `keywords`.
- **GitHub Copilot Marketplace (`.github/plugin/marketplace.json`):**
  - Keys (exact whitelist): `name` (`"floorplan"`), `owner` (`{ "name": "Hayden Smith" }`), `metadata` (`{ "description": "..." }`), `plugins` (`[{ "name": "floorplan", "source": "./", "description": "...", "category": "productivity" }]`).
- **Pi Package (`package.json`):**
  - Add `"keywords": ["pi-package"]` and `"pi": { "skills": ["./skills"] }`.
  - Generalize `"description"` to multi-agent wording.
  - Keep `"private": true`, **no** `"version"` field, zero dependency fields, and `"scripts": { "test": "node --test" }`.

### 6.2 `SKILL.md` Portability & Budgets

- **24,000-byte preloaded body cap (Antigravity):** Extract the ~2.3 KB of framework-specific scanner/edge notes at the bottom of `## Notes` into `skills/floorplan/references/frameworks.md` and link it in one line from `SKILL.md`. Keeps `SKILL.md` body under `24000` UTF-8 bytes (`agy plugin validate` warning-free).
- **1,024-char description cap (Copilot / Agent Skills spec):** Keep frontmatter `description.length <= 1024` UTF-16 code units.
- **Preserve Claude preprocessing:** Keep `allowed-tools` YAML (required by `tests/supply-chain.test.mjs`, auto-approved by Copilot CLI, safely ignored by Codex/OpenCode/Pi/Antigravity) and `!` / `$ARGUMENTS` on lines 25–26 for Claude Code zero-turn preprocessing.
- **Generalize prose & line 28 fallback:** Generalize line 28 and all generic `"Claude or Codex"` wording throughout `SKILL.md` while keeping Codex sandbox escalation, Claude `CLAUDE.local.md`, and Claude Artifact tool notes scoped to those harnesses.
- **Step 6 subagent guardrail (<200 bytes):** Add one compact line instructing harnesses with editable shared-workspace subagents (e.g., OpenCode `general` — not read-only `explore` — and Antigravity `Workspace: "inherit"`) to run worksheets in parallel, and harnesses without subagent tools (e.g., Pi) to run them sequentially themselves.
- **`workflow.json`:** No step-structure changes needed.

### 6.3 Checksums, Supply-Chain & Release Guardrails

- **`tools/checksums.mjs`:**
  - Final `PARTS` (expanded incrementally across branches): `['skills', '.claude-plugin', '.codex-plugin', '.antigravity-plugin', '.agents', '.github/plugin', 'plugin.json', 'package.json']` (never broad `'.github'`).
  - Enhance `--check <dir>` with `--skill` flag and auto-detection (`fs.existsSync(path.join(dir, 'SKILL.md')) && !fs.existsSync(path.join(dir, 'skills'))`): hashes `<dir>/**` against the `skills/floorplan/` subset of `CHECKSUMS.txt` (stripping the `skills/floorplan/` prefix) and reports explicitly that skill files were verified.
- **`tests/supply-chain.test.mjs`:**
  1. Ban `(hooks.json|.mcp.json|mcp.json|mcp_config.json|.lsp.json|lsp.json)` and `(hooks|extensions|.opencode/plugins|com.github.copilot/hooks)/`.
  2. Enforce exact key whitelists on `.antigravity-plugin/plugin.json`, root `plugin.json`, and `.github/plugin/marketplace.json` (`source === './'`), and `assert.deepEqual(pkg.pi, { skills: ['./skills'] })`.
  3. Lock `skills/floorplan/assets/agents.mjs`: assert zero Node imports (`node:` / built-ins) and assert `Object.values(AGENTS).map((a) => a.bin).filter(Boolean).sort()` equals the expected fixed binary list for that branch (final list: `['agy', 'claude', 'codex', 'copilot', 'opencode', 'pi']`).
  4. Keep `SKILL.md` `allowed-tools` exact script check and `ALLOWED` `child_process` callers unchanged (`cli.cmd` covers all 6 CLIs).
- **`tests/release.test.mjs`:**
  1. Enforce `version` equality across `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, `.antigravity-plugin/plugin.json`, and `plugin.json`, logo existence for `.antigravity-plugin/plugin.json`, and `.github/plugin/marketplace.json` `source === './'`.
  2. Assert `SKILL.md` frontmatter `description.length <= 1024` and UTF-8 body byte length `<= 24000`.
  3. Assert no `"Claude or Codex"` / `"Claude Code or Codex"` literal appears in runtime assets (`skills/floorplan/assets/viewer.html`, `skills/floorplan/assets/ui/*.js`, `skills/floorplan/assets/serve.mjs`, `skills/floorplan/scripts/open.mjs`).
  4. Assert every local `docs/*.md` link in `README.md` and `docs/README.md` resolves to an existing file on disk.
- **`docs/is-it-safe.md`:** Update in lockstep with `tests/supply-chain.test.mjs` (multi-harness intro, 6-CLI "Programs it runs" table & read-only postures, "What runs without asking", and `--check <dir>` / `--skill` instructions for all 6 harnesses).

---

## 7. Offline Fake-CLI Test Architecture

### 7.1 Host CLI Isolation (`tests/helpers.mjs`)

Export `noClis(root, overrides = {})`, dynamically built from `ENGINE_ORDER` and `AGENTS[id].cliFlagAliases` in `skills/floorplan/assets/agents.mjs`:
- Sets `FLOORPLAN_ENGINE: ''` and `FLOORPLAN_<ID>` (plus `FLOORPLAN_AGY`) for every engine to `path.join(root, 'no-such-cli')`, then merges `overrides`.
- Adopt `noClis()` across all 7 server-spawning test files: `ask.test.mjs`, `blueprint-change.test.mjs`, `editor-links.test.mjs`, `export.test.mjs`, `false-positives.test.mjs`, `hostile-content.test.mjs`, and `serve.test.mjs`.

### 7.2 Uniform Fake-CLI Fixtures (`tests/fixtures/fake-cli/`)

All four follow existing `FAKE_LOG` / `FAKE_CHANGES` / keyword conventions (`SIGNED-OUT`, `RATE-LIMITED`, `DENIED-ACTION`, `REDACT-RESULT-SESSION`):

1. **`fake-antigravity.mjs`:** `--version` → `1.5.31`; requires `--input-format stream-json --output-format stream-json` with **no** positional prompt string after `-p`, parsing NDJSON `{"event":"user","message":{"content":"..."}}` from `stdin`; logs `{ args, input, settings, schema }`; emits `init`, `step_update` (`view_file`, `grep_search`), `result` with `structured_output` (reading `FAKE_CHANGES` for Blueprint Change); echoes `--conversation <id>`; on `DENIED-ACTION`, emits `status: 'SUCCESS'`, `response: ''`, `denied_actions: [{ action: 'command', display_name: 'Bash' }]`.
2. **`fake-opencode.mjs`:** `--version` → `opencode v2.5.1-test`; logs `{ args, input, config: JSON.parse(OPENCODE_CONFIG_CONTENT), scrubbedEnv }`; emits `step_start`, `tool_use` (`shell` + `read`), `text`, `step_finish`, and exits `0` with **no** `result` event; `SIGNED-OUT` / `RATE-LIMITED` emits `{ type: 'error', error: { type: 'provider.auth' | 'provider.quota', message } }` + exit `1`; echoes `--session <id>`.
3. **`fake-pi.mjs`:** `--version` → `1.10.0`; rejects bare `-` positional arg; logs `{ args, input, instructions }` (reading `--append-system-prompt` file); emits `session`, `tool_execution_start` (`grep`, `read`), `message_end`, `agent_end`, `agent_settled`; `SIGNED-OUT` / `RATE-LIMITED` emits `message_end` with `stopReason: 'error'` + `agent_settled` and **exits `0`**.
4. **`fake-copilot.mjs`:** `--version` → `GitHub Copilot CLI 1.0.121.`; rejects `-p` / `--prompt` when piped `stdin` is used; logs `{ args, input }`; emits `session.start` (`data.sessionId`), `tool.execution_start` (`view`, `grep`), `assistant.message`, flat `result` (redacting `result.sessionId` to `'******'` under `REDACT-RESULT-SESSION`); `SIGNED-OUT` / `RATE-LIMITED` emits `session.error` (`errorType: 'authentication' | 'quota'`) + `result` (`exitCode: 1`).

### 7.3 Test Coverage Matrix

- **`tests/ask.test.mjs`:** Per-engine Ask, read-only flags/config/env, progress lines, follow-ups, and auth/quota errors for all 4 new engines; 6-engine fallback order (`ENGINE_ORDER`) and explicit `--engine` non-fallback; `--agy` / `FLOORPLAN_AGY` alias + canonical `--antigravity` precedence; cross-platform `.cmd` shim resolution (`.cmd` → `pi-launcher.js`, `.cmd` → `npmEntries`, directory non-matching on **all** OSes; extensionless `bin/*.exe` on `win32`); OpenCode `onClose(0)`, Pi exit-0-on-error, Antigravity `denied_actions`, and Copilot `#5692` regression tests.
- **`tests/blueprint-change.test.mjs`:** Full Blueprint Change + retry (`--conversation` resume) + Undo loop with `fake-antigravity.mjs` (`page.change === true`, raw non-`strict()` schema, `'files'` change instructions); loop asserting `page.change === false` and `mode: 'change'` refusal for `opencode`, `pi`, and `copilot`.
- **`tests/agents.test.mjs`:** All-6 `detectAgent()` + tie-break precedence; `build.mjs` `meta.agent` / `AGENT` report / no `CLAUDE.local.md` / no shared-file edits for all 4 new Builder Agents; `cliLabel()` for all 6 + wrappers; direct unit tests for `scrubAgentEnv()` and `engineFlagNames()`; `'files'` Tool Mode instruction tests verifying the ~12 KB `overview()` cap on a large synthetic graph and explicit prohibition on `floorplan/index.html`, `serve.mjs`, `page-safety.mjs`, and `.cache/`.
- **`tests/read-only-install.test.mjs` & `tests/unattended.test.mjs`:** Update `PLACED` (`['serve.mjs', 'page-safety.mjs', 'agents.mjs']`) and `agentLabels()` for `/*__FLOORPLAN_AGENTS__*/null`.

---

## 8. Documentation & Plain-Language Copy Updates

### 8.1 Per-Harness Guides & `README.md`

- Add `docs/antigravity.md`, `docs/opencode.md`, `docs/pi.md`, and `docs/copilot.md`, each mirroring `docs/codex.md`'s 7 sections (*What you need*, *Install*, *Make your first map*, *Asking questions on the map*, *What's different from Claude Code*, *Update or remove it*, *Trying a working copy*). Point install snippets at `cachemoney/floorplan` with credit to `haydenschmitty/floorplan`:
  - **Antigravity:** `agy plugin install https://github.com/cachemoney/floorplan` (re-run to update; `agy plugin uninstall floorplan`; local copy `agy plugin install /path/to/floorplan`).
  - **OpenCode:** Skill-Only Install (`skills/floorplan` → `~/.agents/skills/floorplan` or `~/.config/opencode/skills/floorplan`, or `npx skills add cachemoney/floorplan`) + `node tools/checksums.mjs --check <dir> --skill`.
  - **Pi:** `pi install git:github.com/cachemoney/floorplan` (`-l` local, `pi update`, `pi remove`; local working copy `pi install /path/to/floorplan`).
  - **GitHub Copilot:** `copilot plugin marketplace add cachemoney/floorplan` + `copilot plugin install floorplan@floorplan` (`copilot plugin update` / `uninstall`, plus `gh skill install cachemoney/floorplan floorplan` / `.github/skills/` note).
- Update `docs/codex.md` (*Asking questions on the map* fallback wording).
- Update `README.md`: 2-row top badge block (6 clickable agent badges linking to `docs/getting-started.md` or `docs/<harness>.md` + 5 project badges), `Runs in` comparison row naming all 6 harnesses, and a 6-row `## Install` capability table + short 2–4 line snippets in `ENGINE_ORDER`.
- Link all 4 new guides alongside `docs/codex.md` from `README.md`, `docs/README.md`, and `docs/getting-started.md`.

### 8.2 Two-Tier Disclosure & Copy Sweep

- **User docs** (`README.md`, `docs/getting-started.md`, `docs/how-it-works.md`, `docs/privacy-and-security.md`, `docs/using-the-map.md`, `docs/troubleshooting.md`, `docs/project-files.md`, `docs/unattended.md`, `CONTRIBUTING.md`):
  - Plain language only (no `structured`, `'files'` Tool Mode).
  - Plainly state Blueprint Change works on the map with **Claude Code, Codex, and Antigravity**, while **OpenCode, Pi, and GitHub Copilot** support Ask/Flows and copy-ready **Resolve with …** / **Build this with …** prompts (with `--engine` noted in `docs/troubleshooting.md`).
  - Disclose read-only enforcement and caveats for all 6 harnesses in `docs/privacy-and-security.md` and `docs/how-it-works.md`.
  - Keep `CLAUDE.local.md`, Claude app (`--artifact`), and **Use my Claude email** explicitly scoped to Claude Code only.
  - Replace generic `"Claude or Codex"` / `"Claude Code or Codex"` phrasing with `"your coding agent"` / `"a supported coding agent"` across those docs and `CONTRIBUTING.md`.
- **Contributor docs (`docs/development.md`):**
  - Add Canonical Domain Vocabulary (Section 2), 6-engine capability table under `## Adding an agent`, updated Repo Layout tree, local testing commands (`--agent`, `--engine`), test table rows, and updated `### Releasing` (bumping all 4 `plugin.json` manifests + `README.md` badge + `agy plugin validate .`).

---

## 9. Five-Branch Layered Implementation Plan (Downstream Fork)

Merge each branch onto `cachemoney/floorplan`'s `main` via `git merge --no-ff` at `0.11.0` + `## Unreleased` after passing its verification gate:

### Branch 1: `feat/agent-registry-foundation`

- **Scope:** Pure-data `skills/floorplan/assets/agents.mjs` (initially `ENGINE_ORDER = ['claude', 'codex']` + `none`), `VIEWER_AGENTS` injection in `build.mjs` + `viewer.html`, `'files'` Tool Mode in `graph-query.js` (plus `engine !== 'page'` blueprint fix), `detectAgent()` / `cliLabel()` / `scrubAgentEnv()` / `engineFlagNames()` refactoring across `agent.mjs`, `open.mjs`, `serve.mjs`, `50-cloud.js` (`S.engine === 'claude'`), `60-export.js`, upgraded `resolveCli()` + `onClose` hook + normalized `describeTool()`, `noClis()` across all 7 server tests, `SKILL.md` trim (<24 KB via `references/frameworks.md`) + step-6 guardrail, `tools/checksums.mjs --skill`, `tests/read-only-install.test.mjs` (`PLACED`), `tests/unattended.test.mjs` (`agentLabels()`), `tests/supply-chain.test.mjs` (`agents.mjs` lock with `bins = ['claude', 'codex']`), `tests/release.test.mjs` (budgets, stale-copy, doc-link checks), generic copy sweep, and `docs/development.md` vocabulary.
- **Gate:** `npm test`, `claude plugin validate .`.

### Branch 2: `feat/antigravity-support`

- **Scope:** Add `antigravity` (`agy`, `--agy`/`FLOORPLAN_AGY`, `toolMode: 'files'`, `structured: true`, `schemaFile: 'raw'`, `.cache/antigravity-settings.json`, `denied_actions` failure handling, `view_file`), `.antigravity-plugin/plugin.json`, `PARTS += '.antigravity-plugin'` in `tools/checksums.mjs`, `tests/fixtures/fake-cli/fake-antigravity.mjs`, coverage in `ask.test.mjs`, `blueprint-change.test.mjs`, `agents.test.mjs`, `supply-chain.test.mjs` (manifest whitelist + `bins += 'agy'`), `release.test.mjs` (manifest version lock + logo), `docs/antigravity.md`, `README.md`/`docs/*` Antigravity updates, `CHANGELOG.md` `## Unreleased`.
- **Gate:** `npm test`, `claude plugin validate .`, `agy plugin validate .`, live real-project smoke test via `agy`.

### Branch 3: `feat/opencode-support`

- **Scope:** Add `opencode` (`OPENCODE_CONFIG_CONTENT` locked-down `floorplan_ask`, `toolMode: 'cli'`, `structured: false`, `onClose(0)`, `provider.*` `failCode`), `tests/fixtures/fake-cli/fake-opencode.mjs`, coverage in `ask.test.mjs`, `blueprint-change.test.mjs`, `agents.test.mjs`, `supply-chain.test.mjs` (ban `.opencode/plugins/`, `bins += 'opencode'`), `docs/opencode.md`, `README.md`/`docs/*` OpenCode updates, `CHANGELOG.md` `## Unreleased`.
- **Gate:** `npm test`, `claude plugin validate .`, `agy plugin validate .`, live real-project smoke test via `opencode`.

### Branch 4: `feat/pi-support`

- **Scope:** Add `pi` (`--no-session`, `instructionsFile: true`, `convos`, `toolMode: 'files'`, `structured: false`, exit-0 `stopReason: 'error'` handling, `pi-launcher.js` + `@earendil-works`/`@mariozechner` `resolveCli()` entries), `package.json` `"pi"` + `"pi-package"`, `tests/fixtures/fake-cli/fake-pi.mjs`, coverage in `ask.test.mjs`, `blueprint-change.test.mjs`, `agents.test.mjs`, `supply-chain.test.mjs` (`pkg.pi` deep-equal + `bins += 'pi'`), `docs/pi.md`, `README.md`/`docs/*` Pi updates, `CHANGELOG.md` `## Unreleased`.
- **Gate:** `npm test`, `claude plugin validate .`, `agy plugin validate .`, live real-project smoke test via `pi`.

### Branch 5: `feat/copilot-support`

- **Scope:** Add `copilot` (piped `stdin`, `--sync-session=off`, `--resume`, `toolMode: 'files'`, `structured: false`, `session.start` `data.sessionId` priority over `#5692`-redacted `result.sessionId`, `rg` in `describeTool()`), root `plugin.json` + `.github/plugin/marketplace.json`, `PARTS += '.github/plugin', 'plugin.json'` in `tools/checksums.mjs`, `tests/fixtures/fake-cli/fake-copilot.mjs`, coverage in `ask.test.mjs`, `blueprint-change.test.mjs`, `agents.test.mjs`, `supply-chain.test.mjs` (`com.github.copilot/hooks/` ban + manifest whitelists + `bins += 'copilot'`), `release.test.mjs` (4-manifest version lock + `.github/plugin/marketplace.json`), `docs/copilot.md`, `README.md`/`docs/*` Copilot updates, `CHANGELOG.md` `## Unreleased`.
- **Gate:** `npm test`, `claude plugin validate .`, `agy plugin validate .`, offline fake-CLI verification (`copilot` not required locally).

---

## 10. Upstream Sync & Harness-Porting Automation (`scripts/sync-floorplan-upstream.py`)

Because `repositories/floorplan` must contain zero extra scripts or dependencies, this automation lives in the meta-workspace at `scripts/sync-floorplan-upstream.py` (PEP 723 inline metadata if needed, zero third-party deps required, executed via `uv run scripts/sync-floorplan-upstream.py`).

### 10.1 CLI Interface

```text
uv run scripts/sync-floorplan-upstream.py
  [--repo repositories/floorplan]
  [--upstream upstream]
  [--branch main]
  [--since <sha>]
  [--dry-run | --create-issue]
  [--target-repo cachemoney/agent-workspace]
```

- Defaults to `--dry-run` (prints the Markdown sync report to stdout without touching GitHub or git working trees).

### 10.2 Execution Flow

1. **Fetch & resolve commit range (read-only):**
   - Verify remote `<upstream>` exists in `--repo` (exit non-zero with setup hint `git -C repositories/floorplan remote add upstream https://github.com/haydenschmitty/floorplan.git` if missing).
   - Run `git -C <repo> fetch <upstream> <branch>`.
   - Compute `base = <since>` if provided, else `git -C <repo> merge-base HEAD <upstream>/<branch>`, and `head = git -C <repo> rev-parse <upstream>/<branch>`.
   - If `git -C <repo> rev-list --count <base>..<head>` is `0`, print `"Up to date with <upstream>/<branch> (<head8>)."` and exit `0`.
2. **Collect commits & changed paths:**
   - Run `git log --no-merges --format="%h %ad %an %s" --date=short <base>..<head>` and `git diff --name-status <base>..<head>` + `git diff --stat <base>..<head>`.
3. **Classify Harness-Sensitive Surfaces vs. Harness-Neutral Changes:**
   - **Harness-Sensitive Surfaces** (mapped to impacted harnesses and invariants):
     - `skills/floorplan/assets/serve.mjs`, `skills/floorplan/assets/graph-query.js`, `skills/floorplan/assets/agents.mjs`, `skills/floorplan/scripts/lib/agent.mjs`, `skills/floorplan/scripts/open.mjs`, `skills/floorplan/scripts/build.mjs`: check `ENGINES`, `'files'` Tool Mode / ~12 KB `overview()` cap, `resolveCli()`, `scrubAgentEnv()`, `describeTool()`, `failCode()`, `/*__FLOORPLAN_AGENTS__*/` ordering.
     - `skills/floorplan/assets/viewer.html`, `skills/floorplan/assets/ui/*`: check `AGENT` registry usage, `S.engine === 'claude'`, no hardcoded `"Claude or Codex"` copy.
     - `skills/floorplan/SKILL.md`, `skills/floorplan/workflow.json`, `skills/floorplan/references/*`: check `SKILL.md` `< 24000` UTF-8 bytes & `<= 1024` char description, step-6 subagent guardrail, `allowed-tools` lock.
     - `.claude-plugin/*`, `.codex-plugin/*`, `.agents/*`, `package.json`, `tools/checksums.mjs`: check 4-manifest version lockstep, `package.json` `"pi"` object, `PARTS`, and `CHECKSUMS.txt`.
     - `tests/{supply-chain,release,ask,agents,blueprint-change,read-only-install,unattended}.test.mjs`, `tests/helpers.mjs`: check `noClis()`, manifest whitelists, fake-CLI fixtures.
     - `README.md`, `docs/*`, `CHANGELOG.md`, `CONTRIBUTING.md`: check 6-harness capability disclosure, fork URLs, `tests/release.test.mjs` doc-link & stale-copy assertions.
   - **Harness-Neutral Changes:** language/framework scanners (`scripts/lib/*` except `agent.mjs`), scan fixtures, and domain parser tests (note as expected clean merge).
4. **Emit structured Markdown report + per-harness porting checklist:**
   - Include hidden dedup marker `<!-- floorplan-upstream-sync: <base8>..<head8> -->`.
   - Summarize upstream commits, diffstat, **Harness-Sensitive Surfaces** (grouped by triggered invariant), **Harness-Neutral Changes**, a 4-harness porting checklist (`antigravity`, `opencode`, `pi`, `copilot`), and the exact merge + verification commands (`git -C repositories/floorplan merge --no-ff <head8>`, `npm test`, `claude plugin validate .`, `agy plugin validate .`).
5. **Create deduplicated GitHub issue (`--create-issue`):**
   - Query `gh issue list --repo <target-repo> --state all --search "floorplan-upstream-sync: <base8>..<head8>" --json number,url` (checking the hidden marker in issue bodies).
   - If already present, print the existing issue URL and exit `0` without creating a duplicate.
   - Otherwise create **one** consolidated issue via `gh issue create --repo <target-repo> --title "Sync Floorplan upstream (<base8>..<head8>): <N> commits" --label ready-for-agent --body-file -`.
6. **Scheduling:** Can be triggered manually via `uv run scripts/sync-floorplan-upstream.py --create-issue` or wired into a weekly GitHub Actions workflow / `/schedule` job.
