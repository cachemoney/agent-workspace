# Research Report: Google Antigravity Harness Capabilities & CLI Contract for Floorplan

**Date:** 2026-12-16  
**Ticket:** [cachemoney/agent-workspace#18](https://github.com/cachemoney/agent-workspace/issues/18) (Wayfinder Map [#15](https://github.com/cachemoney/agent-workspace/issues/15))  
**Target Repository:** `repositories/floorplan`  
**Inspected CLI:** `/usr/bin/agy` (`agy --version` -> `1.5.31`)  

---

## Executive Summary

Google Antigravity (`agy` CLI `1.5.31`, Antigravity App `2.41.1`, Antigravity IDE `2.10.0`, IDE extensions) supports the open Agent Skills standard (`.agents/skills/<name>/SKILL.md`), a rich native plugin format (`plugin.json` or `.antigravity-plugin/plugin.json`), deterministic shell session env vars (`ANTIGRAVITY_AGENT=1`, etc.), and a non-interactive headless CLI (`agy -p`) with `--output-format stream-json`, `--json-schema`, `--conversation <id>`, `--mode plan`, and session-only `--settings`.

However, empirical testing against `agy 1.5.31` and official documentation surfaces four critical integration caveats for Floorplan:

1. **Packaging & `SKILL.md` limits:** `agy plugin validate` rejects repos that only ship `.claude-plugin/plugin.json` (requiring root `plugin.json`, `.antigravity-plugin/plugin.json`, or `.gemini-plugin/plugin.json`). Furthermore, Floorplan's `skills/floorplan/SKILL.md` body is **25,587 bytes**, exceeding Antigravity's **24,000-byte** preloaded body limit (triggering a validation warning), and Antigravity does **not** execute `!` inline command preprocessing or expand `$ARGUMENTS` or `${CLAUDE_SKILL_DIR}`.
2. **No personal uncommitted project-notes file:** Antigravity has no `CLAUDE.local.md` equivalent; `AGENTS.md` and `GEMINI.md` are shared/committed, and `personal_customization_dir` in `.gemini/config.json` is repo-configured rather than a single git-excluded local note file.
3. **Read-only & MCP suppression caveats in `serve.mjs`:** `agy` has **no** `--tools` / `--disallowedTools` flag, **no** `--strict-mcp-config` / `--no-mcp` flag (MCP tools still load into prompt context even when `permissions.deny: ["mcp(*)"]` blocks calling them), and **no** read-only sandbox flag (`--sandbox` mounts project folders **read-write**). Write blocking can be enforced via `--mode plan` + `--settings` (`permissions.deny: ["write_file(*)", "mcp(*)"]`), and `node floorplan/query.mjs` can be allowlisted with `command(node floorplan/query.mjs)`, **but** any unallowed `run_command` attempt in headless `request-review` mode soft-denies and **terminates the turn with `response: ""` and `denied_actions`**, and `--ephemeral` does not exist (every `agy -p` saves a conversation to SQLite).
4. **Rate-limit error string gap:** `agy` emits `"reached your ... quota limit"` / `RESOURCE_EXHAUSTED` / `NON_RETRYABLE_QUOTA_EXCEEDED`, which Floorplan's current `failCode()` regex (`/usage limit|rate limit|too many requests|\b429\b/i`) does not match on `"quota limit"`.

### Summary Matrix Across Floorplan Integration Surfaces

| Surface | Capability | Antigravity (`agy 1.5.31` / App / IDE) Status | Floorplan Impact / Gap |
| :--- | :--- | :--- | :--- |
| **1. Packaging** | Skill discovery | `.agents/skills/<name>/SKILL.md` (and `.agent/`, `_agents/`, `_agent/`, `~/.gemini/config/skills/`, `~/.agents/skills/`, CLI-only `~/.gemini/antigravity-cli/skills/` & `~/.gemini/skills/`) | Works out of the box if symlinked/copied to `.agents/skills/` or packaged in a plugin |
| **1. Packaging** | Plugin manifest | `plugin.json` or `.antigravity-plugin/plugin.json` (also `.gemini-plugin/plugin.json` or `agent-plugins.org` 1.0.0/1.1.0 `$schema`) | `.claude-plugin/plugin.json` alone fails `agy plugin validate`; adding `.antigravity-plugin/plugin.json` passes with 0 hooks/MCP/deps |
| **1. Packaging** | `SKILL.md` frontmatter & vars | Only `name`, `description`, `disable-slash-command`, `disable-model-invocation`, `license`, `compatibility` used; `allowed-tools` ignored (no error); `!`, `$ARGUMENTS`, `${CLAUDE_SKILL_DIR}` **not** expanded | Needs relative paths or fallback text (like Codex); `SKILL.md` body (25,587 B) exceeds 24,000 B preload cap |
| **1. Packaging** | Install / update UX | `agy plugin install <github-url \| local-dir \| name@marketplace>`; re-run `install` to update (no `agy plugin update`) | Zero hooks/deps compatible; `tests/supply-chain.test.mjs` needs `.antigravity-plugin/plugin.json` allowlisted if added |
| **2. Detection** | Shell env vars (`DETECT`) | `ANTIGRAVITY_AGENT=1`, `ANTIGRAVITY_LS_ADDRESS`, `ANTIGRAVITY_CONVERSATION_ID`, `ANTIGRAVITY_LS_VERSION`, `ANTIGRAVITY_APP_DATA_DIR`, etc. | Detect via `!!(env.ANTIGRAVITY_AGENT \|\| env.ANTIGRAVITY_CONVERSATION_ID \|\| env.ANTIGRAVITY_LS_ADDRESS)` |
| **2. Detection** | Nested-session scrub (`cliEnv()`) | `agy -p` runs when `ANTIGRAVITY_*` is present, but inherits parent LS/conversation/CSRF vars if not scrubbed | Scrub harness `ANTIGRAVITY_*` session vars (`AGENT`, `AGENTAPI_EXE`, `APP_DATA_DIR`, `CONVERSATION_ID`, `ROOT_CONVERSATION_ID`, `TRAJECTORY_ID`, `LS_ADDRESS`, `LS_VERSION`, `CSRF_TOKEN`, `PROJECT_ID`, `SOURCE_METADATA`); keep `ANTIGRAVITY_ADC_AUTH` & `ANTIGRAVITY_PYTHON` |
| **2. Detection** | Personal project notes | **None** (`AGENTS.md` / `GEMINI.md` are shared; `personal_customization_dir` is repo-configured) | Skip `CLAUDE.local.md` injection (same as Codex) |
| **3. Headless CLI** | Non-interactive invocation | `agy -p` (`--print`, `--prompt`) with stdin or arg, `--output-format stream-json`, `--json-schema`, `--conversation <id>`, `--model` | Native headless CLI exists; `agy` binary on `PATH`, `~/.local/bin/agy` (macOS/Linux), `%LOCALAPPDATA%\agy\bin\agy.exe` (Windows) |
| **3. Headless CLI** | `--version` output | Bare semver: `1.5.31` | `cliLabel()` regex misses bare semver (returns `CLI_NAMES.agy`), correctly flags wrappers like `devin 1.0.0` |
| **3. Headless CLI** | Read-only enforcement | `--mode plan` + `--settings` (`toolPermission: "request-review"`, `enableTerminalSandbox: false`, `permissions.deny: ["write_file(*)", "mcp(*)"]`, `allow: ["read_file(*)", "command(node floorplan/query.mjs)"]`) | `--sandbox` is RW; no `--tools` flag; unallowed `run_command` hits Ask -> soft-deny **aborts turn with `response: ""`**; user `settings.json` `allow` merge vs replace unverified |
| **3. Headless CLI** | MCP / plugin suppression | **Not supported** (`permissions.deny: ["mcp(*)"]` blocks calls, not schema loading) | User MCP server schemas still load into prompt context |
| **3. Headless CLI** | Structured output & Change | `--json-schema <json-or-file>` sets `result.structured_output` (works with Floorplan schemas without `strict()`) | Schema enforcement works; Blueprint Change eligibility depends on whether `--mode plan` + `--settings` read-only caveats are acceptable |
| **3. Headless CLI** | Streaming JSON & follow-ups | NDJSON `init`, `step_update` (`tool_name`, `tool_info.parameters`), `result` (`conversation_id`, `structured_output`, `denied_actions`); `--conversation <id>` resumes; **no** `--ephemeral` | Stream events map cleanly to `describeTool`; every `-p` run persists to `~/.gemini/antigravity-cli/conversations/` |
| **4. Subagents** | Parallel step 6 worksheets | `invoke_subagent` (built-in `self` / `research`, max depth 10, `workspace: "inherit"`) + `/run-workflow` + `/swarm` | `invoke_subagent` with `TypeName: "self"`, `Workspace: "inherit"` directly executes parallel worksheet descriptions |

---

## Primary Sources Inspected

### Local CLI & Built-in Skill Documentation
- Binary: `/usr/bin/agy` (`agy --version` -> `1.5.31`), `agy --help`, `agy plugin --help`, `agy plugin validate --help`, `agy mcp --help`, `agy acp --help`, `agy agent --help`, `agy conversations --help`, `agy models --help`, `agy usage --help`, `agy login --help`, `agy install --help`
- Built-in skills (local install):
  - `/home/cache/.gemini/antigravity-cli/builtin/skills/agy-customizations/SKILL.md` and `docs/{skills,plugins,rules,json_configs,mcp_servers,hooks}.md`
  - `/home/cache/.gemini/antigravity-cli/builtin/skills/antigravity_guide/SKILL.md` and `references/{cli,ide,app}.md`
  - `/home/cache/.gemini/antigravity-cli/builtin/skills/migrate-agent-settings/SKILL.md`
  - `/home/cache/.gemini/antigravity-cli/builtin/skills/plugin/SKILL.md`

### Official Antigravity Documentation (`antigravity.google`)
- CLI Headless Mode: https://antigravity.google/docs/cli/headless.md
- CLI Reference: https://antigravity.google/docs/cli/reference.md
- CLI Execution Modes: https://antigravity.google/docs/cli/modes.md
- CLI Conversations: https://antigravity.google/docs/cli/conversations.md
- CLI Settings & Schema: https://antigravity.google/docs/settings.md and https://antigravity.google/schemas/v1/settings.json
- CLI Using / Troubleshooting / Usage / ACP / Best Practices: https://antigravity.google/docs/cli/using.md, https://antigravity.google/docs/cli/troubleshooting.md, https://antigravity.google/docs/cli/commands/usage.md, https://antigravity.google/docs/cli/acp.md, https://antigravity.google/docs/cli/best-practices.md
- Skills, Rules, Discovery, Plugins, Build Plugins, Marketplace: https://antigravity.google/docs/skills.md, https://antigravity.google/docs/rules.md, https://antigravity.google/docs/customization-discovery.md, https://antigravity.google/docs/plugins.md, https://antigravity.google/docs/build-plugins.md, https://antigravity.google/docs/marketplace.md
- Permissions & Terminal Sandbox: https://antigravity.google/docs/permissions.md, https://antigravity.google/docs/sandbox.md
- Subagents, Plan, Dynamic Workflows: https://antigravity.google/docs/subagents.md, https://antigravity.google/docs/plan.md, https://antigravity.google/docs/dynamic-workflows.md
- Install / Auth / Getting Started / Models / Plans / Migration: https://antigravity.google/docs/install.md, https://antigravity.google/docs/getting-started.md, https://antigravity.google/docs/models.md, https://antigravity.google/docs/plans.md, https://antigravity.google/docs/cli/gcli-migration.md, https://antigravity.google/docs/migration/claude-code.md, https://antigravity.google/docs/migration/workflows-to-skills.md
- Machine-readable APIs: https://antigravity.google/llms.txt, https://antigravity.google/api/releases.json

### Floorplan Files Inspected
- `repositories/floorplan/skills/floorplan/scripts/lib/agent.mjs`
- `repositories/floorplan/skills/floorplan/assets/serve.mjs`
- `repositories/floorplan/skills/floorplan/assets/graph-query.js`
- `repositories/floorplan/skills/floorplan/SKILL.md`
- `repositories/floorplan/tests/supply-chain.test.mjs`
- `repositories/floorplan/docs/development.md`

---

## Surface 1: Packaging & Skill Discovery

### 1.1 Skill Discovery Paths
Per `docs/customization-discovery.md`, `docs/skills.md`, and `docs/cli/gcli-migration.md`:
- **Workspace (project-scoped, committed):** `<dir>/.agents/skills/<name>/SKILL.md` (with backward-compatible aliases `.agent/`, `_agents/`, `_agent/`). Antigravity walks upward from CWD to the repository root (`.git` or non-colocated `.jj`), scanning `skills/` **one level deep** (plus SemVer package directories `skills/<package>/<version>/SKILL.md`).
- **Workspace `.gemini/skills/` is NOT loaded by Antigravity:** `docs/cli/gcli-migration.md` explicitly states: *"If your project contains custom workspace skills defined in `.gemini/skills/`, you must manually rename or relocate the folder to `.agents/skills/`."* (Background report `docs/research/skill-discovery-paths.md` conflated Gemini CLI's `.gemini/skills/` with Antigravity; Antigravity itself only loads `.agents/skills/` at workspace scope.)
- **Personal / global (machine-local):**
  - `~/.gemini/config/skills/<name>/SKILL.md` (highest global priority; shared by Antigravity App and CLI)
  - `~/.agents/skills/<name>/SKILL.md` (cross-tool global path; shared by App and CLI; lower priority than `~/.gemini/config/skills/`)
  - `~/.gemini/antigravity-cli/skills/` and `~/.gemini/skills/` (CLI-only; Antigravity App does not read them; take priority over workspace skills in the CLI)
  - Standalone Antigravity IDE also reads legacy `~/.gemini/antigravity/skills/` (`docs/skills.md`).
- **Discovery manifests (`skills.json`):** `.agents/skills.json` (workspace) or `~/.gemini/config/skills.json` (global) can point to non-standard directories such as `skills/` via `entries: [{ "path": "skills" }]` (`agy-customizations/docs/json_configs.md`, `docs/customization-discovery.md`).

### 1.2 Plugin & Marketplace Manifests
Per `docs/build-plugins.md`, `docs/plugins.md`, and `agy plugin validate`:
- **Plugin manifest locations:** `<plugin-root>/plugin.json`, `<plugin-root>/.antigravity-plugin/plugin.json` (takes precedence over root `plugin.json` in multi-provider repos), or `<plugin-root>/.gemini-plugin/plugin.json`.
  - When `.antigravity-plugin/plugin.json` is used, component folders (`skills/`, `agents/`, `rules/`, `scripts/`, `mcp_config.json`, `hooks.json`) still live at `<plugin-root>`.
  - `plugin.json` (`https://antigravity.google/schemas/v1/plugin.json`) has `"additionalProperties": false` and accepts: `$schema`, `name` (`^[a-z0-9]+(-[a-z0-9]+)*$`), `displayName`, `description`, `version`, `disabled`, `logo`, `suggestedPrompts` (max 3), `skills` (string or string[] extra skill paths relative to `<plugin-root>`, optional when using default `skills/`), `author`, `homepage`, `repository`, `license`, `keywords`, `extensions`.
  - Antigravity also supports the open **Agent Plugins** 1.0.0 / 1.1.0 specification (`https://agent-plugins.org/schemas/1.0.0/plugin.schema.json` or `1.1.0`), detected via `$schema` (`docs/build-plugins.md`).
- **Marketplace catalogs:** Official Google (`antigravity-plugins-official`) and Partner (`antigravity-plugins-partners`) catalogs use `marketplace.json` hosted by Google (`gstatic.com` URLs verified in `/usr/bin/agy`). Unlike Claude/Codex, third-party GitHub repos do **not** require a repo-local `marketplace.json` to install via CLI—users install directly via GitHub URL (`agy plugin install https://github.com/<owner>/<repo>`). `agy plugin validate <path/to/marketplace.json>` validates all plugins listed in a `marketplace.json`.
- **Empirical check on `repositories/floorplan`:**
  - Running `agy plugin validate --json /home/cache/Work/agent-tools/agent-workspace/repositories/floorplan` **failed (1 error)**:
    `"no plugin.json found at the plugin root or in .antigravity-plugin or .gemini-plugin. This looks like a Claude Code plugin: \`plugin install\` converts it, but it doesn't load as is"`.
  - Running `agy plugin validate --json` on a temporary copy with `.antigravity-plugin/plugin.json` added **passed with 0 errors**, 1 warning, and 1 note:
    - Warning (`skills/floorplan/SKILL.md`): `"the body is 25587 bytes; only the first 24000 are loaded"`
    - Note (`.antigravity-plugin/plugin.json`): `"no logo: the plugin shows a generic icon..."`
  - Notice `agy plugin validate` did **not** warn or error on `.claude-plugin/`, `.codex-plugin/`, `.agents/plugins/marketplace.json`, or `allowed-tools` in `SKILL.md`.

### 1.3 `SKILL.md` Frontmatter & Feature Compatibility
Per `docs/skills.md`, `docs/build-plugins.md`, `docs/migration/claude-code.md`, and `builtin/skills/migrate-agent-settings/SKILL.md`:
- **Frontmatter fields recognized:** `name` (required for plugins; must match folder name), `description` (required), `disable-slash-command` (optional boolean, hides `/<name>`), `disable-model-invocation` (optional boolean, documented in `build-plugins.md`), `license`, `compatibility`.
- **`allowed-tools`:** **Ignored** by Antigravity (neither enforced nor errored on by `agy plugin validate`). Antigravity enforces tool restrictions only via `settings.json` `permissions` (`allow`/`ask`/`deny`), execution `--mode`, or custom subagent `tools:` allowlists (`docs/permissions.md`, `docs/subagents.md`).
- **`!` inline command preprocessing:** **Not supported.** A line like ``Existing map: !`node ${CLAUDE_SKILL_DIR}/scripts/status.mjs || true` `` is passed verbatim as literal Markdown text; the agent must read Floorplan's fallback note and run `status.mjs` itself.
- **`$ARGUMENTS` / `$1`:** **Not expanded.** Confirmed by `docs/migration/claude-code.md` and `migrate-agent-settings/SKILL.md` (line 142: *"Replace `$ARGUMENTS`, `$1`, `{{args}}` with an instruction such as 'Apply this to what the user asked for.'"*).
- **Skill directory variables (`${CLAUDE_SKILL_DIR}`):** **Not expanded** in `SKILL.md`. `docs/build-plugins.md` states: *"Inside `SKILL.md`: Reference helper scripts and docs bundled within that same skill folder using paths relative to the skill directory (such as `scripts/check.mjs` or `references/checklist.md`)."* (`${PLUGIN_ROOT}` and `${PLUGIN_DATA}` are expanded only in plugin `mcp_config.json` and portable 1.1.0 `hooks.json`).
- **24,000-byte body cap:** `docs/skills.md` documents a **24,000-byte** preloaded body truncation limit (and `agy plugin validate` warns on Floorplan's 25,587-byte `SKILL.md` body). When invoked on demand via `view_file`, `view_file` has a per-read ceiling of **800 lines / 46,080 bytes** (`docs/skills.md`).

### 1.4 Install / Update UX Without Hooks or Dependencies
- **Plugin install:** `agy plugin install https://github.com/<owner>/<repo>` (or local path `agy plugin install ./floorplan`) unpacks into `~/.gemini/config/plugins/<name>/` (read-only cache; `docs/build-plugins.md`). If `.antigravity-plugin/plugin.json` is added, **no conversion** is needed; without it, `agy plugin install` converts `.claude-plugin/plugin.json` into a native plugin (still 0 hooks/deps).
- **Plugin update:** There is **no** `agy plugin update` subcommand (`agy plugin --help` lists `list`, `import`, `install`, `uninstall`, `enable`, `disable`, `validate`, `link`). Updating a GitHub/local plugin means re-running `agy plugin install <target>`, which replaces `~/.gemini/config/plugins/<name>/` while preserving user enable/disable preferences in `config.json` (`docs/plugins.md`).
- **Direct skill install (no plugin):** Copy/symlink `skills/floorplan/` into `.agents/skills/floorplan` (workspace) or `~/.agents/skills/floorplan` / `~/.gemini/config/skills/floorplan` (global), or register `"skills"` via `.agents/skills.json` / `~/.gemini/config/skills.json`.
- **Supply-chain compatibility (`tests/supply-chain.test.mjs`):** Adding `.antigravity-plugin/plugin.json` introduces zero hooks (`hooks.json`), zero MCP servers (`mcp_config.json`), and zero dependencies; `tests/supply-chain.test.mjs` currently only checks `.claude-plugin/` and `.codex-plugin/`, so it would simply add a check for `.antigravity-plugin/plugin.json` if Floorplan ships native Antigravity plugin metadata.

---

## Surface 2: Session Detection & Personal Notes

### 2.1 Environment Variables Set in Shell Commands (`DETECT`)
Verified directly in the live `agy 1.5.31` shell environment (`env`) and cross-checked against `/home/cache/.gemini/antigravity-cli/builtin/skills/plugin/SKILL.md` (shared across CLI, App, and IDE) and `/usr/bin/agy` strings:
- `ANTIGRAVITY_AGENT=1`
- `ANTIGRAVITY_AGENTAPI_EXE=/usr/bin/agy`
- `ANTIGRAVITY_APP_DATA_DIR=/home/cache/.gemini/antigravity-cli` (product-specific: `antigravity-cli`, `antigravity` in App, `antigravity-ide` in IDE per `agy-customizations/docs/hooks.md`)
- `ANTIGRAVITY_CONVERSATION_ID=<uuid>`
- `ANTIGRAVITY_ROOT_CONVERSATION_ID=<uuid>`
- `ANTIGRAVITY_TRAJECTORY_ID=<uuid>`
- `ANTIGRAVITY_LS_ADDRESS=<host:port>`
- `ANTIGRAVITY_LS_VERSION=cli-1.5.31`
- `ANTIGRAVITY_CSRF_TOKEN=<token>`
- `ANTIGRAVITY_PROJECT_ID=<id>` (e.g. `default-cli-project`)
- `ANTIGRAVITY_SOURCE_METADATA=<json>`

**Recommendation for `scripts/lib/agent.mjs` `DETECT`:**
```js
antigravity: (env) => !!(env.ANTIGRAVITY_AGENT || env.ANTIGRAVITY_CONVERSATION_ID || env.ANTIGRAVITY_LS_ADDRESS),
```
`ANTIGRAVITY_AGENT=1` is the primary sentinel, with `ANTIGRAVITY_CONVERSATION_ID` and `ANTIGRAVITY_LS_ADDRESS` as fallbacks shared across Antigravity CLI, App, and IDE.

### 2.2 Nested-Session Env Vars to Scrub in `serve.mjs` `cliEnv()`
Running `agy -p` inside an active `agy` session with all `ANTIGRAVITY_*` variables present succeeded in our live test (unlike Claude Code, `agy -p` does not exit with a nested-session error). However, `/usr/bin/agy` contains logic reading `ANTIGRAVITY_LS_ADDRESS`, `ANTIGRAVITY_CSRF_TOKEN`, `ANTIGRAVITY_CONVERSATION_ID`, `ANTIGRAVITY_PROJECT_ID`, and `ANTIGRAVITY_AGENTAPI_EXE` (and checks `"attached to a shared agy server"`). Scrubbing the session-injected `ANTIGRAVITY_*` variables in `cliEnv()` prevents spawned Ask/Flow/Change processes from inheriting the parent conversation's IDs, language server address, or CSRF token, while **preserving** user configuration vars like `ANTIGRAVITY_ADC_AUTH` and `ANTIGRAVITY_PYTHON`:
```js
/^ANTIGRAVITY_(AGENT|AGENTAPI_EXE|APP_DATA_DIR|CONVERSATION_ID|ROOT_CONVERSATION_ID|TRAJECTORY_ID|LS_ADDRESS|LS_VERSION|CSRF_TOKEN|PROJECT_ID|SOURCE_METADATA)$/
```

### 2.3 Personal, Uncommitted Project-Notes File
**Does not exist.** Verified across `docs/rules.md`, `docs/customization-discovery.md`, `agy-customizations/docs/rules.md`, and `/usr/bin/agy` binary strings:
- Antigravity loads project rules from `AGENTS.md`, `GEMINI.md`, `.agents/AGENTS.md`, `.agents/GEMINI.md`, and `.agents/rules/*.md` (all team-shared/committed).
- Global personal rules live in `~/.gemini/AGENTS.md`, `~/.gemini/GEMINI.md`, `~/.gemini/config/AGENTS.md`, `~/.gemini/config/GEMINI.md`, and `~/.gemini/config/rules/*.md` (apply across **all** projects, not per-project).
- `personal_customization_dir` in `.gemini/config.json` (e.g. `"people/{user}"`) is a repository-level configuration for committed per-user subdirectories inside a team repo, not an untracked local file like `CLAUDE.local.md`.
- Floorplan should treat Antigravity like Codex here and **skip** writing `CLAUDE.local.md` (or `GEMINI.local.md`, which Antigravity does not read).

---

## Surface 3: Headless CLI Engine (`serve.mjs`)

### 3.1 Binary Discovery & `--version` Format
- **CLI binary name:** `agy` (no standalone `antigravity` CLI binary exists; `Antigravity` / `Antigravity.app` are GUI desktop Electron/IDE applications).
- **Discovery paths (`find`):**
  - `which('agy')` (`where agy` on Windows)
  - **Linux / macOS:** `path.join(HOME, '.local', 'bin', 'agy')` (official installer default per `docs/getting-started.md` and `docs/cli/troubleshooting.md`); system packages on Linux may install to `/usr/bin/agy` (found via `which('agy')`).
  - **Windows:** `path.join(process.env.LOCALAPPDATA || '', 'agy', 'bin', 'agy.exe')` (official installer default `C:\Users\<username>\AppData\Local\agy\bin` per `docs/getting-started.md` and `docs/cli/troubleshooting.md`).
- **`--version` format:** Bare version string, e.g. `1.5.31`.
  - In `agent.mjs` `cliLabel(engine, version)`: `^([A-Za-z][\w.-]{0,40})\s+v?\d` does not match `1.5.31`, so `cliLabel` returns `CLI_NAMES.agy` (e.g. `'Antigravity CLI'`), while still detecting a mismatched wrapper such as `devin 1.0.0`.

### 3.2 Non-Interactive Invocation & Streaming JSON Format
Verified via `agy --help`, `docs/cli/headless.md`, and live `agy -p` runs on `agy 1.5.31`:
- **Invocation:** `agy -p <prompt>` (or prompt on `stdin`—Wait: verify stdin vs arg; `docs/cli/headless.md` shows `agy -p "..."` and `agy --input-format stream-json --output-format stream-json` reading NDJSON `{"event":"user","message":{"content":"..."}}` on `stdin`!). Note: `docs/cli/headless.md` warns *"Passing a prompt with the `-p` flag [with `--input-format stream-json`] drops the prompt"*. For single-turn subprocesses (like `claudeRun` / `codexRun`), either pass `-p` as an arg or use `--input-format stream-json` on `stdin` (which avoids OS command-line length limits for long `instructions + question` prompts and keeps prompts off `ps`!). Note: `agy` has **no** `--append-system-prompt` flag, so `mode.instructions` must be prepended to the user prompt (as `codexRun` already does).
- **Flags:**
  - `--output-format stream-json` (NDJSON events)
  - `--json-schema <json-or-path>` (enforces schema on terminal `result` event; Windows requires a file path per `docs/cli/headless.md` because PowerShell/CMD strip double quotes)
  - `--model <slug>` (from `agy models`, e.g. `gemini-4-hydrogen-medium`)
  - `--conversation <conversation_id>` (resumes a specific session)
  - `--disable-slash-commands` (prevents user questions starting with `/` from triggering slash commands/skills in print mode)
  - `--settings <json-or-path>` (session-only `settings.json` overrides, never saved to disk)
- **Live-verified NDJSON event stream (`--output-format stream-json`):**
  1. `init`:
     ```json
     {"event":"init","conversation_id":"...","init":{"cwd":"...","tools":[...],"permission_mode":"request-review","json_schema":{...}}}
     ```
  2. `step_update` (for `user_input`, `agent_response`, `tool`, `checkpoint`, `finish`):
     - Tool start (`state === "ACTIVE"`, `step_type === "tool"`):
       ```json
       {"event":"step_update","step_update":{"conversation_id":"...","step_index":2,"state":"ACTIVE","step_type":"tool","tool_name":"run_command","tool_info":{"name":"run_command","parameters":{"CommandLine":"node floorplan/query.mjs overview"}}}}
       ```
     - Other observed read-only built-in tool names in `init.tools`: `view_file` (file reads), `list_dir`, `find_by_name`, `grep_search`, `run_command`.
  3. `result` (terminal event):
     ```json
     {"event":"result","result":{"conversation_id":"...","status":"SUCCESS","response":"...","structured_output":{...},"json_schema":{...},"denied_actions":[...]}}
     ```
     - When `status !== "SUCCESS"`, `result.error` holds the error string.
     - Note: in `agy` stream-json, `structured_output`, `conversation_id`, `status`, and `error` sit inside `ev.result` (not top-level `ev`).

### 3.3 CLI-Enforced Read-Only Mode (`agy 1.5.31` Live Findings)
Antigravity has **no** `--tools` / `--disallowedTools` flag (unlike Claude) and **no** `--sandbox read-only` mode (unlike Codex—`docs/sandbox.md` states *"Your project folders are mounted read-write"* inside `--sandbox`).

However, we verified live on `agy 1.5.31` how `--mode plan` and `--settings` behave:
1. **`--mode plan` blocks workspace writes at the tool layer:** Attempting `write_to_file` in `--mode plan` fails with:
   `TOOL_ERROR: "tool call denied by pre-tool hook: Plan mode is on, and write_file changes the workspace..."`.
2. **`--settings` enforces `permissions.deny` and `permissions.allow`:** Passing:
   ```json
   {
     "toolPermission": "request-review",
     "enableTerminalSandbox": false,
     "permissions": {
       "deny": ["write_file(*)", "mcp(*)", "read_url(*)", "execute_url(*)", "download_url(*)"],
       "allow": ["read_file(*)", "command(node floorplan/query.mjs)"]
     }
   }
   ```
   produced two critical behaviors in live testing (`task-112`):
   - `node floorplan/query.mjs overview` ran without prompting (`exit 0`).
   - `echo should-be-denied` was **blocked** (`permission check failed for unsandboxed "echo should-be-denied"`).
   - **CRITICAL CAVEAT #1 (Turn-abort on Ask):** In headless mode, any tool call that hits **Ask** (i.e., any `run_command` not matched by `permissions.allow`, such as `ls` or `rg`) does **not** return an error for the model to recover from—it **immediately ends the turn** with `status: "SUCCESS"`, `response: ""`, and `denied_actions: [{"action":"command","display_name":"Bash"}]`! (By contrast, explicit `permissions.deny` rules like `write_file(*)` return `TOOL_ERROR` to the model so the turn can continue; however, `Deny > Ask > Allow` means putting `command(*)` in `deny` or `ask` would also block `command(node floorplan/query.mjs)`!)
   - **CRITICAL CAVEAT #2 (`--settings` vs user `permissions.allow`):** Because `--settings` overlays `settings.json` keys for the session, if a user has `"command(*)"` in their `~/.gemini/antigravity-cli/settings.json` `permissions.allow`, it is not documented in `docs/settings.md` whether `--settings.permissions` replaces or merges with user `permissions.allow` (and we did not mutate `~/.gemini/antigravity-cli/settings.json` to test this). Furthermore, if the user's `settings.json` sets `"agentMode": "auto"`, `--mode plan` overrides `agentMode` for the session (`docs/cli/modes.md`), while `"enableTerminalSandbox": false` and `"toolPermission": "request-review"` override `auto`'s sandbox auto-execution.
   - **CRITICAL CAVEAT #3 (No path-level read exclusion):** `permissions.deny` supports `read_file(/path)` (`docs/permissions.md`), so `floorplan/index.html` and `floorplan/.cache` could only be denied with absolute paths, and `view_file` (not `Read`) is the tool name.

**Bottom line on read-only enforcement:** Antigravity can enforce write-blocking via `--mode plan` + `permissions.deny: ["write_file(*)"]` and can scope `run_command` to `command(node floorplan/query.mjs)` when `toolPermission` is `"request-review"`, **but** if the model attempts any other shell command (instead of `view_file` / `grep_search` / `list_dir` / `find_by_name`), the turn aborts with an empty response and `denied_actions`.

### 3.4 MCP / Plugin Suppression
**Not supported.** Verified against `agy --help`, `docs/cli/reference.md`, `docs/settings.md`, and `schemas/v1/settings.json`:
- `agy` has **no** `--strict-mcp-config`, `--mcp-config`, `--no-mcp`, or `--disable-plugins` flag for `agy -p`. (`--include-default-customizations` exists only on `agy acp`, not on `agy` / `agy -p`.)
- `permissions.deny: ["mcp(*)"]` prevents *executing* MCP tools, **not** connecting to user-configured MCP servers (`~/.gemini/config/mcp_config.json`, `.agents/mcp_config.json`, enabled plugins) or injecting their tool descriptions/names into the prompt (`init.tools` still includes `call_mcp_tool`, `list_resources`, `read_resource`).

### 3.5 Structured Output & Blueprint Change Eligibility
- **`--json-schema`:** Verified live on `agy 1.5.31` with both a simple schema (`task-89`) and Floorplan's actual `FLOORPLAN_ANSWER_SCHEMA` (`task-112`, which includes optional `steps` and `followups`—no OpenAI-style `strict()` transformation needed).
- **Behavior:** On `--json-schema`, `agy` runs an internal schema-formatting step (`num_turns` increments by 1) and outputs the parsed object in `ev.result.structured_output` (with `ev.result.response` containing raw text plus JSON).
- **Blueprint Change eligibility (`structured: true`):** Technically `agy` satisfies the structured-output requirement (`--json-schema` -> `structured_output`). Whether `agy` meets `docs/development.md`'s read-only bar for enabling `structured: true` / Blueprint Change depends on accepting the `run_command` Ask-abort behavior and verifying `--settings` `permissions.allow` replacement semantics against user configs.

### 3.6 Ephemeral Follow-up Sessions
- **No `--ephemeral` / `--no-session-persistence` flag** exists in `agy --help`.
- Every `agy -p` invocation **persists** its conversation to SQLite under `~/.gemini/antigravity-cli/conversations/` (`agy conversations list` confirmed all test `-p` runs were saved).
- Follow-ups in Ask / Blueprint Change can pass `--conversation <conversation_id>` (from `ev.result.conversation_id`)—or keep a single `agy --input-format stream-json --output-format stream-json` process—with the caveat that these test/Ask conversations remain in the user's conversation history unless explicitly cleaned with `agy conversations clean <id> --yes`.

### 3.7 Auth & Rate-Limit Error Strings
Verified from `docs/cli/headless.md`, `docs/install.md`, and binary strings in `/usr/bin/agy`:
- **Auth errors:**
  - `"authentication required"` (`docs/cli/headless.md`, `/usr/bin/agy`: `"authentication required. Run '%s' to log in, then retry."`, `"authentication required. Run '%s' to log in."`)
  - `"GEMINI_API_KEY is not set"` (`docs/install.md`)
  - `"secret keyring is locked"` (`docs/cli/troubleshooting.md`)
  - Floorplan's `failCode()` `/authenticat/i` matches `"authentication required"`, though not `"GEMINI_API_KEY is not set"` or `"keyring is locked"`.
- **Rate-limit / quota errors:**
  - `"reached your %s quota limit. Resets %s."` / `"reached your quota limit."` (`/usr/bin/agy`)
  - `"NON_RETRYABLE_QUOTA_EXCEEDED"` / `"QUOTA_EXHAUSTED"` / `"RESOURCE_EXHAUSTED"` / `"rate limited"` (`/usr/bin/agy`)
  - **Gap in `serve.mjs` `failCode()`:** The current regex `/usage limit|rate limit|too many requests|\b429\b/i` does **not** match `"quota limit"`, `"QUOTA_EXHAUSTED"`, or `"RESOURCE_EXHAUSTED"`. Adding `quota\s*(?:limit|exceeded|exhausted)|resource_exhausted` would fix detection for Antigravity.

---

## Surface 4: Subagent / Parallel Workflow (`SKILL.md` Step 6)

Per `docs/subagents.md`, `docs/features.md`, `docs/dynamic-workflows.md`, and `docs/cli/reference.md`:
- **Primary mechanism (`invoke_subagent`):** Antigravity natively supports parallel background subagents via `invoke_subagent` (`TypeName: "self"` to inherit all parent tools including file editing, `Workspace: "inherit"` so subagents edit the shared `floorplan/descriptions/<key>.json` files directly, and distinct `Role` names per worksheet batch).
  - Each subagent starts with a clean context window, runs concurrently, and reports completion via `send_message` (max nesting depth: 10).
  - Subagents inherit parent permission scopes and sandbox settings (`docs/subagents.md`).
- **Additional native parallel orchestrators:**
  - **Dynamic Workflows (`/run-workflow` / `run_workflow` tool):** Runs a Python orchestration script using `parallel()` and `agent()` primitives (`docs/dynamic-workflows.md`)—well-suited for fanning out over many `worksheets/*.md` files when desired, though `invoke_subagent` works directly inside `SKILL.md` without an external Python script.
  - **Swarm (`/swarm`):** Coordinates named workers on a shared message board, only when explicitly invoked via `/swarm` (`docs/subagents.md`).
- **Fit for Floorplan Step 6:** Floorplan's existing instruction in `SKILL.md` step 6 (*"split the worksheets across parallel subagents if you have them, ~100–150 files each... tell it to edit only its own `descriptions/<key>.json` files"*) maps directly onto `invoke_subagent` (`TypeName: "self"`, `Workspace: "inherit"`).
