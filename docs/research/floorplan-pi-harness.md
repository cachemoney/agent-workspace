# Research Report: Pi Coding Agent Harness Capabilities & CLI Contract for Floorplan

**Date:** 2026-12-16  
**Status:** Completed  
**Ticket:** [cachemoney/agent-workspace#17](https://github.com/cachemoney/agent-workspace/issues/17) (Parent Map: [#15](https://github.com/cachemoney/agent-workspace/issues/15))  
**Inspected Version:** `pi 1.10.0` (`@earendil-works/pi-coding-agent`, successor to `@mariozechner/pi-coding-agent` / `badlogic/pi-mono`, which redirects on GitHub to [`earendil-works/pi`](https://github.com/earendil-works/pi))

---

## Executive Summary

Pi (`pi`) is a minimal, extensible terminal coding agent harness. Inspecting the local installation (`/usr/bin/pi` -> `/usr/lib/pi-coding-agent/pi`, `1.10.0`), its bundled documentation (`/usr/lib/pi-coding-agent/docs/*.md`), the upstream TypeScript source in [`earendil-works/pi`](https://github.com/earendil-works/pi), and Floorplan's integration surfaces (`skills/floorplan/scripts/lib/agent.mjs`, `skills/floorplan/assets/serve.mjs`, `skills/floorplan/SKILL.md`, `tests/supply-chain.test.mjs`, `docs/development.md`) yields the following contract:

| Floorplan Integration Surface | Pi Capability / Contract | Floorplan Implication |
| :--- | :--- | :--- |
| **Package rename / lineage** | `@mariozechner/pi-coding-agent` (`0.73.1` max, `bin: dist/cli.js`, `badlogic/pi-mono`) moved to `@earendil-works/pi-coding-agent` (`1.10.0`, `bin: dist/bundle/cli.js`, `earendil-works/pi`). | Binary discovery and docs must cover `@earendil-works/pi-coding-agent` first and `@mariozechner/pi-coding-agent` as legacy fallback. |
| **Skill discovery paths** | User: `~/.pi/agent/skills/` & `~/.agents/skills/`. Project: `.pi/skills/` & `.agents/skills/` (walked upward to `.git` root). **Project paths are trust-gated** (`~/.pi/agent/trust.json` or `--approve`). | Repo-native `.agents/skills/` works out of the box when the project is trusted; `--local` / user installs also work via `~/.agents/skills/` or `pi install`. |
| **Pi package manifest** | Optional `package.json` `"pi": { "skills": ["./skills"] }` + `"keywords": ["pi-package"]` (or conventional `skills/` directory). Zero npm dependencies or install scripts required. | Compatible with `tests/supply-chain.test.mjs` (`dependencies` absent, `scripts: { test: "node --test" }`, no lockfile). |
| **`SKILL.md` compatibility** | `name`, `description`, `disable-model-invocation` used; `allowed-tools` parsed & **ignored**; **no** ``!`cmd` `` preprocessing; **no** `$ARGUMENTS` or `${CLAUDE_SKILL_DIR}` expansion in skills. | Floorplan's existing Codex fallback prose in `SKILL.md` (run `status.mjs` manually, resolve `${CLAUDE_SKILL_DIR}` to skill dir, read `$ARGUMENTS` from user message) already covers Pi. |
| **Session detection (`DETECT`)** | Process markers `AI_AGENT=pi` and `PI_CODING_AGENT=true` set on all CLI/RPC processes; `PI_SESSION_ID` (+ `PI_SESSION_FILE`, `PI_PROVIDER`, `PI_MODEL`, `PI_REASONING_LEVEL`) set on LLM `bash`/`powershell` calls. | `DETECT.pi = (env) => !!(env.PI_CODING_AGENT || env.AI_AGENT === 'pi' || env.PI_SESSION_ID)` reliably detects both LLM tool calls and `!` shell escapes. |
| **Nested-session env scrubbing** | `cliEnv()` must strip `PI_SESSION_ID`, `PI_SESSION_FILE`, `PI_PROVIDER`, `PI_MODEL`, `PI_REASONING_LEVEL`, `PI_CODING_AGENT`, `AI_AGENT` — **never** strip `PI_CODING_AGENT_DIR` or `PI_OFFLINE`. | Prevents child `pi` instances spawned by `serve.mjs` from inheriting parent session metadata while preserving user config/auth dir. |
| **Personal uncommitted notes** | **None.** Pi only loads `AGENTS.override.md`, `AGENTS.md`, `AGENTS.MD`, `CLAUDE.md`, `CLAUDE.MD` (in `<agent-dir>`, `cwd`, and ancestors). It does **not** load `CLAUDE.local.md`. `AGENTS.override.md` *replaces* `AGENTS.md` in the same dir. | Like Codex, `build.mjs` must skip adding a `CLAUDE.local.md` note block when `--agent pi` is active. |
| **Headless CLI (`serve.mjs`)** | `pi -p --mode json --no-session --no-extensions --no-mcp --no-skills --no-prompt-templates --no-themes --no-context-files --no-approve --tools read,grep,find,ls` with prompt piped on `stdin` (no `-` arg). | Cleanly suppresses user extensions, MCP servers, skills, templates, themes, and project-local `.pi/` config; `stdin` piping populates `initialMessage`. |
| **CLI-enforced read-only** | **Yes, without `bash`:** `--tools read,grep,find,ls`. Pi has **no** command-prefix allowlist or sandbox for `bash` (nor path-scoped `--exclude-tools`). | `serve.mjs` **must omit `bash`/`powershell`**, so Ask cannot run `node floorplan/query.mjs` and reads source/`graph.json` via `read`/`grep`/`find`/`ls`. |
| **Structured JSON schema** | **Not supported.** `--mode json` emits JSONL lifecycle events; it does **not** constrain the model's final text output to a JSON Schema. | `ENGINES.pi` **must set `structured: false`**; Ask/Flow use best-effort `parseAnswer()`, and **Blueprint Change is disabled** under Pi. |
| **Ephemeral follow-ups** | `--no-session` disables persistence completely (`SessionManager.inMemory()`); cannot be resumed by ID. | Use in-memory `convos` history (same pattern as `codexRun` in `serve.mjs`). |
| **Subagents / Step 6 parallel** | **No built-in subagents.** Only an optional external/example extension (`examples/extensions/subagent/`) spawning `pi --mode json -p --no-session`. | `SKILL.md` step 6 ("split the worksheets across parallel subagents if you have them") naturally falls back to sequential execution in stock Pi. |

---

## Primary Sources Inspected

- **Local binary & package:** `/usr/bin/pi` (shell wrapper setting `PI_SKIP_VERSION_CHECK=1` and executing `/usr/lib/pi-coding-agent/pi`), `/usr/lib/pi-coding-agent/package.json` (`@earendil-works/pi-coding-agent@1.10.0`), `pi --version` (`1.10.0`), `pi --help`, `pi install --help`, `pi update --help`, `pi list --help`.
- **Local documentation (`/usr/lib/pi-coding-agent/docs/`):** `skills.md`, `packages.md`, `cli.md`, `cli-integration.md`, `json.md`, `environment-variables.md`, `configuration.md`, `security.md`, `settings.md`, `sessions.md`, `windows.md`, `prompt-templates.md`, `message-types.md`, `quickstart.md`, `how-pi-works.md`, `sdk.md`.
- **Local examples (`/usr/lib/pi-coding-agent/examples/`):** `extensions/structured-output.ts`, `extensions/inline-bash.ts`, `extensions/subagent/README.md`, `extensions/subagent/index.ts`.
- **Upstream source (`earendil-works/pi`, `main` branch):**
  - `packages/coding-agent/src/cli.ts`, `src/rpc-entry.ts`, `src/cli/setup.ts`, `src/cli/args.ts`, `src/cli/initial-message.ts`, `src/main.ts`, `src/config.ts`
  - `packages/coding-agent/src/core/skills.ts`, `src/core/pi-manifest.ts`, `src/core/package-manager.ts`, `src/core/resource-loader.ts`, `src/core/prompt-templates.ts`, `src/core/system-prompt.ts`, `src/core/agent-session.ts`, `src/core/auth-guidance.ts`
  - `packages/coding-agent/src/core/tools/index.ts`, `bash.ts`, `read.ts`, `grep.ts`, `find.ts`, `ls.ts`
  - `packages/coding-agent/src/modes/print-mode.ts`, `src/modes/json-event.ts`
  - `packages/ai/src/types.ts`, `packages/ai/src/utils/retry.ts`
- **Official installers & npm registry:** `https://pi.dev/install.sh`, `https://pi.dev/install.ps1`, `npm view @mariozechner/pi-coding-agent version bin repository.url --json`.
- **Floorplan codebase:** `repositories/floorplan/skills/floorplan/scripts/lib/agent.mjs`, `skills/floorplan/assets/serve.mjs`, `skills/floorplan/SKILL.md`, `tests/supply-chain.test.mjs`, `docs/development.md`, `package.json`.

---

## Surface 1: Packaging, Skill Discovery, & `SKILL.md` Compatibility

### 1.1 Skill Discovery Paths & Trust Gating
Verified in `packages/coding-agent/src/core/package-manager.ts` (`collectSkillEntries`, `collectAncestorAgentsSkillDirs`, `addAutoDiscoveredResources`), `src/core/skills.ts` (`loadSkills`, `loadSkillsFromDirInternal`), and `/usr/lib/pi-coding-agent/docs/skills.md` & `security.md`:

- **User scope (always loaded unless `--no-skills`):**
  - `~/.pi/agent/skills/` (or `$PI_CODING_AGENT_DIR/skills/`, or `--agent-dir <dir>/skills/`)
  - `~/.agents/skills/` (Agent Skills universal standard)
- **Project scope (loaded ONLY when the project is trusted):**
  - `.pi/skills/` under `cwd`
  - `.agents/skills/` walked upward from `cwd` to the nearest `.git` directory (or filesystem root if no `.git` exists), excluding `~/.agents/skills/`.
  - **Trust gate (`security.md`, `package-manager.ts`):** Finding `.pi/skills` or `.agents/skills` in `cwd` (or ancestor `.agents/skills`) triggers a project-trust check (`~/.pi/agent/trust.json`, `defaultProjectTrust` setting, or `--approve` / `--no-approve`). In non-interactive mode (`-p`, `--mode json`, `--mode rpc`), project-local skills are **skipped** unless the directory was previously trusted via `/trust` / `--approve` or `defaultProjectTrust` is `"always"`.
- **Discovery rules & symlinks:**
  - Inside a directory containing `SKILL.md`, Pi treats that directory as a skill root and stops recursing further.
  - `.pi/skills/` (`mode: "pi"`) also loads direct top-level `*.md` files; `.agents/skills/` (`mode: "agents"`) also loads nested `*.md` files inside subdirectories (`package-manager.ts`).
  - Directory and file symlinks are **followed** via `statSync` and deduplicated by canonical `realpath` (`getResourcePathKey` in `skills.ts`), keeping the first discovered skill on name collision with a warning diagnostic.
  - Respects `.gitignore`, `.ignore`, and `.fdignore`; skips dot-prefixed entries and `node_modules`.

### 1.2 Pi Package Manifest (`package.json` `"pi"` field) & Supply-Chain Guardrails
Verified in `packages/coding-agent/src/core/pi-manifest.ts` (`readPiManifest`), `packages/coding-agent/src/core/package-manager.ts`, `/usr/lib/pi-coding-agent/docs/packages.md`, and Floorplan's `tests/supply-chain.test.mjs`:

- **Manifest schema (`package.json`):**
  ```json
  {
    "keywords": ["pi-package"],
    "pi": {
      "skills": ["./skills"]
    }
  }
  ```
  - Valid keys read by `readPiManifest`: `extensions`, `skills`, `prompts`, `themes` (each `string[]`, supporting paths and globs/exclusions), and `changelogPath` (`string`).
  - Without a `"pi"` object, Pi falls back to conventional directories at the package root (`extensions/`, `skills/`, `prompts/`, `themes/`). Thus Floorplan's existing `skills/floorplan/SKILL.md` layout already matches Pi's conventional `./skills/` directory even without `"pi"`, though an explicit `"pi": { "skills": ["./skills"] }` + `"keywords": ["pi-package"]` makes the package manifest explicit and eligible for the Pi package gallery (`packages.md`).
- **Compatibility with `tests/supply-chain.test.mjs`:**
  - `tests/supply-chain.test.mjs` (lines 54–59) asserts that Floorplan's `package.json` has no `dependencies`, `devDependencies`, `optionalDependencies`, `peerDependencies`, or `bundledDependencies`, has `scripts` equal to `{ test: "node --test" }`, and has no lockfile committed. Adding `"keywords": ["pi-package"]` and `"pi": { "skills": ["./skills"] }` to `package.json` **passes** `supply-chain.test.mjs` without adding dependencies or install scripts.
  - Note on `pi install` internals (`package-manager.ts` lines 2053–2130):
    - `pi install git:github.com/<owner>/floorplan` clones the repo into `~/.pi/agent/git/<host>/<path>` (or `.pi/git/...` with `-l`). Because `package.json` exists at the repo root, Pi invokes `npm install --omit=dev --legacy-peer-deps --no-audit --no-fund` inside the cloned directory (`getGitDependencyInstallArgs`), which installs **zero** dependencies when `dependencies` is absent (though `npm` will write an empty `package-lock.json` inside Pi's `~/.pi/agent/git/...` clone; `git update` runs `git clean -fdx` before re-running `npm install` on new commits).
    - `pi install ./local-path` records the path in `~/.pi/agent/settings.json` (or `.pi/settings.json` with `-l`) and loads from it **without** copying or running `npm`.
    - `pi install npm:<pkg>` installs into `~/.pi/agent/npm` with `--prefix <root> --legacy-peer-deps --no-audit --no-fund`. Note that `pi install` itself does **not** pass `--ignore-scripts` when installing third-party npm/git packages (unlike `pi.dev/install.sh` when installing Pi itself).
    - **Note on changelogs:** Pi shows `CHANGELOG.md` updates on startup only for packages that load at least one extension, not for skill-only packages (`packages.md`).
- **Install & Update UX (zero dependencies / hooks):**
  - **Direct repo/package install:** `pi install git:github.com/<owner>/floorplan` (or `https://github.com/...`), or `pi install ./path/to/floorplan`; update via `pi update --extensions` (or `pi update <source>`); remove via `pi remove <source>`; list via `pi list`.
  - **Symlink / manual skill install (zero `npm` invocation):** symlink or copy `skills/floorplan` into `~/.agents/skills/floorplan` or `~/.pi/agent/skills/floorplan` (or project `.agents/skills/floorplan` for trusted projects).

### 1.3 `SKILL.md` Frontmatter & Body Compatibility
Verified in `src/core/skills.ts`, `src/core/agent-session.ts` (`_expandSkillCommand`), `src/core/prompt-templates.ts`, and `docs/skills.md`:

| Construct in Floorplan `SKILL.md` | Behavior in Pi `1.10.0` |
| :--- | :--- |
| `name`, `description` | Required/validated (1–64 lowercase `[a-z0-9-]` chars, no leading/trailing/consecutive `-`; 1–1024 char description). Missing `description` skips loading; invalid fields produce warnings (`skills.ts`). |
| `argument-hint` | Ignored by `loadSkillFromFile` (accepted without error; only used by prompt templates in `prompt-templates.ts`). |
| `allowed-tools` | **Parsed and ignored** (`docs/skills.md` explicitly states: *"Experimental pre-approved tool list (parsed but ignored by Pi)"*). Does **not** pre-approve `bash` commands or restrict tools. |
| `` !`node ${CLAUDE_SKILL_DIR}/scripts/status.mjs \|\| true` `` | **Not executed / not preprocessed.** `_expandSkillCommand` reads `SKILL.md` literally after stripping frontmatter. Core Pi has no `` !`cmd` `` shell preprocessing in skills or prompt templates (`examples/extensions/inline-bash.ts` only demonstrates opt-in `!{cmd}` expansion on user input). |
| `$ARGUMENTS` | **Not substituted in `SKILL.md`.** When invoked as `/skill:floorplan <args>`, `_expandSkillCommand` appends `\n\n<args>` after `</skill>`, leaving literal `$ARGUMENTS` in the body. (`$ARGUMENTS` / `$1` / `$@` substitution exists only in Pi prompt templates.) |
| `${CLAUDE_SKILL_DIR}` | **Not expanded.** Pi instead tells the model `<location>/abs/path/to/SKILL.md</location>` in `<available_skills>` (`skills.ts` line 387) and `References are relative to ${skill.baseDir}.` on `/skill:name` expansion (`agent-session.ts` line 2399). |

Because `skills/floorplan/SKILL.md` (line 28) already includes fallback instructions for agents that leave `` !`...` `` and `$ARGUMENTS` unfilled and do not expand `${CLAUDE_SKILL_DIR}`, the existing prose works for Pi, though referencing Pi alongside Codex (or phrasing the fallback agent-neutrally) avoids confusing the model.

---

## Surface 2: Session Detection, Env Scrubbing, & Personal Notes

### 2.1 Environment Variables Set by Pi (`scripts/lib/agent.mjs` `DETECT`)
Verified in `src/cli/setup.ts`, `src/rpc-entry.ts`, `src/core/tools/bash.ts` (`resolveSpawnContext`), and `docs/environment-variables.md`:

1. **Process markers** (set at CLI and RPC entry points before any child process spawns; inherited by all subprocesses including user `!`/`!!` commands):
   - `AI_AGENT=pi`
   - `PI_CODING_AGENT=true`
2. **Shell tool session variables** (injected by `resolveSpawnContext` in `bash.ts` for LLM-callable `bash` and `powershell` tool invocations when `exposeSessionEnvironment` is `true`, the default):
   - `PI_SESSION_ID`: Current session ID (present even with `--no-session`).
   - `PI_SESSION_FILE`: Absolute path to `.jsonl` session file; **unset** for ephemeral (`--no-session`) sessions.
   - `PI_PROVIDER`: Selected provider ID.
   - `PI_MODEL`: Selected model ID.
   - `PI_REASONING_LEVEL`: Effective thinking level (`off`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`).

**Recommended `DETECT` entry in `scripts/lib/agent.mjs`:**
```js
pi: (env) => !!(env.PI_CODING_AGENT || env.AI_AGENT === 'pi' || env.PI_SESSION_ID),
```
Checking all three covers CLI/RPC subprocesses (`PI_CODING_AGENT` / `AI_AGENT=pi`), user `!` commands, and SDK-embedded `createBashTool()` sessions where `setupCli()` did not run (`PI_SESSION_ID`).

### 2.2 Nested-Session Env Vars to Scrub in `serve.mjs` `cliEnv()`
In `serve.mjs`, `cliEnv()` spawns the headless CLI from a server that may itself have been started inside a Pi session.

- **Must scrub:**
  - `PI_SESSION_ID`, `PI_SESSION_FILE`, `PI_PROVIDER`, `PI_MODEL`, `PI_REASONING_LEVEL` (same 5 vars that Pi's own `bash.ts` lines 238–242 deletes when `exposeSessionEnvironment: false` so nested processes never observe stale parent session metadata)
  - `PI_CODING_AGENT`, `AI_AGENT` (process markers)
  - Regex addition to `cliEnv()`: `/^PI_(SESSION_ID|SESSION_FILE|PROVIDER|MODEL|REASONING_LEVEL|CODING_AGENT)$|^AI_AGENT$/`
- **Must NOT scrub:**
  - `PI_CODING_AGENT_DIR`, `PI_CODING_AGENT_SESSION_DIR`, `PI_PACKAGE_DIR`, `PI_OFFLINE`, `PI_SHARE_VIEWER_URL`, `PI_SKIP_VERSION_CHECK` — these are process/environment configuration variables that point Pi at the user's `~/.pi/agent` directory, `auth.json`, and package assets. (Pi already strips `OSC7577_TOKEN` itself in `main.ts` line 619.)

### 2.3 Personal, Uncommitted Project-Notes File
Verified in `src/core/resource-loader.ts` (`loadContextFileFromDir`, lines 214–233; `loadProjectContextFiles`, lines 262–310) and `docs/configuration.md`:

- **Pi does NOT have a personal, uncommitted project-notes file like `CLAUDE.local.md`.**
- `loadContextFileFromDir(dir)` checks exactly five filenames in order and returns the first match:
  `["AGENTS.override.md", "AGENTS.md", "AGENTS.MD", "CLAUDE.md", "CLAUDE.MD"]`
  across `<agent-dir>` (`~/.pi/agent`), `cwd`, and every ancestor directory up to `/` (with linked-worktree shadowing deduplication).
- **Why `AGENTS.override.md` cannot be used as a `CLAUDE.local.md` substitute:** `AGENTS.override.md` **replaces** `AGENTS.md` / `CLAUDE.md` in the same directory rather than appending to it (`configuration.md`: *"An `AGENTS.override.md` replaces `AGENTS.md` or `CLAUDE.md` only in the same directory"*). Writing `AGENTS.override.md` in a repo that already has `AGENTS.md` would silently drop the team's `AGENTS.md`.
- **Why `~/.pi/agent/AGENTS.md` or `.pi/APPEND_SYSTEM.md` are unsuitable:** `~/.pi/agent/AGENTS.md` is global across all repositories rather than per-project; `.pi/APPEND_SYSTEM.md` is trust-gated (`projectTrusted`), replaces `~/.pi/agent/APPEND_SYSTEM.md` rather than combining (`configuration.md` line 39), and lives inside `.pi/`.
- **Floorplan implication:** Just like Codex (`SKILL.md` line 97), when `--agent pi` is active, `build.mjs` should **skip** writing a personal notes block (`CLAUDE.local.md`).

---

## Surface 3: Headless CLI Engine (`serve.mjs`)

### 3.1 Binary Discovery & `--version` (`cliLabel()`)
Verified in `/usr/bin/pi`, `/usr/lib/pi-coding-agent/package.json`, `https://pi.dev/install.sh`, `https://pi.dev/install.ps1`, and `npm view @mariozechner/pi-coding-agent`:

- **Linux / macOS candidate paths:**
  - `which('pi')` (covers `/usr/bin/pi`, `/usr/local/bin/pi`, `/opt/homebrew/bin/pi`, npm/pnpm/bun global bins)
  - `~/.pi/agent/bin/pi` (default fallback of `pi.dev/install.sh` managed installer; `$PI_CODING_AGENT_DIR/bin/pi` if overridden)
  - `~/.local/bin/pi`, `~/bin/pi` (preferred by `install.sh` when present on `PATH`)
- **Windows candidate paths:**
  - `where pi`
  - `%USERPROFILE%\.pi\agent\bin\pi.cmd` (created by `pi.dev/install.ps1` managed installer, alongside `pi-launcher.js` in the same directory)
  - `%APPDATA%\npm\pi.cmd` (direct `npm install -g @earendil-works/pi-coding-agent`)
- **Important `resolveCli()` detail on Windows:**
  - `pi.dev/install.ps1` places `pi.cmd` and **`pi-launcher.js`** in `%USERPROFILE%\.pi\agent\bin\`, while the package itself lives under `%USERPROFILE%\.pi\agent\install\releases\<version>\node_modules\@earendil-works\pi-coding-agent\`. `serve.mjs`'s current `resolveCli()` only checks `node_modules/<npmEntry>` next to the `.cmd` shim, which would **fail** to resolve a managed Windows install! `resolveCli` (or `ENGINES.pi.find`) must also check `path.join(path.dirname(c), 'pi-launcher.js')` next to `pi.cmd` so it spawns `node pi-launcher.js` directly without a shell (`tests/supply-chain.test.mjs` forbids `shell: true`).
  - For standard npm shims, check `['@earendil-works', 'pi-coding-agent', 'dist', 'bundle', 'cli.js']` (1.x) and fall back to `['@mariozechner', 'pi-coding-agent', 'dist', 'cli.js']` (0.x).
- **`--version` output format & `cliLabel()`:**
  - `pi --version` prints bare `VERSION` (`console.log(VERSION)` in `main.ts` line 691), e.g., `1.10.0`.
  - In `scripts/lib/agent.mjs`, `cliLabel(engine, version)` checks `/^([A-Za-z][\w.-]{0,40})\s+v?\d/.exec(v)`. Since `1.10.0` has no leading program name, `named` is `undefined` and `cliLabel('pi', '1.10.0')` will return `CLI_NAMES.pi` (e.g., `'Pi'`), provided `'pi'` is added to `CLI_NAMES` and the regex in line 33 (`/codex|claude|pi/i` or per-engine map).

### 3.2 Non-Interactive Invocation & Stdin Handling
Verified in `src/cli/args.ts`, `src/cli/initial-message.ts`, `src/main.ts`, and `src/modes/print-mode.ts`:

```text
pi -p --mode json --no-session --no-extensions --no-mcp --no-skills --no-prompt-templates --no-themes --no-context-files --no-approve --tools read,grep,find,ls --append-system-prompt <instructions-or-file> [--model <model>]
```

- **Prompt via `stdin`:** `serve.mjs` writes `run.input` to `child.stdin` and closes it (`child.stdin.end(run.input)`). In `main.ts` lines 86–103 & 991–996, non-TTY `stdin` is read in full via `readPipedStdin()` and passed as `initialMessage` via `buildInitialMessage()`. **Do NOT pass `-` as a positional argument** (unlike `codex exec -`), because `parseArgs()` rejects bare `-` with `Error: Unknown option: -` (`args.ts` lines 307–308).
- **System prompt instructions:** `--append-system-prompt <text|path>` (`resource-loader.ts` lines 197–212) checks `existsSync(input)` first and reads it as a file if it exists, otherwise uses the string verbatim. Writing `mode.instructions` to a `.cache/` file (or passing it as text when it contains newlines, though a `.cache/` file avoids `ENAMETOOLONG` on Windows) works cleanly. Note: even with `--append-system-prompt`, Pi's base system prompt includes `<docs>` (pointing to Pi's docs) and `<preamble>`; `--system-prompt` replaces the entire base prompt if a leaner prompt is ever desired.

### 3.3 CLI-Enforced Read-Only Mode & `query.mjs` Tradeoff
Verified in `src/cli/args.ts`, `src/core/tools/index.ts`, `src/core/tools/bash.ts`, `src/core/tools/read.ts`, `src/core/tools/grep.ts`, `src/core/tools/find.ts`, `src/core/tools/ls.ts`, and `docs/security.md`:

- **Enforced read-only toolset:** `--tools read,grep,find,ls` (explicitly documented in `pi --help` and `docs/cli.md`: `# Read-only mode (no file modifications possible)`).
  - `read`, `grep`, `find`, and `ls` are strictly read-only (`createReadOnlyTools` in `tools/index.ts`).
- **Why `bash` CANNOT be enabled safely:**
  - Pi has **no** built-in command-prefix allowlist (unlike Claude Code's `--allowedTools 'Bash(node floorplan/query.mjs:*)'`) and **no** OS-level read-only sandbox (unlike Codex's `--sandbox read-only`).
  - `bash.ts` executes `bash -c <command>` with the full OS permissions of the user (`security.md` lines 3, 33, 99). Enabling `--tools read,grep,find,ls,bash` would grant arbitrary filesystem writes and command execution.
  - Per `docs/development.md` line 160 (*"An engine must be read-only in a way its CLI enforces, not only because the prompt asks"*), `serve.mjs` **must** use `--tools read,grep,find,ls` (omitting `bash` and `powershell`).
- **Consequences for Ask prompts in `serve.mjs`:**
  1. The Ask agent cannot run `node floorplan/query.mjs ...`; it must inspect `floorplan/graph.json` and source files directly using `read`, `grep`, `find`, and `ls`. (Note `floorplanAskInstructions(G, ...)` in `graph-query.js` should be checked/adapted if needed, or the Ask prompt can note that `query.mjs` is unavailable without `bash`.)
  2. Unlike Claude Code's `--disallowedTools Read(floorplan/index.html) ...`, Pi's `--exclude-tools` (`args.ts` lines 206–210) matches **tool names/globs only**, not file-path patterns. Pi has **no** CLI flag to block `read` on `floorplan/index.html` (~2 MB single line), `serve.mjs`, or `.cache/**`; preventing that read can only be requested in `--append-system-prompt` (or via an extension, which `-ne` disables).

### 3.4 Extension, Skill, Template, Theme, Context, & MCP Suppression
Verified in `src/cli/args.ts` and `src/main.ts` lines 860–873:

- `--no-extensions` (`-ne`): Disables all discovered user/project extensions **and** all built-in extensions (`builtin:mcp`, `builtin:codemode`, `builtin:tool-search`, `builtin:llama.cpp`).
- `--no-mcp`: Explicitly disables built-in MCP support (no servers connect, no `mcp__*` tools).
- `--no-skills` (`-ns`): Disables discovered and configured skills.
- `--no-prompt-templates` (`-np`): Disables prompt template discovery.
- `--no-themes`: Disables theme discovery.
- `--no-context-files` (`-nc`): Disables `AGENTS.md` / `CLAUDE.md` discovery (keeps Ask prompt budget predictable and prevents huge project context files from inflating one-off Ask questions).
- `--no-approve` (`-na`): Forces untrusted project state for the invocation so `.pi/settings.json`, `.pi/SYSTEM.md`, `.pi/APPEND_SYSTEM.md`, etc. are never loaded even if the user previously trusted the directory or set `defaultProjectTrust: "always"`.
- Note on `--offline`: **Do not pass `--offline`** if model catalogs/auth refreshes could be needed, or note that `--offline` sets `PI_OFFLINE=1` & `PI_SKIP_VERSION_CHECK=1` (disables startup `pi.dev` checks/catalog refreshes, while LLM provider API calls still work). Not needed for `serve.mjs`.

### 3.5 Structured JSON Schema Output Enforcement
Verified in `docs/cli-integration.md` line 42, `src/cli/args.ts`, `src/core/agent-session.ts`, and `packages/ai/src/types.ts`:

- **Pi does NOT support JSON Schema enforcement on the final assistant response.**
- `docs/cli-integration.md` line 42 states verbatim: *"This is structured event output, not a single JSON result or a constraint on the format of the model’s response."*
- `constrainedSampling: { type: "json_schema" }` in `packages/ai/src/types.ts` applies to **tool call arguments** only, and `examples/extensions/structured-output.ts` is an optional extension example defining a terminating tool — there is no built-in `--json-schema` or `--output-schema` CLI flag.
- **Floorplan implication:** `ENGINES.pi` **must set `structured: false`** in `serve.mjs`. Under `structured: false`:
  - `ask` and `flow` work via instruction-guided JSON parsed by `parseAnswer()` (already handles raw JSON, fenced ` ```json ` blocks, `{...}` extraction, and plain-text fallback).
  - `canChange` becomes `false`, so **Blueprint Change is not offered** when Pi is the active engine (matching `docs/development.md` line 160).

### 3.6 Streaming JSONL Event Schema (`--mode json`)
Verified in `docs/json.md`, `src/modes/print-mode.ts`, `src/modes/json-event.ts`, `docs/message-types.md`, and `docs/cli-integration.md`:

- **Framing:** Strict LF-delimited (`\n`) JSONL on `stdout`; diagnostics/errors go to `stderr` (`docs/json.md` explicitly warns against Node `readline` because of Unicode line/paragraph separators; `serve.mjs` lines 405–413 already splits manually on `\n`).
- **Session header (first record):**
  ```json
  {"type":"session","version":3,"id":"...","timestamp":"...","cwd":"/path"}
  ```
- **Tool execution progress events (`json.md` lines 101–116):**
  - `{"type":"tool_execution_start","toolCallId":"...","toolName":"read","args":{"path":"..."}}`
  - `{"type":"tool_execution_update","toolCallId":"...","toolName":"...","args":{...},"partialResult":{...}}`
  - `{"type":"tool_execution_end","toolCallId":"...","toolName":"...","result":{...},"isError":false}`
  - **Built-in tool names & arg keys (note lowercase & `path`, not `file_path`):**
    - `read`: `{ path, offset?, limit? }`
    - `grep`: `{ pattern, path?, glob? }`
    - `find`: `{ pattern, path?, limit? }`
    - `ls`: `{ path?, limit? }`
    - `bash` (if ever used): `{ command, timeout? }`
- **Assistant completion & error events (`json.md` lines 62–99, `message-types.md` lines 122–145, `cli-integration.md` line 46):**
  - `message_end` with `ev.message?.role === "assistant"`:
    - `ev.message.stopReason`: `"stop" | "length" | "toolUse" | "error" | "aborted" | "deferred"`
    - `ev.message.content`: array of `{ type: "text", text }` / `{ type: "thinking", ... }` / `{ type: "toolCall", ... }`
    - `ev.message.errorMessage`: error text when `stopReason === "error"`
  - `agent_end`: `{ type: "agent_end", messages, willRetry }` (if `willRetry: true`, automatic retry is still pending)
  - `agent_settled`: `{ type: "agent_settled", aborted: boolean }` — terminal end of all automatic retries/turns.
  - **CRITICAL exit-code caveat (`cli-integration.md` line 46 & `print-mode.ts` lines 145–168):** Unlike `-p` text mode, `--mode json` **exits with status `0` even when the final assistant message had `stopReason: "error"` or `"aborted"`** (unless startup threw an error). Therefore `serve.mjs` **must** track the last assistant `message_end` (calling `out.fail(...)` on `stopReason === "error" | "aborted"` and `out.answer(...)` on `agent_settled` when no terminal error occurred), rather than relying on process exit code!

### 3.7 Ephemeral Follow-up Sessions
Verified in `src/main.ts` line 406 and `docs/sessions.md` line 70:

- `--no-session` creates `SessionManager.inMemory(cwd)`, writing nothing to `~/.pi/agent/sessions/`. Because nothing is persisted, `--no-session` runs cannot be resumed via `--session` or `--continue`.
- **Floorplan implication:** Reuse `serve.mjs`'s existing in-memory `convos` map pattern (currently used by `codexRun` in `serve.mjs` lines 357–379) to pass prior `(q, a)` turns in follow-up prompts while keeping user session history clean.

### 3.8 Auth & Rate-Limit Error Strings
Verified in `src/core/agent-session.ts` (lines 606–629), `src/core/auth-guidance.ts`, and `packages/ai/src/utils/retry.ts`:

- **Auth / missing credential errors emitted by Pi:**
  - `No models available. Use /login to log into a provider via OAuth or API key.`
  - `No model selected.\n\nUse /login to log into a provider via OAuth or API key...`
  - `No API key found for <provider>.\n\nUse /login to log into a provider via OAuth or API key...`
  - `Authentication failed for "<provider>". Credentials may have expired or network is unavailable. Run '/login <provider>' to re-authenticate.`
  - `serve.mjs` `failCode()` (`/not logged in|logged out|\/login|log ?in again|sign in|authenticat|unauthori[sz]ed|\b401\b/i`) already matches `/login` and `Authentication failed`, though adding `no api key|no models? (?:available|selected)` improves resilience if messages are truncated.
- **Rate-limit / quota exhaustion errors (`packages/ai/src/utils/retry.ts`):**
  - Retryable errors (Pi retries up to `retry.maxRetries`, default 3, emitting `auto_retry_start` / `auto_retry_end`): `429`, `rate.?limit`, `too many requests`, `overloaded`, `server_busy`, `admission ceiling`, `rate increased too quickly`, `^throttling error:`.
  - Non-retryable quota/plan limits (fail immediately without retry): `insufficient_quota`, `quota exceeded`, `out of budget`, `Monthly usage limit reached`, `Monthly Google AI Ultra allowance reached`, `subscription_sharing_usage_limit_exceeded`, `subscription_sharing_workplace_individual_usage_limit_exceeded`, Z.ai `"code": "1308"`.
  - Adding `insufficient_quota|quota exceeded|out of budget|allowance reached` to `failCode()`'s `rate_limited` regex in `serve.mjs` ensures non-retryable quota errors classify cleanly as `rate_limited`.

---

## Surface 4: Subagent / Parallel Workflow (`SKILL.md` Step 6)

Verified in `/usr/lib/pi-coding-agent/README.md` and `/usr/lib/pi-coding-agent/examples/extensions/subagent/`:

- **Pi has NO built-in subagent tool or parallel agent orchestration.** `README.md` explicitly states: *"Pi ships with powerful defaults but skips features like sub-agents and plan mode."*
- Pi ships an **unloaded, optional example extension** at `/usr/lib/pi-coding-agent/examples/extensions/subagent/` (`index.ts`, `agents.ts`) showing how users can build one by spawning separate `pi --mode json -p --no-session` child processes (up to 8 parallel tasks, 4 concurrent).
- Built-in `codemode` allows parallelizing **tool calls** (`Promise.allSettled` over `tools.*` in QuickJS), not parallel LLM subagent contexts.
- **Floorplan implication:** In stock Pi sessions, `SKILL.md` step 6 (*"split the worksheets across parallel subagents if you have them"*) naturally executes sequentially in the main session (or uses subagents only if the user has installed a subagent extension).
