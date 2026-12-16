# Research Report: OpenCode Harness Capabilities and CLI Contract for Floorplan

**Date:** 2026-12-16  
**Status:** Completed  
**Ticket:** Wayfinder Map [#15](https://github.com/cachemoney/agent-workspace/issues/15), Research Ticket [#16](https://github.com/cachemoney/agent-workspace/issues/16)  
**Target Codebase:** `repositories/floorplan` (`skills/floorplan/scripts/lib/agent.mjs`, `skills/floorplan/assets/serve.mjs`, `skills/floorplan/SKILL.md`, `tests/supply-chain.test.mjs`, `docs/development.md`)

---

## Executive Summary

OpenCode **v2.5.1** (the current OpenCode V2 release line, rewritten in TypeScript/Effect on Bun, replacing V1) integrates cleanly with Floorplan on skill discovery, session detection, streaming JSON progress, and parallel subagent execution, with **two structural gaps** that shape Floorplan's integration design:

1. **No structured JSON schema enforcement on `opencode run`:** `opencode run --format json` streams JSONL execution events, **not** schema-validated final JSON (`--json-schema` / `--output-schema` does not exist on `opencode run`). OpenCode therefore **must** be registered in `serve.mjs` with `structured: false` (ineligible for Blueprint **Change**), using prompt instructions + `parseAnswer()` extraction fallback for Ask and Flow modes.
2. **Built-in `--agent plan` is not read-only; CLI-enforced read-only requires `OPENCODE_CONFIG_CONTENT`:** OpenCode's built-in `plan` agent still allows `shell: *` (`allow`) and `edit` inside `~/.opencode/plan/*`. However, invoking `opencode run --standalone` with an inline `OPENCODE_CONFIG_CONTENT` JSON payload that defines a locked-down primary agent (or overrides permissions) **does** enforce read-only access at the CLI/permission-engine level (`edit`/`write`/`patch`/`subagent`/`skill`/`webfetch`/`websearch` denied, `shell` restricted to `node floorplan/query.mjs *`).

### Summary Matrix

| Floorplan Surface | OpenCode v2.5.1 Capability | Verdict / Integration Notes |
|---|---|---|
| **Skill discovery paths** | `.agents/skills/`, `.opencode/skills/` (legacy `.opencode/skill/`), `.claude/skills/`, `~/.config/opencode/skills/`, `~/.agents/skills/`, `~/.claude/skills/`, system `/etc/opencode/skills/` (and macOS/Windows equivalents), plus `skills` config array (local paths or HTTP `index.json`) | **Native.** `.agents/skills/` is searched natively at project and global scopes, following symlinks. |
| **Plugin / marketplace manifest** | `opencode plugin add` requires a JS/TS module (`server`, `tui`, or `gui-experimental` entrypoint); no static skill-only plugin or marketplace manifest exists | **Not applicable for Floorplan.** Distribute via `.agents/skills/` / `~/.config/opencode/skills/` (or static HTTP skill catalog) instead of `plugins`. |
| **`SKILL.md` frontmatter & preprocessing** | Parses YAML frontmatter (`name`, `description`, `metadata["opencode/autoinvoke"]`, `disable-model-invocation`); ignores unknown fields (`allowed-tools`, `argument-hint`, `license`, `compatibility`); **no** `!`command`` or `$ARGUMENTS` or `${CLAUDE_SKILL_DIR}` expansion in `SKILL.md` | **Partial.** `SKILL.md` loads without error; `allowed-tools` is ignored; `!` and `$ARGUMENTS` only work in `commands/*.md`, so Floorplan's Codex fallback prose applies (though OpenCode supplies `Base directory for this skill: <dir>`). |
| **Session detection (`DETECT`)** | `shell.ts` sets `OPENCODE=1`, `OPENCODE_SESSION_ID=<id>`, `AGENT=1`, `AI_AGENT=opencode` (if unset) | **Reliable.** Detect via `!!(env.OPENCODE \|\| env.OPENCODE_SESSION_ID)` (distinct from generic `AGENT=1`). |
| **Nested-session scrubbing (`cliEnv`)** | No nested-session block in `opencode run`, but parent `OPENCODE*` / `AGENT` / `AI_AGENT` / `OPENCODE_PASSWORD` leak session metadata or server auth | **Recommended.** Scrub `OPENCODE`, `OPENCODE_SESSION_ID`, `AI_AGENT`, `AGENT`, `OPENCODE_PASSWORD`, `OPENCODE_SERVER_PASSWORD`, `OPENCODE_CONFIG*`, `OPENCODE_CLIENT`, `OPENCODE_PTY_*`. |
| **Personal uncommitted notes file** | Reads `AGENTS.md` (with per-directory `CLAUDE.md` fallback) and `~/.config/opencode/AGENTS.md` (`~/.claude/CLAUDE.md` fallback). No `AGENTS.local.md` or `CLAUDE.local.md` | **None.** Like Codex, skip `--claude-md` / local notes injection under OpenCode. |
| **Headless CLI invocation** | `opencode run --standalone --format json --archived` (reads prompt from stdin when positional message is omitted) | **Supported.** `--standalone` ensures a private stdio server so per-run `OPENCODE_CONFIG_CONTENT` applies. |
| **CLI-enforced read-only mode** | `--agent plan` allows `shell: *`; instead use `--standalone` + `OPENCODE_CONFIG_CONTENT` defining a custom agent with `permissions` (`*` deny, `read`/`grep`/`glob` allow, `shell: "node floorplan/query.mjs *"` allow) | **Supported via config env.** Enforced by OpenCode's `Permission` engine and `ShellParse` scanner (rejects unparseable shell commands when any `shell` deny exists). |
| **MCP / plugin suppression** | No `--no-mcp` / `--strict-mcp-config` CLI flag; `OPENCODE_CONFIG_CONTENT` can set `policies` denying `mcp.use: *`, `skill.use: *`, `plugin.use: *` (unless global/project `policies` explicitly allow them) + agent `*` deny | **Supported via config env (with policy caveat).** See §3.5 for `ManagedPolicy` precedence edge case. |
| **Structured JSON schema output** | No `--json-schema` / `--output-schema` flag on `opencode run` | **Unsupported (`structured: false`).** Ineligible for Blueprint Change. |
| **Streaming JSON events** | `--format json` emits JSONL events: `step_start`, `text`, `reasoning` (`--thinking`), `tool_use` (on tool completion), `step_finish`, `retry`, `background_wait`, `error` | **Supported.** Note `tool_use` fires on completion (`session.tool.success`/`failed`), not start; tool names are lowercase (`read`, `grep`, `glob`, `shell`, etc.). |
| **Ephemeral follow-up sessions** | No `--ephemeral` / `--no-save` (always writes SQLite `opencode.db`), but `--archived` hides the session from session lists and inboxes; `--session <id>` resumes it | **Supported (`--archived` + `--session`).** Or maintain in-memory history like Codex if statelessness is preferred. |
| **Parallel subagents (`SKILL.md` step 6)** | Built-in `subagent` tool launches `general` (read+edit) or `explore` (read-only) child sessions in background and notifies parent via `<background-result kind="subagent">` | **Native.** Use `general` subagent in parallel for `descriptions/<key>.json` worksheets. |

---

## Primary Sources Inspected

- **Local CLI & binary inspection (verified 2026-12-16):**
  - `/usr/bin/opencode` (wrapper script setting `OPENCODE_DISABLE_AUTOUPDATE=1` and executing `/usr/lib/opencode/opencode`)
  - `opencode --version` → `opencode v2.5.1`
  - `opencode --help`, `opencode run --help`, `opencode serve --help`, `opencode plugin --help`, `opencode plugin add --help`, `opencode mcp --help`, `opencode debug --help`, `opencode session --help`, `opencode upgrade --help`, `opencode debug paths`, `opencode debug agents`, `opencode debug config`
  - Embedded Bun bundle strings in `/usr/lib/opencode/opencode`
- **Official OpenCode source repository (`anomalyco/opencode`, tag `v2.5.1`):**
  - <https://github.com/anomalyco/opencode> (tag `v2.5.1`)
- **Official OpenCode documentation:**
  - Intro & Install: <https://opencode.ai/docs/>
  - Skills: <https://opencode.ai/docs/skills/>
  - CLI Intro: <https://opencode.ai/docs/cli/>
  - Instructions (`AGENTS.md` / `CLAUDE.md`): <https://opencode.ai/docs/rules/> (also <https://opencode.ai/docs/instructions/>)
  - Plugins: <https://opencode.ai/docs/plugins/>
  - Agents: <https://opencode.ai/docs/agents/>
  - Permissions: <https://opencode.ai/docs/permissions/>
  - Policies: <https://opencode.ai/docs/policies/>
  - MCP Servers: <https://opencode.ai/docs/mcp-servers/>
  - Config: <https://opencode.ai/docs/config/>
  - Commands: <https://opencode.ai/docs/commands/>
  - Tools: <https://opencode.ai/docs/tools/>
  - Migrate from V1: <https://opencode.ai/docs/migrate-v1/>
  - Troubleshooting: <https://opencode.ai/docs/troubleshooting/>

> [!NOTE]
> Earlier workspace notes in [docs/research/skill-discovery-paths.md](skill-discovery-paths.md) documented OpenCode V1 (Go-era strict regex, 1024-char description limits, `map[string]string` metadata restrictions, `permission.skill` objects). OpenCode V2 (`v2.5.1`, verified here) replaced those internals completely.

---

## 1. Packaging & Skill Discovery

### 1.1 Skill Discovery Paths and Precedence

Verified against `https://opencode.ai/docs/skills/`, `packages/core/src/config/discovery.ts`, `packages/core/src/config/plugin/skill.ts`, and `packages/core/src/config/plugin/skill-scan.ts`:

OpenCode automatically discovers skills in the following scopes and **lowest-to-highest precedence** order (later sources with the same ID override earlier ones):

1. **Built-in skills** (embedded)
2. **`.claude/skills`** (compatibility): `~/.claude/skills/`, then project `.claude/skills/` walking from farthest ancestor toward CWD (`OPENCODE_DISABLE_CLAUDE_CODE=1` or `OPENCODE_DISABLE_CLAUDE_CODE_SKILLS=1` disables)
3. **`.agents/skills`** (universal compatibility): `~/.agents/skills/`, then project `.agents/skills/` walking from farthest ancestor toward CWD
4. **Global OpenCode config dir**: `~/.config/opencode/skills/` (also system `/etc/opencode/skills/` on Linux, `/Library/Application Support/opencode/skills/` on macOS, `C:\ProgramData\opencode\skills\` on Windows)
5. **Project OpenCode dirs**: `.opencode/skills/` (and legacy `.opencode/skill/`) walking from farthest ancestor toward CWD
6. **Explicit `skills` array in `opencode.json(c)`**: local paths (relative to CWD, `~/...`, or absolute) and `http://`/`https://` HTTP catalogs (`index.json` listing `{ name, version, files: [...] }`). Config arrays are **combined** rather than replaced across config layers.

**Traversal rules (`SkillScan.scan` in `packages/core/src/config/plugin/skill-scan.ts`):**
- Follows directory and file **symlinks** via `fs.stat(target)`.
- Ignores dotfiles/dotdirs (`entry.name.startsWith(".")`) and `node_modules` (`FSUtil.ignoredDirectories`).
- Stops descending once `depth >= 6` (`MAX_DEPTH = 6`), or when a directory contains `SKILL.md` (does not scan inside a skill folder for sub-skills).
- Also loads flat `<source>/<id>.md` files at `depth === 0` (source root).
- **Skill ID** is derived strictly from the directory name (for `SKILL.md`) or filename stem (for root `*.md`), **not** from frontmatter `name`.

### 1.2 Plugin / Marketplace Manifests (Why Plugins Do Not Fit Floorplan)

Verified against `https://opencode.ai/docs/plugins/`, `packages/core/src/config/plugin/source.ts`, `packages/cli/src/commands/handlers/plugin/add.ts`, and `packages/plugin/src/host.ts`:

- OpenCode **does not have a static skill-only plugin or marketplace manifest** (`.claude-plugin/`, `.codex-plugin/`, and `marketplace.json` are ignored by OpenCode).
- `opencode plugin add <package>` installs npm or Git packages and calls `Host.resolve(installed)`, explicitly failing if no JS/TS `server`, `tui`, or `gui-experimental` entrypoint exists (`"Plugin package has no server, GUI, or TUI entrypoint"`).
- `ConfigPluginSource.scan` similarly skips local directories under `.opencode/plugins/` or `plugins` config entries unless `Host.resolve` finds a `server` or `gui` JS/TS entrypoint (`packages/core/src/config/plugin/source.ts`).
- Because Floorplan's supply-chain contract (`tests/supply-chain.test.mjs`) forbids hooks, MCP servers, and npm dependencies/install steps, Floorplan should **not** ship an OpenCode JS/TS plugin. Instead, OpenCode users get Floorplan natively through:
  - **Repo/user skills path:** `.agents/skills/floorplan/` (universal path shared with Codex/Cursor/Antigravity) or `~/.config/opencode/skills/floorplan/` / `~/.agents/skills/floorplan/` (e.g., `npx skills add` or cloning/copying `skills/floorplan`).
  - **Optional zero-dependency config catalog:** an HTTP `index.json` skill catalog URL in `opencode.jsonc`'s `"skills": [...]` array (note: HTTP catalogs download files into OpenCode's cache at load/update time when `version` increments, though `tests/supply-chain.test.mjs` should be kept free of runtime network fetches inside the skill scripts).

### 1.3 `SKILL.md` Frontmatter and Preprocessing Compatibility

Verified against `packages/core/src/config/plugin/skill-file.ts`, `packages/core/src/config/markdown.ts`, `packages/core/src/skill.ts`, `packages/core/src/config/plugin/command.ts`, and `https://opencode.ai/docs/skills/`:

- **YAML parser (`ConfigMarkdown.parseOption`):** Uses `gray-matter` with a `sanitize()` fallback that converts unquoted values containing colons or leading `[`/`{` with trailing text into YAML block scalars (`|-`). Floorplan's `SKILL.md` frontmatter parses cleanly.
- **Decoded frontmatter fields in `SkillFile.parse`:** Only four fields are read:
  - `name` (optional string — display label only)
  - `description` (optional string — required for model discovery; omitted from `<available_skills>` if absent)
  - `metadata` (optional `unknown` — specifically checks `metadata["opencode/autoinvoke"]`)
  - `disable-model-invocation` (optional boolean/string/number)
  - Note: OpenCode V2 **does not enforce** the Agent Skills regex `^[a-z0-9]+(-[a-z0-9]+)*$`, 64-char name limit, 1024-char description limit, or `map[string]string` metadata constraint at parse time (`opencode.ai/docs/skills/`).
- **`allowed-tools`:** Ignored by `SkillFile.parse` (neither errors nor restricts tools). OpenCode enforces tool access exclusively via `permissions` and `policies` in config/agent definitions.
- **`argument-hint`:** Ignored by `SkillFile.parse`.
- **`!` inline command preprocessing (`!`command``) and `$ARGUMENTS`:** Implemented **only** for slash commands (`evaluateTemplate` in `packages/core/src/config/plugin/command.ts`), **not** for skills (`Skill.prepare` in `packages/core/src/skill.ts` and `SessionPrompt.prepare` in `packages/core/src/session/prompt.ts`). When OpenCode loads a skill via the `skill` tool or `@floorplan`, the Markdown body is injected verbatim inside `<skill_content>`.
- **Skill directory variable (`${CLAUDE_SKILL_DIR}`):** **Not substituted** in `SKILL.md`. However, `Skill.toModelOutput` (`packages/core/src/skill.ts`) injects:
  ```text
  Base directory for this skill: <directory>
  Relative paths in this skill (e.g., scripts/, reference/) are relative to this base directory.
  ```
  So Floorplan's existing fallback note in `SKILL.md` (currently titled `**In Codex** (or any agent that left the two lines above unfilled):`) works for OpenCode too if updated to include OpenCode (telling the model to substitute the skill's base directory for `${CLAUDE_SKILL_DIR}`, run `status.mjs`, and read arguments from the user's message).

---

## 2. Session Detection & Personal Notes

### 2.1 Environment Variables Set When Running Shell Commands

Verified in `packages/core/src/tool/plugin/shell.ts` (lines 568–571) and `/usr/lib/opencode/opencode` binary strings:

When OpenCode's `shell` tool executes a command, it sets:
```ts
invocation.env.AGENT = "1"
invocation.env.OPENCODE = "1"
invocation.env.AI_AGENT ||= "opencode"
invocation.env.OPENCODE_SESSION_ID = context.sessionID
```
Note: `Tool.shell`'s description also explicitly documents `"The current session ID is available in the OPENCODE_SESSION_ID environment variable."`

- For `scripts/lib/agent.mjs` `DETECT`:
  - Check `!!(env.OPENCODE || env.OPENCODE_SESSION_ID)` (optionally also `env.AI_AGENT === 'opencode'`).
  - Do **not** match `env.AGENT === '1'` alone, because `AGENT=1` is a shared convention across multiple harnesses (and OpenCode sets `AI_AGENT ||= "opencode"` only if unset).

### 2.2 Nested-Session Env Vars to Scrub in `serve.mjs` `cliEnv()`

Verified in `packages/cli/src/env.ts`, `packages/cli/src/index.ts`, `packages/cli/src/server-process.ts`, `packages/cli/src/services/standalone.ts`, and `packages/core/src/config.ts`:

OpenCode CLI does **not** abort on nested invocations (unlike Claude Code's `CLAUDECODE` check). However, `process.env` inherited from an active OpenCode session contains parent-session and server-control variables that should be scrubbed in `cliEnv()` before spawning child engines (`claude`, `codex`, or `opencode`):

- **Session identity variables** (avoid misattributing child tool runs or leaking parent session ID):
  `OPENCODE`, `OPENCODE_SESSION_ID`, `AI_AGENT`, `AGENT`
- **Server / config / PTY variables** (avoid inheriting a parent OpenCode daemon password, client tag, custom config override, or PTY socket):
  `OPENCODE_PASSWORD`, `OPENCODE_SERVER_PASSWORD`, `OPENCODE_CONFIG`, `OPENCODE_CONFIG_CONTENT`, `OPENCODE_CLI_CONFIG_CONTENT`, `OPENCODE_CONFIG_DIR`, `OPENCODE_CONFIG_PROJECT_DISABLE`, `OPENCODE_DISABLE_PROJECT_CONFIG`, `OPENCODE_DISABLE_CLAUDE_CODE`, `OPENCODE_DISABLE_CLAUDE_CODE_PROMPT`, `OPENCODE_DISABLE_CLAUDE_CODE_SKILLS`, `OPENCODE_CLIENT`, `OPENCODE_ROUTE`, `OPENCODE_FLAGS`, `OPENCODE_PTY_BIN`, `OPENCODE_PTY_HANDOFF`, `OPENCODE_PTY_SOCKET_DIR`, `OPENCODE_DB`

(Note: if `opencodeRun()` itself intentionally passes `OPENCODE_CONFIG_CONTENT` or `OPENCODE_DISABLE_CLAUDE_CODE` to the child `opencode` process, set those *after* calling `cliEnv()`.)

### 2.3 Personal, Uncommitted Project-Notes File

Verified in `https://opencode.ai/docs/rules/`, `packages/core/src/instruction-discovery.ts`, `packages/core/src/config/plugin/instruction.ts`, and `packages/core/src/session/cwd-instructions.ts`:

- OpenCode **does not have** a personal, uncommitted project-notes file (no `AGENTS.local.md`, no `CLAUDE.local.md`).
- `InstructionDiscovery.filenames` (`packages/core/src/instruction-discovery.ts`) searches strictly for `["AGENTS.md", "CLAUDE.md"]` per directory (picking `AGENTS.md` first, falling back to `CLAUDE.md` only if `AGENTS.md` is absent in that directory), plus global `~/.config/opencode/AGENTS.md` (with `~/.claude/CLAUDE.md` fallback) and explicit `instructions` paths/globs/URLs configured in `opencode.json(c)`.
- OpenCode V2 does have an experimental `ConfigDiscovery.overlay` (`~/.config/opencode/project/<project-id>/`) gated behind the `project_overlay` flag, which loads config/agents/commands — **not** `AGENTS.md` (`ConfigInstructionPlugin` uses `InstructionDiscovery`, not `config.entries()` directories).
- Consequently, Floorplan should treat OpenCode like Codex (`build.mjs` / `SKILL.md` step 5 & step 8): **do not** add a block to `AGENTS.md` (which is team-shared and committed) or `CLAUDE.local.md` (which OpenCode ignores).

---

## 3. Headless CLI Engine (`serve.mjs`)

### 3.1 Non-Interactive CLI Invocation

Verified via `opencode run --help`, `packages/cli/src/commands/handlers/run.ts`, and `packages/cli/src/run/run.ts`:

```bash
opencode run --standalone --format json --archived [--agent <id>] [--model <provider/model>]
```

Key behaviors verified in `packages/cli/src/run/run.ts`:
- **Prompt via stdin:** When no positional `<message...>` argument is given and `process.stdin.isTTY` is false, `run.ts` reads the entire prompt from `stdin` via `readStdin(signal)`. This matches `claude -p` and `codex exec -` where `serve.mjs` calls `child.stdin.end(run.input)`.
- **Why `--standalone` is critical:** Without `--standalone`, `opencode run` attaches to an already-running shared background `opencode` server if one is up (`ServerConnection.resolve({ autostart: false })` in `packages/cli/src/commands/handlers/run.ts`). A shared server runs in its own daemon environment and **ignores** environment variables (such as `OPENCODE_CONFIG_CONTENT`) passed to the `opencode run` child process. Passing `--standalone` forces a private stdio server (`opencode serve --stdio --port 0`) that inherits the child's environment and shuts down on stdin EOF / process termination.
- **No `--continue` or `--worktree`:** Only `--session <id>` is needed for follow-ups (see §3.7).
- **Model format:** `--model provider/model` (or `provider/model#variant`).

### 3.2 Binary Discovery Paths (Linux / macOS / Windows)

Verified in `https://opencode.ai/docs/`, `install`, `packages/cli/bin/opencode.cjs`, and `packages/cli/src/services/updater.ts`:

| Platform | Discovery Locations |
|---|---|
| **All** | `--opencode <path>` / `FLOORPLAN_OPENCODE`, `OPENCODE_BIN_PATH`, `which('opencode')` / `where opencode` (covers Homebrew `/opt/homebrew/bin/opencode` & `/usr/local/bin/opencode`, Linux distro packages `/usr/bin/opencode`, `mise`, `paru`, global npm/pnpm/bun/yarn/vp bins, WinGet `Anomaly.OpenCode`) |
| **Linux / macOS** | `path.join(HOME, '.opencode', 'bin', 'opencode')` (official `curl -fsSL https://opencode.ai/v2/install \| bash` install dir: `INSTALL_DIR=$HOME/.opencode/bin`) |
| **Windows** | `path.join(HOME, '.opencode', 'bin', 'opencode.exe')`, `path.join(process.env.APPDATA \|\| '', 'npm', 'opencode.cmd')` (resolving npm package `@opencode/cli` or platform binary `@opencode/cli-windows-<arch>/bin/opencode.exe`; V1 used `opencode-ai`) |

Note on `resolveCli` in `serve.mjs`: `@opencode/cli/bin/opencode.cjs` is a CommonJS Node wrapper that spawns the native platform binary (`@opencode/cli-<os>-<arch>/bin/opencode[.exe]`) and forwards `SIGINT`/`SIGTERM`/`SIGHUP`, so passing `['@opencode', 'cli', 'bin', 'opencode.cjs']` (and falling back to the platform exe if needed) works cleanly on Windows npm installs.

### 3.3 `--version` Output Format

Verified by running `opencode --version` locally and inspecting `packages/cli/src/index.ts` and `packages/cli/src/version.ts`:

```text
opencode v2.5.1
```

- Format is `<OPENCODE_CLI_NAME || "opencode"> <OPENCODE_VERSION>` (or `opencode local` for local dev builds).
- In `scripts/lib/agent.mjs`, `cliLabel(engine, version)` matches `/^([A-Za-z][\w.-]{0,40})\s+v?\d/.exec(v)?.[1]`, which extracts `"opencode"`. `cliLabel()` currently only checks `/codex/i` vs `/claude/i` and defaults `CLI_NAMES[engine]` to `'the Claude Code CLI'`, so `agent.mjs` will need `opencode: 'OpenCode'` in `CLI_NAMES` and an `engine === 'opencode'` check in `cliLabel()`'s regex.

### 3.4 CLI-Enforced Read-Only Mode & Bash Scoping for `node floorplan/query.mjs`

Verified in `opencode debug agents`, `packages/core/src/plugin/plan.ts`, `packages/core/src/config.ts`, `packages/core/src/config/plugin/agent.ts`, `packages/core/src/shell/permissions.ts`, and `packages/core/src/shell/parse.ts`:

1. **Built-in `--agent plan` is NOT read-only:**
   - `PlanPlugin` (`packages/core/src/plugin/plan.ts`) appends `{ action: "edit", resource: "*", effect: "deny" }` and `{ action: "edit", resource: "~/.opencode/plan/*", effect: "allow" }`, but leaves `shell: *`, `webfetch`, `websearch`, `subagent`, `skill`, and MCP tools **allowed** (inherited from the base policy `{ action: "*", resource: "*", effect: "allow" }`).
   - Built-in `explore` has `mode: "subagent"` and *also* allows `shell: *`.
   - Therefore, `--agent plan` fails Floorplan's `docs/development.md` requirement (*"An engine must be read-only in a way its CLI enforces, not only because the prompt asks"*).

2. **How to enforce read-only at the CLI level via `--standalone` + `OPENCODE_CONFIG_CONTENT`:**
   - `Config.load` (`packages/core/src/config.ts`) parses `OPENCODE_CONFIG_CONTENT` into `above = [...content, ...managedSettings]`, which sits **higher** in precedence than global `~/.config/opencode/opencode.json(c)`, `OPENCODE_CONFIG`, project `opencode.json(c)`, `.opencode/`, and `project_overlay` (only MDM/system `managedSettings` sits above it).
   - `ConfigAgentPlugin` (`packages/core/src/config/plugin/agent.ts`) loads documents in `configs` order and appends `permissions` rules where **the last matching rule wins** (`PermissionPolicy.evaluate`).
   - Defining a dedicated agent in `OPENCODE_CONFIG_CONTENT` (and passing `--agent floorplan_ask`) with ordered `permissions`:
     ```json
     {
       "agents": {
         "floorplan_ask": {
           "mode": "primary",
           "permissions": [
             { "action": "*", "resource": "*", "effect": "deny" },
             { "action": "read", "resource": "*", "effect": "allow" },
             { "action": "read", "resource": "floorplan/index.html", "effect": "deny" },
             { "action": "read", "resource": "floorplan/serve.mjs", "effect": "deny" },
             { "action": "read", "resource": "floorplan/page-safety.mjs", "effect": "deny" },
             { "action": "read", "resource": "floorplan/.cache/**", "effect": "deny" },
             { "action": "grep", "resource": "*", "effect": "allow" },
             { "action": "glob", "resource": "*", "effect": "allow" },
             { "action": "shell", "resource": "node floorplan/query.mjs *", "effect": "allow" }
           ]
         }
       }
     }
     ```
     (Check exact `read` path normalization in `packages/core/src/tool/plugin/read.ts` before relying on relative deny paths; `Permission` checks location-relative internal paths and absolute external paths).
   - **Important `shell` scanner behavior (`ShellPermissions` + `ShellParse`):**
     - `ShellPermissions.requests` (`packages/core/src/shell/permissions.ts`) parses shell commands via `ShellParse.scan`. Because a `shell` deny rule (`*`) is active on `floorplan_ask`, any unparseable/dynamic shell command (`eval`, complex unsupported syntax) fails immediately with `ShellPermissions.UnverifiableError` instead of prompting or running.
     - Compound commands (`cmd1 && cmd2`) produce separate `shell` permission checks per subcommand, so chaining disallowed commands is blocked.
     - Caveat: Any organization/admin `managedPolicies` or user `policies` (`tool.use`) can still tighten (deny) further, and **never** widen permissions beyond the agent's `permissions` (`https://opencode.ai/docs/policies/`).
   - **Non-interactive `ask` behavior:** Notice `runNonInteractivePrompt` (`packages/cli/src/run/noninteractive.ts`) auto-rejects any `permission.asked` event unless `--auto` is passed. Floorplan should **not** pass `--auto` (so `.env` reads, which are `ask` in the base policy, are auto-rejected rather than auto-approved!).

### 3.5 MCP / Plugin / Skill Suppression

Verified in `packages/core/src/config.ts`, `packages/core/src/managed-policy.ts`, and `packages/core/src/config/plugin/policy.ts`:

- **No CLI flags exist** to disable MCP servers or plugins (no `--no-mcp`, `--strict-mcp-config`, or `--no-plugins`).
- **Suppression mechanisms available via environment + `--standalone`:**
  1. **Suppress MCP tool calls on the agent:** Setting `{ "action": "*", "resource": "*", "effect": "deny" }` first in `agents.floorplan_ask.permissions` blocks calling every MCP tool (`<server>_<tool>`), `opencode_list_mcp_resources`, `opencode_read_mcp_resource`, `execute` (Code Mode), `skill`, `subagent`, `webfetch`, `websearch`, `edit`, `write`, `patch`, `question`, etc.
  2. **Suppress MCP server connections, skills, and plugins at config policy level:** Include in `OPENCODE_CONFIG_CONTENT`:
     ```json
     "policies": [
       { "action": "mcp.use", "resource": "*", "effect": "deny" },
       { "action": "skill.use", "resource": "*", "effect": "deny" },
       { "action": "plugin.use", "resource": "*", "effect": "deny" },
       { "action": "websearch.use", "resource": "*", "effect": "deny" }
     ]
     ```
     **Precedence caveat verified in `ManagedPolicy.statements` (`packages/core/src/managed-policy.ts`):** `statements()` calls `.toReversed()` on `configs` (`[...below, ...overlay, ...above]`) and then `findLast()`. Therefore, `policies` in `OPENCODE_CONFIG_CONTENT` (`above`) are evaluated **before** `policies` in user/project configs (`below`), meaning if a user explicitly wrote an `allow` statement in `policies` (rare, e.g. `{ action: "mcp.use", resource: "github", effect: "allow" }`), that user policy would re-allow that specific server in `ConfigPolicyPlugin`. However, the agent's `{ action: "*", resource: "*", effect: "deny" }` permission rule (`above`) would still block calling its tools.
  3. **Optional env flags:** `OPENCODE_DISABLE_CLAUDE_CODE_SKILLS=1` (or `OPENCODE_DISABLE_CLAUDE_CODE=1`) stops loading `~/.claude/skills` and `.claude/skills`. Avoid `OPENCODE_DISABLE_PROJECT_CONFIG=1` if you want project `AGENTS.md` preserved, unless `floorplan_ask` explicitly prefers no project instructions.

### 3.6 Structured JSON Schema Output Enforcement

Verified in `packages/cli/src/commands/commands.ts`, `packages/cli/src/run/run.ts`, `packages/cli/src/run/noninteractive.ts`, and `packages/core/src/session/generate.ts`:

- **`opencode run` has NO JSON Schema output enforcement.** There is no `--json-schema`, `--output-schema`, or `--schema` CLI flag (`--format` accepts only `default` or `json`, where `json` selects JSONL event streaming).
- Internally, OpenCode Core (`SessionGenerate.generate` and Code Mode `agent()`/`llm()`) supports a `schema` via a forced `respond` tool, and upstream issue `anomalyco/opencode#9320` tracks adding schema output support to `opencode run`, but it is **absent in v2.5.1**.
- **Consequence for Floorplan:** OpenCode **must** set `structured: false` in `serve.mjs` `ENGINES` (does **not** qualify for Blueprint **Change**), and Ask / Flow responses must rely on the prompt instructions asking for JSON + `parseAnswer()` extraction in `serve.mjs`.
- Note also how system prompt / instructions are passed: `opencode run` has **no** `--append-system-prompt` flag; instructions (`mode.instructions`) must be prepended to the stdin prompt (like `codexRun` does in `serve.mjs`) or placed in `agents.floorplan_ask.system` inside `OPENCODE_CONFIG_CONTENT` (noting `agents.<id>.system` replaces the provider's base system prompt when non-empty, whereas `AGENTS.md`/environment context are still appended — so prepending `mode.instructions` to stdin like `codexRun` preserves OpenCode's default coding/tool system prompt).

### 3.7 Streaming JSON Event Schema (`--format json`)

Verified directly in `packages/cli/src/run/noninteractive.ts` lines 363–600 (`renderer()` and `reportRunError()`):

Every line emitted to `stdout` is a JSON object with base fields `{ type, timestamp, sessionID, ... }`:

| `ev.type` | Payload shape & notes |
|---|---|
| `step_start` | `{ type: "step_start", timestamp, sessionID, part: { id, sessionID, messageID, type: "step-start", snapshot? } }` |
| `text` | `{ type: "text", timestamp, sessionID, part: { id, sessionID, messageID, type: "text", text, time: { start, end } } }` — emitted on `session.text.ended` (and on final `reconcile` if missed); multiple `text` events can occur across tool-calling steps, so the final answer is the last non-empty `text` (or concatenated per final assistant message). |
| `reasoning` | Only when `--thinking` is passed: `{ type: "reasoning", timestamp, sessionID, part: { id, sessionID, messageID, type: "reasoning", text, metadata?, time: { start, end } } }` |
| `tool_use` | Emitted on `session.tool.success` / `session.tool.failed` / `reconcile` (**on completion, not start**): `{ type: "tool_use", timestamp, sessionID, part: { partID, sessionID, messageID, type: "tool", id, tool, state: { status: "completed" \| "error", input, output?, error?, title?, metadata, time: { start, end } } } }`. Tool names are lowercase (`read`, `grep`, `glob`, `shell`, `edit`, `write`, `patch`, `webfetch`, `websearch`, `skill`, `subagent`, `execute`). For `read`, `input` uses `path` (not `file_path`); for `shell`, `input` uses `command`. |
| `step_finish` | `{ type: "step_finish", timestamp, sessionID, part: { id, sessionID, messageID, type: "step-finish", reason, snapshot?, cost, tokens } }` |
| `retry` | `{ type: "retry", timestamp, sessionID, messageID, attempt, nextRetryAt, error }` — emitted when OpenCode schedules an automatic retry (note: rate-limit retries with long `Retry-After` headers can pause here for extended periods before failing). |
| `background_wait` | `{ type: "background_wait", timestamp, sessionID, jobs: [{ id, kind, title }] }` |
| `error` | `{ type: "error", timestamp, sessionID, error: { type, message } }` — emitted on terminal run error or `reportRunError` (process exits with code `1`). |

**Important differences from Claude Code / Codex in `serve.mjs`:**
- OpenCode has **no final `result` or `turn.completed` summary event**. A successful run simply finishes emitting `step_finish` (with `part.reason` e.g. `"stop"`) and closes `stdout` / exits `0`. Thus `serve.mjs` must resolve the accumulated `last` text when the child exits with `code === 0` (and no `error` event was received), rather than inside `onEvent()`! (Note `runAgent()` in `serve.mjs` lines 417–420 currently calls `out.fail(...)` unconditionally on `close` because Claude/Codex call `out.answer(...)` before `close`; for OpenCode, `close` with `code === 0` after receiving `step_finish`/text would either resolve via an `onClose(code, out)` hook or `step_finish` with `reason !== 'tool-calls'`, though resolving on `close(0)` is safer since `reconcile` runs right before exit).
- `tool_use` arrives on **tool completion**, so SSE progress updates show after each tool call completes rather than before; and `describeTool` / `describeCommand` will need lowercase tool-name mappings (`read` with `input.path`, `grep` with `input.pattern`, `glob` with `input.pattern`, `shell` with `input.command`).

### 3.8 Ephemeral Follow-Up Sessions

Verified in `opencode run --help`, `packages/cli/src/run/run.ts`, and `packages/cli/test/run/archived.test.ts`:

- **No `--ephemeral` or `--no-save` flag:** Every `opencode run` persists a session in `~/.local/share/opencode/opencode.db` (SQLite).
- **`--archived` flag:** `opencode run --archived` marks the newly created session `archived: true` **before** admitting the first prompt (`packages/cli/src/run/run.ts` lines 127–130), keeping it out of `opencode session list` and user inboxes.
- **Follow-ups:** Passing `--session <sessionID>` (using `ev.sessionID` captured from the first run) resumes that archived session with full server-side history, and `--archived` is a no-op on resume (`!target.resume`), leaving the session archived. (Note: OpenCode's `HomeMemoryPlugin` skips maintenance sessions by metadata, though normal archived sessions may still be eligible for background memory maintenance if enabled; if zero SQLite footprint is desired, `opencode session delete <id>` exists, or `OPENCODE_DB=/tmp/...` could isolate DB state, though `--archived` + `--session` is the documented CI/scripted pattern.)

### 3.9 Auth and Rate-Limit Error Strings

Verified in `packages/core/src/session/to-session-error.ts` and `packages/core/src/session/runner/model.ts`:

In `--format json`, terminal errors emit `{ type: "error", error: { type, message } }` where `error.type` is structured:

- **Auth / missing provider / missing model errors:**
  - `error.type === "provider.auth"` (HTTP 401/403 from provider)
  - `error.type === "provider.go-access"` (403 OpenCode Go lapsed/paused)
  - `ModelNotSelectedError`: `"No model is available for session <id>"`
  - `ModelUnavailableError`: `"Model unavailable: <provider>/<model>"`
- **Rate-limit / quota errors:**
  - `error.type === "provider.rate-limit"` (HTTP 429)
  - `error.type === "provider.quota"`
  - `error.type === "provider.free-limit"`: `"Free usage limit reached. Connect a provider or subscribe to OpenCode Go to keep going, or switch models."`
  - `error.type === "provider.go-limit"`: `"OpenCode Go ... usage limit reached. ..."`
  - `error.type === "provider.chatgpt-limit"`: `"ChatGPT usage limit reached. ..."`
  - `error.type === "provider.chatgpt-workspace-limit"`: `"You've reached the usage limit your ChatGPT workspace admin set for you. ..."`

**Gap in `serve.mjs` `failCode(msg)`:** `failCode` currently matches only message regexes (`/not logged in|...|authenticat|unauthori[sz]ed|\b401\b/i` and `/usage limit|rate limit|too many requests|\b429\b/i`). When `opencode` emits `"No model is available for session ..."` or `error.type: "provider.auth"` / `"provider.rate-limit"` (hyphenated) / `"provider.quota"`, `failCode` should also inspect `ev.error?.type` (or match `"No model is available"` / `"provider.auth"` / `"provider.rate-limit"` / `"provider.quota"`).

---

## 4. Subagent / Parallel Workflow (`SKILL.md` Step 6)

Verified in `https://opencode.ai/docs/agents/`, `https://opencode.ai/docs/tools/`, `packages/core/src/tool/plugin/subagent.ts`, and `opencode debug agents`:

- OpenCode's built-in `subagent` tool spawns child sessions in the background and returns `{ sessionID, status: "running" }` immediately. The parent can launch multiple `subagent` calls in parallel in a single turn and receives `<background-result kind="subagent">` notifications as each child finishes/goes idle (and can also end its turn without polling and wake automatically on completion).
- Built-in subagent profiles (`mode: "subagent"`):
  - **`general`**: Broad tool access (including `edit`, `write`, `read`, `grep`, `glob`, `shell`); denies `question` and nested `subagent`.
  - **`explore`**: Read-only search (`edit` denied); unsuitable for editing `floorplan/descriptions/<key>.json`.
- **Conclusion for `SKILL.md` step 6:** OpenCode supports parallel worksheet descriptions natively via the `subagent` tool using **`agent: "general"`** (explicitly avoiding `explore`, which cannot write `descriptions/<key>.json`). (If Code Mode's `execute` tool is enabled, `agent(..., { agent: "general" })` in JS also works, though standard `subagent` tool calls require no special guidance.)
