# Research Report: GitHub Copilot CLI and Skill Ecosystem Capabilities for Floorplan

**Date:** 2026-12-16  
**Status:** Completed  
**Ticket:** Wayfinder Map [#15](https://github.com/cachemoney/agent-workspace/issues/15) — Research Ticket [#19](https://github.com/cachemoney/agent-workspace/issues/19) ("Research GitHub Copilot CLI and skill ecosystem capabilities for Floorplan")  
**Scope:** Standalone GitHub Copilot CLI (`copilot` / `@github/copilot`, excluding deprecated `gh copilot`) plus Copilot repository skill & plugin discovery (`.github/skills/`, Copilot CLI plugins/marketplaces, VS Code Copilot).  
**Verification Note:** `copilot` is not installed locally in this environment. Every claim below is verified from official GitHub Docs (`docs.github.com`), Visual Studio Code Docs (`code.visualstudio.com`), official `github/copilot-cli` / `microsoft/copilot-sdk` / `github/awesome-copilot` repositories and issues, and npm registry metadata for `@github/copilot`. Unverified or absent features are explicitly marked.

---

## Executive Summary & Floorplan Parity Matrix

| Integration Surface | Capability / Finding | Floorplan Impact & Verdict |
| :--- | :--- | :--- |
| **1. Skill Discovery** | Project: `.github/skills/`, `.agents/skills/`, `.claude/skills/`, parent `.github/skills/`. Personal: `~/.copilot/skills/`, `~/.agents/skills/`. VS Code Copilot uses `.github/skills/` & `~/.copilot/skills/` (`chat.agentSkillsLocations` is deprecated). | **Zero-symlink support** if distributed via `.agents/skills/`, `.github/skills/`, or `.claude/skills/`. Symlinked skills now work (`github/copilot-cli#1021`). |
| **1. Plugin & Marketplace** | Supports **Agent Plugins 1.0/1.1.0** (root `plugin.json` with `$schema`, fixed `skills/` + `mcp.json`, `com.github.copilot/` for Copilot extras) and **Legacy** (`plugin.json` / `.github/plugin/plugin.json` / `.claude-plugin/plugin.json`). Marketplaces: `marketplace.json`, `.plugin/marketplace.json`, `.github/plugin/marketplace.json`, `.claude-plugin/marketplace.json`. | Floorplan's existing `.claude-plugin/marketplace.json` and `.claude-plugin/plugin.json` are already recognized as legacy fallback locations; adding `.github/plugin/marketplace.json` (or Agent Plugins 1.0 `plugin.json`) gives first-class Copilot discovery with zero hooks/deps. |
| **1. `SKILL.md` Portability** | Supports `name`, `description`, `argument-hint`, `allowed-tools` (auto-approves while active, **not** a whitelist), `user-invocable`, `disable-model-invocation`. **No** `!` inline command preprocessing, **no** `$ARGUMENTS` substitution, **no** `${CLAUDE_SKILL_DIR}` expansion. | Floorplan's `!` status line and `${CLAUDE_SKILL_DIR}` paths fall back to the existing `SKILL.md` "unfilled" instructions (extend wording beyond "In Codex" to include Copilot). |
| **2. Session Detection** | Shell commands, hooks, and LSP servers receive `COPILOT_CLI=1` (`github/copilot-cli#2107`; not set for stdio MCP servers, undocumented in `docs.github.com`). | `agent.mjs` `DETECT` can reliably add `copilot: (env) => env.COPILOT_CLI === '1'`. |
| **2. Nested-Session Env** | No nested-session blocker env var documented for `copilot -p` inside Copilot CLI. | Scrub `COPILOT_CLI`, `COPILOT_ALLOW_ALL`, `COPILOT_ASSISTED_APPROVAL`, `COPILOT_PLAN_THEN_AUTOPILOT` in `cliEnv()` for safety; preserve auth/config vars (`COPILOT_GITHUB_TOKEN`, `COPILOT_HOME`, `COPILOT_CACHE_HOME`, etc.). |
| **2. Personal Project Notes** | **None.** Copilot CLI has no personal, uncommitted repo-scoped instructions file (does not read `CLAUDE.local.md`; `.github/copilot/settings.local.json` is JSON settings only). | Like Codex, Floorplan **must skip** writing `CLAUDE.local.md` (and must not touch shared `.github/copilot-instructions.md` or `AGENTS.md`) when `agent === 'copilot'`. |
| **3. Headless Invocation** | `copilot -p "<prompt>"` or piped `stdin` without `-p` (**note:** piped `stdin` is ignored if `-p` is passed). | `serve.mjs` must pass prompt via `stdin` **without** `-p` (avoiding OS argv limits) or pass short prompts via `-p`. |
| **3. Binary & `--version`** | Native (`~/.local/bin/copilot`, Homebrew), WinGet (`%LOCALAPPDATA%\Microsoft\WinGet\Links\copilot.exe`), npm `@github/copilot` (`npm-loader.js`). `--version` prints `GitHub Copilot CLI X.Y.Z.` (2 lines) and extracts ~328 MB to cache on cold `HOME` (`#5685`). | `resolveCli` needs `['@github', 'copilot', 'npm-loader.js']` + WinGet path. `cliLabel()` regex misses multi-word `GitHub Copilot CLI ...` and falls back to `CLI_NAMES.copilot`. |
| **3. Read-Only Enforcement** | `--available-tools=view,grep,glob,bash` + `--deny-tool=write` + `--deny-tool=url`. **Caveats:** no `--sandbox read-only` mode; read-only shell commands like `cat`/`ls` auto-approve; multi-token `shell(node floorplan/query.mjs:*)` prefix matching is **unverified** in docs. | **Partial / weaker** than Claude Code & Codex. Needs explicit caveats in docs if `bash` is enabled for `query.mjs`. |
| **3. MCP Suppression** | `--disable-builtin-mcps` disables built-in MCPs (`github-mcp-server`, `WorkIQ`, `browser-use`; not `computer-use`). **No single flag** disables all user MCPs (`~/.copilot/mcp-config.json`) (`#5336`). | Must either enumerate via `copilot mcp list --json` + `--disable-mcp-server=<name>` or omit MCP tools via `--available-tools` (note: servers may still spawn). |
| **3. Structured Output** | **No** `--json-schema` or `--output-schema` flag. `--output-format json` only controls JSONL event streaming. | **Ineligible for `structured: true` and Blueprint Change** (`ENGINES.copilot.structured = false`). Ask/Flow must rely on `parseAnswer()` fallback. |
| **3. JSONL Event Stream** | `--output-format json` emits `SessionEvent` JSONL (`tool.execution_start`, `assistant.message`, `assistant.message_delta`, `session.error`) plus flat terminal `result` (`sessionId`, `exitCode`, `usage`). | Maps cleanly to `serve.mjs` SSE `progress` (`tool.execution_start`) and `answer` (`assistant.message` + `result`). |
| **3. Ephemeral Sessions** | **No** `--ephemeral` / `--no-session` flag. Every `-p` run writes to `~/.copilot/session-state/`. `--sync-session=off` prevents cloud sync; `--no-custom-instructions` skips repo instruction bloat. | Follow-ups can use `--resume=<sessionId>` (watch `#5692` UUID redaction bug in 1.0.121) or prompt-carried history, but sessions remain in local CLI history. |
| **3. Auth / Rate-Limit Errors** | Auth: `Error: Authentication failed`, `401`, `/login`, `session.error` (`errorType: "authentication"`). Rate limit: `"rate limit"`, `429`, `session.error` (`errorType: "rate_limit"` / `"quota"`). | Matches `serve.mjs`'s existing `failCode()` regexes (`not_logged_in`, `rate_limited`); add `quota` check if surfacing `session.error`. |
| **4. Parallel Subagents** | Built-in `task` tool + `/fleet` / `--fleet` orchestrator. Plan-based concurrency limits (`2` Free, `4` Pro/Pro+, `8` Max, `16` Business, `32` Enterprise/usage-based). | `SKILL.md` step 6 parallel worksheet splitting works, subject to plan concurrency caps (e.g. 4 on Pro/Pro+). |

---

## Surface 1: Packaging, Skill Discovery, and `SKILL.md` Portability

### 1.1 Skill Discovery Paths and Precedence

In **GitHub Copilot CLI**, skills are discovered in strict priority order (first-found wins, deduplicated by frontmatter `name`):

1. **Project:** `<cwd>/.github/skills/<name>/SKILL.md`
2. **Project:** `<cwd>/.agents/skills/<name>/SKILL.md`
3. **Project:** `<cwd>/.claude/skills/<name>/SKILL.md`
4. **Inherited (monorepo):** parent directories' `.github/skills/` up to the Git root
5. **Personal (Copilot):** `~/.copilot/skills/<name>/SKILL.md`
6. **Personal (Agents):** `~/.agents/skills/<name>/SKILL.md`
7. **Plugins:** `<plugin>/skills/<name>/SKILL.md` from installed/enabled plugins
8. **Custom:** directories in `COPILOT_SKILLS_DIRS` (comma-separated env var) and `skillDirectories` in `~/.copilot/settings.json`
9. **Added roots:** `.github/skills/`, `.agents/skills/`, and `.claude/skills/` under `--add-dir <path>` / `/add-dir`
10. **Built-in & Remote:** CLI built-in skills, then org/enterprise remote skills

*(Sources: [GitHub Copilot CLI command reference — Skill locations](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#skill-locations), [GitHub Copilot CLI plugin reference — Loading order and precedence](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference#loading-order-and-precedence))*

- **Removed legacy path:** Copilot CLI v1.0.36 stopped loading personal skills from `~/.claude/skills/` ([changelog 1.0.36](https://github.com/github/copilot-cli/blob/main/changelog.md)).
- **Symlink behavior:** Directory symlinks for skills are supported (`github/copilot-cli#1021`, closed completed: *"We now handle symlinked skills"*). However, `github/copilot-cli#1090` notes that when skills are symlinked across harnesses, relative script paths inside `SKILL.md` can confuse the agent if they aren't clearly anchored to the skill folder.
- **VS Code Copilot differences:** VS Code's Copilot harness documents `.github/skills/` (project) and `~/.copilot/skills/` (personal) as primary; the deprecated `Local` chat harness also reads `.claude/skills/`, `.agents/skills/`, `~/.claude/skills/`, `~/.agents/skills/`, and the deprecated `chat.agentSkillsLocations` setting (editor-only, not inherited by Copilot CLI). ([VS Code Agent Skills reference](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference#skill-locations))

### 1.2 Plugin and Marketplace Manifests

Copilot CLI supports **two plugin formats** and a shared `marketplace.json` catalog format:

#### Marketplace discovery & schema (`marketplace.json`)
- **Locations checked (in order):** `marketplace.json`, `.plugin/marketplace.json`, `.github/plugin/marketplace.json`, `.claude-plugin/marketplace.json`. Official GitHub docs recommend `.github/plugin/marketplace.json` (used by [`github/awesome-copilot`](https://github.com/github/awesome-copilot/blob/main/.github/plugin/marketplace.json)).
- **Built-in default:** `awesome-copilot` is pre-registered in Copilot CLI and VS Code (`copilot-plugins` was retired as a built-in default and requires manual `copilot plugin marketplace add github/copilot-plugins`).
- **Schema:**
  - Top-level: `name` (required, kebab-case, max 64 chars; dots allowed for Agent Plugins 1.0), `owner` (required: `{ name, email? }`), `plugins` (required array), `metadata` (optional: `{ description?, version?, pluginRoot? }`).
  - Plugin entry: `name`, `source` (relative path string like `"./"` or `"./plugins/foo"`, or object `{ source: "github", repo, ref?, sha?, path? }`), plus optional `description`, `version`, `author`, `homepage`, `repository`, `license`, `keywords`, `category`, `tags`, `commands`, `agents`, `skills`, `hooks`, `mcpServers`, `lspServers`, `strict`.
- **Floorplan compatibility:** Floorplan's existing `.claude-plugin/marketplace.json` (`plugins[0].source: "./"`) is already in Copilot CLI's #4 fallback path, though it lacks `owner.email` (optional) and uses `.claude-plugin/`. Adding `.github/plugin/marketplace.json` gives canonical Copilot discovery.

*(Sources: [GitHub Copilot CLI plugin reference — `marketplace.json` & File locations](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference#marketplacejson), [Creating and sharing a plugin marketplace on GitHub](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/create-and-share-plugin-marketplaces))*

#### Plugin formats (`plugin.json`)
1. **Agent Plugins 1.0 / 1.1.0 (recommended for new plugins by GitHub & VS Code):**
   - Manifest **must** be at the repo/plugin root (`plugin.json`) and declare `"$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"` (or `1.1.0`). Takes precedence over `.plugin/plugin.json` and `.claude-plugin/plugin.json`.
   - **Closed top-level schema:** `$schema`, `name` (required, 1–64 chars, `[a-z0-9.-]`), `version`, `description`, `author`, `homepage`, `repository`, `license`, `keywords`, `extensions` (reverse-domain keyed). Unknown fields are reported and ignored; component path fields (`skills`, `agents`, `hooks`, `mcpServers`) are **not** allowed.
   - **Fixed component paths:** Portable skills live in `skills/<name>/SKILL.md` (matches Floorplan's `skills/floorplan/SKILL.md` layout!) and MCP servers in root `mcp.json`. Copilot-specific extras go in `com.github.copilot/` (`agents/`, `commands/`, `rules/`, `hooks/hooks.json`, `lsp.json`).
2. **Legacy Copilot plugin format:**
   - Checked in order: `.plugin/plugin.json`, `plugin.json`, `.github/plugin/plugin.json`, `.claude-plugin/plugin.json`.
   - Required: `name`. Optional metadata: `description`, `version`, `author`, `homepage`, `repository`, `license`, `keywords`, `category`, `tags`. Optional component path fields: `agents`, `skills` (defaults to `skills/`), `commands`, `hooks`, `extensions`, `mcpServers`, `lspServers`.
   - **Floorplan note:** Floorplan's `.claude-plugin/plugin.json` is already discovered by Copilot CLI's legacy fallback, and `skills/` is the default skills directory. Note that `tests/supply-chain.test.mjs` asserts exact keys and file lists (`.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, no hooks/MCP/LSP), so adding `.github/plugin/marketplace.json` or a root `plugin.json` requires updating `tests/supply-chain.test.mjs` and `docs/is-it-safe.md` together.

*(Sources: [GitHub Copilot CLI plugin reference — `plugin.json`](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference#pluginjson), [Plugin and marketplace reference](https://docs.github.com/en/copilot/reference/plugin-and-marketplace-reference), [VS Code Agent plugin authoring reference](https://code.visualstudio.com/docs/agents/reference/agent-plugin-reference))*

### 1.3 `SKILL.md` Frontmatter & Feature Compatibility

| Feature | Copilot CLI | VS Code Copilot | Floorplan Compatibility |
| :--- | :--- | :--- | :--- |
| `name` | Required, max 64 chars (allows dots/colons/spaces in CLI, **but** must be `[a-z0-9-]` matching dir name for VS Code & spec) | Required, `[a-z0-9-]` only, must match parent folder | `name: floorplan` is 100% compatible. |
| `description` | Required, max 1024 chars | Required, max 1024 chars | Floorplan's description is <1024 chars (double-check UTF-16 length stays <= 1024). |
| `argument-hint` | Supported (shown in skill picker) | Supported (shown in `/` chat input) | Compatible (`"[path-to-codebase-root] [--refresh]"`). |
| `allowed-tools` | Space/comma-separated string or YAML array; auto-approves listed tools while skill is active. **Does NOT restrict other tools** if existing approvals allow them. | **Not documented** in VS Code `agent-skills-reference` (ignored/tolerated). | Safe to keep for Claude Code; Copilot CLI auto-approves listed `Bash(...)` patterns during skill use, though `allowed-tools` is not a security boundary in Copilot CLI. |
| `user-invocable` / `disable-model-invocation` | Supported (`boolean`, defaults `true` / `false`) | Supported (`boolean`, defaults `true` / `false`) | Available if needed. |
| `context: fork` | Not documented in Copilot CLI reference | Supported in VS Code (`fork` runs in subagent) | N/A for Floorplan. |
| `!` inline command preprocessing | **Not supported** (`!` is an interactive prompt-box shell shortcut only) | **Not supported** | Line 25 (`` !`node ${CLAUDE_SKILL_DIR}/scripts/status.mjs || true` ``) arrives literally to the model. |
| `$ARGUMENTS` | **Not supported / not substituted** | **Not supported / not substituted** | Model sees literal `$ARGUMENTS`; additionally `github/copilot-cli#4548` reports CLI-style flags after `/skill-name` can be dropped before reaching the model, and `#2040` reports `/skill-name` isn't expanded in `-p` mode. |
| `${CLAUDE_SKILL_DIR}` | **Not supported / not expanded** in `SKILL.md` (`PLUGIN_ROOT` / `CLAUDE_PLUGIN_ROOT` only expand in plugin `mcpServers` and `hooks`) | **Not supported**; VS Code docs advise relative Markdown/`#file:` paths from `SKILL.md` | Floorplan's existing line 28 fallback note (explaining what `${CLAUDE_SKILL_DIR}` means when unfilled) works for Copilot too—expand its label from `**In Codex**` to cover Copilot. |

*(Sources: [Copilot CLI command reference — Skills reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#skills-reference), [Adding agent skills for GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills), [VS Code Agent Skills reference](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference), [Copilot SDK streaming events — `skill.invoked`](https://github.com/microsoft/copilot-sdk/blob/main/docs/features/streaming-events.md#skillinvoked), [github/copilot-cli#4548](https://github.com/github/copilot-cli/issues/4548), [github/copilot-cli#2040](https://github.com/github/copilot-cli/issues/2040))*

### 1.4 Install & Update UX (Without Hooks or Dependencies)

1. **Marketplace + Plugin (Copilot CLI & VS Code):**
   - Register marketplace once: `copilot plugin marketplace add <owner>/floorplan`
   - Install: `copilot plugin install floorplan@floorplan`
   - Update: `copilot plugin update floorplan` (first-party `awesome-copilot` plugins auto-update at session start; user-added marketplaces can opt in with `"autoUpdate": true` in `~/.copilot/settings.json`).
   - *Note:* Direct installs (`copilot plugin install <owner>/floorplan` or `./floorplan`) work today, **but** official docs mark direct installs as **deprecated** and block them when enterprise `strictKnownMarketplaces` allowlists apply.
   - *Repo defaults:* Repositories can recommend plugins via `.github/copilot/settings.json` (`extraKnownMarketplaces` + `enabledPlugins`), which works across Copilot CLI, VS Code, and Copilot in the cloud.
2. **Standalone Skill via GitHub CLI (`gh skill`, GitHub CLI >= 2.90.0, public preview):**
   - `gh skill preview <owner>/floorplan floorplan`
   - `gh skill install <owner>/floorplan floorplan` (installs to `.github/skills/floorplan` by default, or `--scope user`; writes provenance metadata for `gh skill update`)
3. **Standalone Skill via Copilot CLI (`copilot skill`):**
   - `copilot skill add <local-dir>` registers a custom skill directory without copying; `copilot skill add <url-or-file> [--project]` copies `SKILL.md` only (insufficient for multi-file skills with `scripts/`/`assets/`).

*(Sources: [Finding and installing plugins for GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/plugins-finding-installing), [Adding agent skills for GitHub Copilot — `gh skill`](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills#managing-skills-with-github-cli), [Managing skills non-interactively](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#managing-skills-non-interactively))*

---

## Surface 2: Session Detection, Nested Environments, and Personal Project Notes

### 2.1 Session Detection (`scripts/lib/agent.mjs` `DETECT`)

- **Verified env var:** GitHub Copilot CLI sets **`COPILOT_CLI=1`** in the environment of **shell commands**, hooks, and language servers (confirmed by a Copilot CLI collaborator in [`github/copilot-cli#2107`](https://github.com/github/copilot-cli/issues/2107#issuecomment-6984447004): *"the CLI sets `COPILOT_CLI=1` for shell commands, hooks and language servers, but not for stdio MCP server processes"*).
- **Caveats:**
  - `COPILOT_CLI` is **not** documented in `docs.github.com`'s [Environment variables reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#environment-variables), and stdio MCP server child processes do *not* receive it. However, Floorplan scripts (`scan.mjs`, `build.mjs`, `open.mjs`) are invoked via the CLI's shell tool, where `COPILOT_CLI=1` is injected.
  - Internal loader variables (`COPILOT_CLI_BINARY_VERSION` in SEA mode, `COPILOT_RUN_APP`) were noted in `#2107` as internal/mode-specific and unsuitable for detection.
- **Recommended `DETECT` entry:** `copilot: (env) => env.COPILOT_CLI === '1'` (or `Boolean(env.COPILOT_CLI)`).

### 2.2 Nested-Session Env Vars to Scrub in `serve.mjs` `cliEnv()`

- **No nested-session guard documented:** Unlike Claude Code (`CLAUDECODE`, `CLAUDE_CODE_*`) or Codex (`CODEX_THREAD_ID`, `CODEX_SESSION_ID`), Copilot CLI documentation lists no environment variable that blocks running `copilot -p` inside a Copilot CLI shell tool.
- **What `cliEnv()` SHOULD scrub when spawning `copilot`:**
  - `COPILOT_CLI` (so a child `copilot` or its sub-commands don't inherit stale host markers), plus permission/mode override env vars that could silently weaken `serve.mjs`'s read-only flags: `COPILOT_ALLOW_ALL`, `COPILOT_ASSISTED_APPROVAL`, `COPILOT_PLAN_THEN_AUTOPILOT`.
- **What `cliEnv()` MUST PRESERVE:** Authentication, configuration, and host env vars needed to run on the user's account: `COPILOT_GITHUB_TOKEN`, `GH_TOKEN`, `GITHUB_TOKEN`, `COPILOT_HOME`, `COPILOT_CACHE_HOME`, `COPILOT_GH_HOST`, `GH_HOST`, `COPILOT_AUTO_UPDATE`.
- **Regression watch (`#5692`):** In Copilot CLI `1.0.121`, any env var whose name contains `TOKEN` with a trivial short value (e.g., `FOO_TOKEN_USAGE=1`) triggers global secret redaction (`******`) across `--output-format json` output, corrupting `result.sessionId` UUIDs and timestamps ([`github/copilot-cli#5692`](https://github.com/github/copilot-cli/issues/5692)).

### 2.3 Personal, Uncommitted Project-Notes File

- **Result: NONE.** Neither GitHub Copilot CLI nor VS Code Copilot has an official personal, uncommitted, repository-scoped Markdown instructions file equivalent to Claude Code's `CLAUDE.local.md`.
- **What Copilot CLI loads instead:**
  - **Repository-scoped (shared/committed):** `.github/copilot-instructions.md`, `.github/instructions/**/*.instructions.md`, `AGENTS.md`, `CLAUDE.md`, `.claude/CLAUDE.md`, `GEMINI.md`, `.claude/rules/**/*.md`.
  - **User-scoped (global across all repos):** `~/.copilot/copilot-instructions.md`, `~/.copilot/instructions/**/*.instructions.md`, or `COPILOT_CUSTOM_INSTRUCTIONS_DIRS`.
  - **Repository-local uncommitted JSON settings (settings only, NOT instructions):** `.github/copilot/settings.local.json` (and `.claude/settings.local.json` for shared keys like `enabledPlugins`, `hooks`).
- **Verification of absence:** `CLAUDE.local.md` and `copilot-instructions.local.md` do **not** appear anywhere in [Adding custom instructions for GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions) or [Support for different types of custom instructions](https://docs.github.com/en/copilot/reference/custom-instructions-support). In VS Code, `CLAUDE.local.md` is read only by the deprecated `Local` chat harness (`chat.useClaudeMdFile`), not by the Copilot harness ([VS Code Custom instructions reference](https://code.visualstudio.com/docs/agents/reference/custom-instructions-reference)).
- **Floorplan implication:** In `build.mjs` / `claudemd.mjs`, when `agent === 'copilot'` (just like `codex` and `none`), Floorplan **must skip** writing any local notes block (`CLAUDE.LOCAL.MD` skipped) rather than touching shared `.github/copilot-instructions.md` or `AGENTS.md`.

---

## Surface 3: Headless CLI Engine (`serve.mjs`)

### 3.1 Non-Interactive Invocation & Input Delivery

- **Two official non-interactive invocation forms:**
  1. `copilot -p "<prompt>" [options]`
  2. Piped stdin without `-p`: `echo "<prompt>" | copilot [options]`
- **CRITICAL caveat:** [Running GitHub Copilot CLI programmatically](https://docs.github.com/en/copilot/how-tos/copilot-cli/automate-copilot-cli/run-cli-programmatically) states: *"Piped input is ignored if you also provide a prompt with the `-p` or `--prompt` option."*
  - Floorplan's `serve.mjs` pipes large `instructions + question` over `child.stdin.end(run.input)` (which works for `claude -p` and `codex exec -`). For Copilot CLI, passing `-p` while piping `stdin` will fail/ignore `stdin`—either omit `-p` and pipe `run.input` to `stdin`, or pass `-p` on argv (subject to Windows 32 KiB / Linux `ARG_MAX` limits for long instructions).

### 3.2 Binary Discovery Paths & `--version` Behavior

#### Discovery paths by platform
- **`PATH`:** `which('copilot')` (Linux/macOS) or `where copilot` (Windows)
- **Native install script (`https://gh.io/copilot-install` / [`install.sh`](https://raw.githubusercontent.com/github/copilot-cli/main/install.sh)):**
  - Non-root: `$HOME/.local/bin/copilot`
  - Root: `/usr/local/bin/copilot`
- **Homebrew (`brew install --cask copilot-cli`, [cask formula](https://github.com/Homebrew/homebrew-cask/raw/main/Casks/c/copilot-cli.rb)):** `/opt/homebrew/bin/copilot` (macOS arm64), `/usr/local/bin/copilot` (macOS x64), `/home/linuxbrew/.linuxbrew/bin/copilot` (Linux)
- **npm (`npm install -g @github/copilot`, Node >= 22):**
  - [`@github/copilot` package metadata](https://registry.npmjs.org/@github/copilot/latest) defines `"bin": { "copilot": "npm-loader.js" }` (NOT `cli.js`), with platform optional dependencies `@github/copilot-{linux,darwin,win32}-{x64,arm64}` and `linuxmusl-{x64,arm64}`.
  - Windows npm shim: `%APPDATA%\npm\copilot.cmd` → `resolveCli` should pass `['@github', 'copilot', 'npm-loader.js']`.
  - **Loader caveats:** `npm-loader.js` redirects to the newest cached binary in `COPILOT_CACHE_HOME` / `~/.cache/copilot/pkg/` unless `--prefer-version` is passed (`--no-auto-update` / `COPILOT_AUTO_UPDATE=false` only disables downloading, not running a newer cached version; [`github/copilot-cli#4402`](https://github.com/github/copilot-cli/issues/4402)). On Windows, [`github/copilot-cli#1566`](https://github.com/github/copilot-cli/issues/1566) documents an issue where `copilot.exe` exiting 1 causes `npm-loader.js` not to fall back to `index.js`.
- **Windows WinGet (`winget install GitHub.Copilot`):**
  - `%LOCALAPPDATA%\Microsoft\WinGet\Links\copilot.exe` (and `%LOCALAPPDATA%\Microsoft\WinGet\Packages\GitHub.Copilot_Microsoft.Winget.Source_8wekyb3d8bbwe\copilot.exe`, verified in [`github/copilot-cli#5071`](https://github.com/github/copilot-cli/issues/5071)).

#### `--version` output format & side-effect caveat
- **Format:** Prints `GitHub Copilot CLI X.Y.Z.` (followed by a second line in interactive/update-check contexts; [`#2694`](https://github.com/github/copilot-cli/issues/2694), [`#4402`](https://github.com/github/copilot-cli/issues/4402), [`#5685`](https://github.com/github/copilot-cli/issues/5685)).
- **Impact on `agent.mjs` `cliLabel()`:** `cliLabel()` uses `/^([A-Za-z][\w.-]{0,40})\s+v?\d/` which does not match multi-word `GitHub Copilot CLI 1.0.78.`—so `cliLabel('copilot', version)` will fall back cleanly to `CLI_NAMES.copilot` (`'GitHub Copilot CLI'`).
- **CRITICAL cold-cache extraction bug (`#5685`):** On a fresh or isolated `HOME` (e.g., unit tests with `HOME=$(mktemp -d)` or read-only `$HOME`), running `copilot --version` unconditionally extracts **~328 MB (246 files)** into `$HOME/Library/Caches/copilot/pkg/...` or `$XDG_CACHE_HOME/copilot/pkg/...` before parsing `--version`, taking ~1s and failing on read-only filesystems ([`github/copilot-cli#5685`](https://github.com/github/copilot-cli/issues/5685)).

### 3.3 CLI-Enforced Read-Only Mode

Per `docs/development.md`, `serve.mjs` requires CLI-enforced read-only execution (`"An engine must be read-only in a way its CLI enforces, not only because the prompt asks"`). Copilot CLI provides two orthogonal flag layers:

1. **Tool availability (hides tools from the model):**
   - `--available-tools=view,grep,glob,bash` (note: `rg` is an alias for `grep`; omits `create`, `edit`, `apply_patch`, `write_bash`, `stop_bash`, `web_fetch`, `task`, `ask_user`, and MCP tools).
   - Or `--excluded-tools=create,edit,apply_patch,write_bash,web_fetch`.
2. **Permission rules (enforced at execution; deny always wins):**
   - `--deny-tool=write` (blocks all file creation/modification)
   - `--deny-tool=url` (blocks URL access)
   - `--allow-tool='read,shell(node floorplan/query.mjs:*)'` (or `--allow-tool=read` plus scoped `shell(...)`)
   - Path access restrictions: `--deny-tool='read(floorplan/index.html)'`, `--deny-tool='read(floorplan/serve.mjs)'`, `--deny-tool='read(floorplan/page-safety.mjs)'` (note: `--deny-tool` docs under `write(PATH)` state **"exact or trailing-path-segment match; no glob support yet"**, so `floorplan/.cache/**` globs are likely unsupported!).

**Important Read-Only Caveats (Gaps vs. Claude Code & Codex):**
- **No OS read-only filesystem sandbox flag:** Unlike `codex exec --sandbox read-only`, Copilot CLI's `--sandbox` uses MXC (Bubblewrap/Seatbelt/ProcessContainer) with the workspace **read-write** by default.
- **Auto-approved read-only shell commands:** [Allowing and denying tool use](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/allowing-tools) and [Command safety analysis](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#command-safety-analysis) document that *"Read-only commands such as `cat` and `ls` are automatically approved, subject to applicable restrictions,"* and [Plan mode](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#plan-mode) explicitly notes static shell analysis *"is designed to catch clear, direct attempts to change your files—it's not an airtight lockdown."*
- **Multi-token `shell(node floorplan/query.mjs:*)` unverified:** Official docs only illustrate single-word or subcommand stems (`shell(git:*)`, `shell(git commit)`, `shell(npm test)`), stating `:*` matches *"the command stem followed by a space"* ([Tool permission patterns](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#tool-permission-patterns)). Whether `shell(node floorplan/query.mjs:*)` matches `node floorplan/query.mjs overview` (vs. requiring `shell(node:*)`, which would permit arbitrary `node -e`) is **unverified** without running the binary.
- **Alternative:** Because `--available-tools=view,grep,glob` (omitting `bash` completely) is strictly read-only, Floorplan could either verify `shell(node floorplan/query.mjs:*)` on a live binary or run Ask without `bash` (relying on `view`/`grep`/`glob` + `graph.json` or prompt context) if `shell(...)` scoping proves too coarse.

### 3.4 MCP & Plugin Suppression

In `claudeRun`, `--strict-mcp-config --mcp-config '{"mcpServers":{}}'` prevents user MCP tool descriptions from bloating prompts. In Copilot CLI:
- **Built-in MCPs:** `--disable-builtin-mcps` disables `github-mcp-server`, `WorkIQ`, `browser-use`, and `github-copilot-browser` for the run. It does **not** disable `computer-use` (disabled by default; add `--disable-mcp-server=computer-use` to be certain).
- **Workspace MCPs (`.mcp.json`, `.github/mcp.json`), repo hooks, and project extensions:** Disabled by default in `-p` mode **unless** the folder was already interactively trusted in `~/.copilot/config.json` or `--trust-folder` / `GITHUB_COPILOT_PROMPT_MODE_*` is set. Once a folder *is* trusted, there is no `--disable-repo-mcps` flag ([`github/copilot-cli#3380`](https://github.com/github/copilot-cli/issues/3380)).
- **User MCPs (`~/.copilot/mcp-config.json`):** **No single-flag suppression exists.** Verified open feature request [`github/copilot-cli#5336`](https://github.com/github/copilot-cli/issues/5336), where a Copilot CLI maintainer confirmed: *"there's currently no single switch to skip every user MCP server for one run (only per-server `--disable-mcp-server` and `--disable-builtin-mcps`)."*
  - *Mitigation options:*
    1. `--available-tools=view,grep,glob,bash` removes MCP tools from the model's visible tool list (and by default `allow-all-mcp-server-instructions` is off), though configured stdio/remote servers may still connect at startup.
    2. Pre-flight `copilot mcp list --json` and pass `--disable-mcp-server=<name>` for each enabled server (adds startup latency).
- **Plugins:** `COPILOT_PLUGIN_DIR_ONLY` (added in `1.0.49` [changelog](https://github.com/github/copilot-cli/blob/main/changelog.md), undocumented in `docs.github.com`) disables automatic plugin discovery when paired with `--plugin-dir`.

### 3.5 Structured JSON Schema Output Enforcement

- **Verified absent:** Neither `--json-schema` nor `--output-schema` exists in Copilot CLI ([CLI command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference), [CLI programmatic reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-programmatic-reference)).
- `--output-format json` only structures the CLI's **event stream** as JSONL; it does not constrain the model's final text to a JSON Schema.
- **Eligibility verdict:** Copilot CLI **does not qualify** for `structured: true` or **Blueprint Change** in `serve.mjs`. Ask/Flow responses can still request JSON in the prompt and parse via `parseAnswer()`, identical to unstructured fallback.

### 3.6 Streaming JSON Event Format (`--output-format json`)

`--output-format json` writes **JSONL** (one JSON object per line) to stdout. All `SessionEvent` records share a common envelope (`id`, `timestamp`, `parentId`, `agentId?`, `occurredAt?`, `ephemeral?`, `type`, `data`), while the terminal `result` event is flat:

| Event `type` | Key Payload Fields | Use in `serve.mjs` |
| :--- | :--- | :--- |
| `session.start` | `data.sessionId`, `data.copilotVersion`, `data.startTime` | Capture `sessionId` (emitted in JSONL since v1.0.108). |
| `tool.execution_start` | `data.toolCallId`, `data.toolName` (`"bash"`, `"view"`, `"grep"`, `"rg"`, `"glob"`, `"edit"`, etc.), `data.arguments` (`{ command }`, `{ path }`, etc.) | Emit SSE `progress` via `describeCommand` / `describeTool` (map `bash` → `Bash`, `view` → `Read`, `grep`/`rg` → `Grep`, `glob` → `Glob`). |
| `tool.execution_complete` | `data.toolCallId`, `data.success`, `data.result?`, `data.error?` | Optional failure/progress tracking. |
| `assistant.message_delta` | `data.messageId`, `data.deltaContent` | Streaming text chunks (ignore when `ev.agentId` is set to avoid subagent interleaving). |
| `assistant.message` | `data.messageId`, `data.content`, `data.toolRequests?`, `data.outputTokens?` | Complete response text (`data.content`); last non-empty `assistant.message` is the final answer. |
| `session.error` | `data.errorType` (`"authentication"`, `"quota"`, `"rate_limit"`, `"query"`), `data.errorCode?` (`"no_account"`, `"rate_limited"`, `"empty_turn"`, `"static_context_blocked"`), `data.message`, `data.remediation?`, `data.statusCode?` | Surface error text & classify auth/rate-limit failures. |
| `session.warning` | Warning details (e.g. malformed workspace `.mcp.json`, added v1.0.107) | Log or ignore. |
| `result` (flat, no `data`) | `sessionId`, `timestamp`, `exitCode`, `usage: { premiumRequests, totalApiDurationMs, sessionDurationMs, codeChanges }` | Terminal record (emitted even on early failure since v1.0.109; `usage` omits token/AI-credit counts per `#4107`). |

*(Sources: [Copilot SDK Streaming session events](https://github.com/microsoft/copilot-sdk/blob/main/docs/features/streaming-events.md), [GitHub Copilot CLI changelog](https://github.com/github/copilot-cli/blob/main/changelog.md) 0.0.422 / 1.0.108 / 1.0.109 / 1.0.115, [`github/copilot-cli#4107`](https://github.com/github/copilot-cli/issues/4107), [`github/copilot-cli#4402`](https://github.com/github/copilot-cli/issues/4402), [`github/copilot-cli#5692`](https://github.com/github/copilot-cli/issues/5692))*

### 3.7 Ephemeral Follow-Up Sessions & Prompt Hygiene

- **No `--ephemeral` or `--no-session` flag:** Every `-p` / piped run creates a persisted session under `~/.copilot/session-state/<session-id>/` and indexes it in `~/.copilot/session-store.db`.
- **Cloud sync suppression:** Pass `--sync-session=off` (renamed from `--no-remote-export`) so Ask queries don't sync to GitHub.com when `remoteExport` is enabled.
- **Custom instructions suppression:** Pass `--no-custom-instructions` to skip loading `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md`, and `~/.copilot/copilot-instructions.md` (reducing prompt bloat and keeping Ask focused on Floorplan's instructions).
- **No user prompts:** Pass `--no-ask-user` so the model never stalls on `ask_user`.
- **Follow-up options:**
  1. Pass `--resume=<sessionId>` (or `--session-id=<uuid>`) on follow-ups using `sessionId` from `session.start` / `result` (note: beware `1.0.121` regression `#5692` if a `TOKEN`-named env var has a short value, which corrupts `result.sessionId` — reading `session.start`'s `data.sessionId` is safer!).
  2. Or carry recent Q&A turns in the prompt like `codexRun` (still writes one session folder per question to `~/.copilot/session-state/`).

### 3.8 Auth and Rate-Limit Error Strings

- **Authentication errors observed in Copilot CLI (`#4654`, `#4527`, `streaming-events.md`):**
  - `"Error: Authentication failed (Request ID: ...)"`
  - `"Your GitHub token may be invalid, expired, or lacking the required permissions."`
  - `"Start 'copilot' and run the '/login' command to re-authenticate"`
  - `401 "unauthorized: AuthenticateToken authentication failed"`
  - `"Authentication required"` (ACP)
  - `session.error`: `errorType: "authentication"`, `errorCode: "no_account"`, `remediation: "sign_in"`
- **Rate-limit / quota errors (`#2742`, `streaming-events.md`):**
  - `"Sorry, you've hit a rate limit that restricts the number of Copilot model requests..."`
  - HTTP `429`
  - `session.error`: `errorType: "rate_limit"` or `"quota"`, `errorCode: "rate_limited"`
- **Compatibility with `serve.mjs` `failCode()`:** The existing regexes in `serve.mjs` (`/not logged in|logged out|\/login|log ?in again|sign in|authenticat|unauthori[sz]ed|\b401\b/i` and `/usage limit|rate limit|too many requests|\b429\b/i`) already match Copilot CLI's auth and rate-limit strings. Extending the rate-limit branch with `quota` (or inspecting `session.error.data.errorType`) is a minor hardening improvement.

---

## Surface 4: Subagent & Parallel Workflow (`SKILL.md` Step 6)

When a codebase has >150 files, `SKILL.md` step 6 splits `describe.mjs` worksheets across parallel subagents.

- **How Copilot CLI runs subagents in parallel:**
  - Copilot CLI provides the built-in `task` tool (with built-in `general-purpose`, `explore`, `task`, `research`, `code-review`, `security-review`, `rubber-duck` agents, plus custom `.github/agents/*.agent.md` / `.claude/agents/*.md` agents) and **Fleet mode** (`/fleet` in interactive mode or `--fleet` with `-p`/piped input).
  - In fleet mode, the main agent acts as orchestrator, breaks work into independent subtasks, and dispatches subagents in parallel; `/tasks` monitors/kills/inspects them. Each subagent runs in an isolated context window.
- **Important constraints for Floorplan:**
  1. **Plan-based concurrency caps:** Maximum concurrent subagents depend on the user's Copilot plan (default max depth `6`):
     - Free / Education: **`2`**
     - Pro / Pro+: **`4`**
     - Max: **`8`**
     - Business: **`16`**
     - Enterprise / Usage-based billing: **`32`** (configurable via `subagents.maxConcurrency` / `COPILOT_SUBAGENT_MAX_CONCURRENT`, capped at `32`)
     Because Pro/Pro+ caps at **4** concurrent subagents, prompting for large fan-outs (>4 parallel agents) queues extra subtasks rather than running all simultaneously.
  2. **Permissions:** Subagents inherit permissions from the parent session and cannot escalate them.
  3. **Instruction inheritance:** Built-in `general-purpose` subagents receive repository instruction files (`copilot-instructions.md`, `AGENTS.md`, `CLAUDE.md`); `explore`, `task`, and `code-review` do not, and custom `.agent.md` subagents only receive them when `include-custom-instructions: true` is set.
  4. **Billing:** Every subagent turn makes independent model calls and consumes premium requests / AI credits.
  5. **VS Code Copilot:** Supports subagents (listed as supported in GitHub's Customization cheat sheet) and `context: fork` skills.

*(Sources: [Delegating and parallelizing work with agents](https://docs.github.com/en/copilot/concepts/agent-capabilities/choosing-and-delegating-agent-work/delegating-and-parallelizing-work-with-agents), [Speeding up task completion with the `/fleet` command](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/speed-up-task-completion), [Copilot CLI command reference — Subagent limits & Custom agents](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#subagent-limits), [Copilot customization cheat sheet](https://docs.github.com/en/copilot/reference/customization-cheat-sheet))*

---

## Primary Sources Cited

- GitHub Docs — [GitHub Copilot CLI command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference)
- GitHub Docs — [GitHub Copilot CLI programmatic reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-programmatic-reference)
- GitHub Docs — [GitHub Copilot CLI plugin reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference)
- GitHub Docs — [GitHub Copilot CLI configuration directory](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference)
- GitHub Docs — [Plugin and marketplace reference](https://docs.github.com/en/copilot/reference/plugin-and-marketplace-reference)
- GitHub Docs — [Plugins for GitHub Copilot](https://docs.github.com/en/copilot/concepts/customizations/plugins)
- GitHub Docs — [Creating a plugin for GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/plugins-creating)
- GitHub Docs — [Finding and installing plugins for GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/plugins-finding-installing)
- GitHub Docs — [Creating and sharing a plugin marketplace on GitHub](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/create-and-share-plugin-marketplaces)
- GitHub Docs — [Agent skills](https://docs.github.com/en/copilot/concepts/customizations/agent-skills)
- GitHub Docs — [Adding agent skills for GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills)
- GitHub Docs — [Adding agent skills for GitHub Copilot (`gh skill`)](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills)
- GitHub Docs — [Adding custom instructions for GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions)
- GitHub Docs — [Support for different types of custom instructions](https://docs.github.com/en/copilot/reference/custom-instructions-support)
- GitHub Docs — [Copilot customization cheat sheet](https://docs.github.com/en/copilot/reference/customization-cheat-sheet)
- GitHub Docs — [Installing GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/install-copilot-cli)
- GitHub Docs — [Running GitHub Copilot CLI programmatically](https://docs.github.com/en/copilot/how-tos/copilot-cli/automate-copilot-cli/run-cli-programmatically)
- GitHub Docs — [Allowing and denying tool use](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/allowing-tools)
- GitHub Docs — [Delegating and parallelizing work with agents](https://docs.github.com/en/copilot/concepts/agent-capabilities/choosing-and-delegating-agent-work/delegating-and-parallelizing-work-with-agents)
- GitHub Docs — [Speeding up task completion with the `/fleet` command](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/speed-up-task-completion)
- VS Code Docs — [Agent Skills reference](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference)
- VS Code Docs — [Agent plugin authoring reference](https://code.visualstudio.com/docs/agents/reference/agent-plugin-reference)
- VS Code Docs — [Custom instructions reference](https://code.visualstudio.com/docs/agents/reference/custom-instructions-reference)
- Official Repositories & Issues:
  - [`github/copilot-cli` README](https://github.com/github/copilot-cli/blob/main/README.md), [`install.sh`](https://raw.githubusercontent.com/github/copilot-cli/main/install.sh), [`changelog.md`](https://github.com/github/copilot-cli/blob/main/changelog.md)
  - [`microsoft/copilot-sdk` — Streaming session events](https://github.com/microsoft/copilot-sdk/blob/main/docs/features/streaming-events.md)
  - [`github/awesome-copilot` — `.github/plugin/marketplace.json`](https://github.com/github/awesome-copilot/blob/main/.github/plugin/marketplace.json)
  - [`Homebrew/homebrew-cask` — `copilot-cli.rb`](https://github.com/Homebrew/homebrew-cask/blob/main/Casks/c/copilot-cli.rb)
  - [`@github/copilot` npm package metadata](https://registry.npmjs.org/@github/copilot/latest)
  - `github/copilot-cli` issues: [`#1021`](https://github.com/github/copilot-cli/issues/1021), [`#1090`](https://github.com/github/copilot-cli/issues/1090), [`#1566`](https://github.com/github/copilot-cli/issues/1566), [`#2040`](https://github.com/github/copilot-cli/issues/2040), [`#2107`](https://github.com/github/copilot-cli/issues/2107), [`#2694`](https://github.com/github/copilot-cli/issues/2694), [`#2742`](https://github.com/github/copilot-cli/issues/2742), [`#3380`](https://github.com/github/copilot-cli/issues/3380), [`#4107`](https://github.com/github/copilot-cli/issues/4107), [`#4402`](https://github.com/github/copilot-cli/issues/4402), [`#4548`](https://github.com/github/copilot-cli/issues/4548), [`#4654`](https://github.com/github/copilot-cli/issues/4654), [`#5071`](https://github.com/github/copilot-cli/issues/5071), [`#5336`](https://github.com/github/copilot-cli/issues/5336), [`#5685`](https://github.com/github/copilot-cli/issues/5685), [`#5692`](https://github.com/github/copilot-cli/issues/5692)
