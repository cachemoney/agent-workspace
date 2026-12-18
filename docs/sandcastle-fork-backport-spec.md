# Sandcastle Fork Backport Specification

**Status:** In progress. Series 1–5 are on `origin/cachemoney/main` (pushed 2026-12-17); series 6 is partly done, series 7–8 are open (§6, §7).  
**Compiled from:** the T3 Code thread [Backport sandcastle changes to fork](t3-thread://v2/ede5e993-a593-48fd-9427-47a1632c4199/8af851cf-b45d-4b9d-9ad1-039571533606): four grilling rounds and the implementation of series 1–4 on 2026-12-16. The run stopped on a usage limit at 2026-12-17 05:46 UTC, minutes after the fourth series was committed.  
**Target repository:** `repositories/sandcastle` (`origin`: `cachemoney/sandcastle`, a fork with issues disabled; upstream: `mattpocock/sandcastle`; base `431582a`, version `0.19.0`)  
**Working branch:** `cachemoney/main`, seven commits on top of `main`. `main` mirrors upstream.  
**Source of the changes:** `~/Work/research/misc/repositories/picture-book-studio` (pbs) at `698d62b`, file `.sandcastle/main.mts` (blob `87e2599`, 659 lines), and `~/Work/research/misc/.sandcastle/submodule-worktrees.py`.  
**Last checked:** 2026-12-17, against git, the fork's source, the full-suite logs, one `verify` world and the thread. A claim marked *(recorded)* comes from the thread's account and was not re-run.

---

## 1. Overview, Destination & Invariants

### 1.1 Destination

pbs's `.sandcastle/main.mts` had grown far beyond the stock `parallel-planner-with-review` template it was init'd from (npm `0.14.0`), partly to work around gaps in Sandcastle itself. The fork takes those changes over so that:

1. Sandcastle runs in a repo that is a git submodule (pbs is one) with no scaffold-side workaround.
2. `opencode run` works in a native sandbox without a `bin/opencode` shim.
3. The generic improvements land in the stock template and in `init`, where every agent and every sandbox provider benefit.
4. What is specific to OpenCode in a native sandbox lives in a fork-owned init template, `parallel-planner-with-review-opencode`.

Two corrections to the original premise shaped the work:

- The `main.mts` at pbs `HEAD` (blob `690b430`, 403 lines) does not contain the submodule support. Commit `cce6faa` rewrote the file back to the Nov 24 version and PR #75 carried that into `main`. The real source is `698d62b:.sandcastle/main.mts`.
- Upstream had already taken care of the OpenCode v1 → v2 session commands (ADR 0022), the planner and merger skipping install hooks, and the review and merge gating. Those were kept as upstream's, not back-ported.

### 1.2 Invariants

Every series preserves these, from [ADR 0025](../repositories/sandcastle/docs/adr/0025-fork-changes-are-a-patch-stack.md) and the fork's `AGENTS.md`:

- **`main` mirrors upstream.** It is only ever fast-forwarded to `mattpocock/sandcastle` `main`. No fork commit lands on it.
- **A patch stack.** Fork changes live on `cachemoney/main` as small commits, one concern each, rebased onto `main` at each sync, so a rebase conflict stays inside one commit whose purpose is known.
- **New files before edits.** A change prefers a new file to an edit of an upstream file.
- **Fork-owned scaffolding.** Scaffolding that holds for one agent or one kind of sandbox provider goes in a fork-owned init template. The stock templates take only changes that hold for every agent and every provider.
- **Library before template.** Where the pbs template works around a library gap, the library is fixed and the workaround deleted.
- **No personal values.** Nothing in the fork names a model, a repo or a coding standard of the owner. Models come from `init`; `GH_REPO` comes from the repo's `origin` remote.
- **The superproject is out of bounds.** Sandcastle never writes to it: no staging of a new submodule commit, no `--recurse-submodules`.
- **The fork's contribution rules.** `npm run typecheck`, `npm test`, `npm run lint` (the ratchet reports none new), a changeset in `.changeset`, and user docs that pass the five checks without growing an allowlist; then the `verify` skill (`.agents/skills/verify`) on each agent × sandbox pair the change touches.
- **Pushing.** `cachemoney/main` is pushed after each green series, with `--force-with-lease` after a rebase. `main` is never pushed to anything but upstream's own tip.

### 1.3 Long-Lived Fork Strategy

The fork is not an attempt to merge upstream. It is synced by rebase, and releases are published from `cachemoney/main` under the fork's own name, `@cachemoney/sandcastle`. The source keeps upstream's package name, `@ai-hero/sandcastle`, and a host repo installs a fork release under that name with an npm alias (`"@ai-hero/sandcastle": "npm:@cachemoney/sandcastle@<version>"`), so no import changes. Versions are prereleases of the next patch above the upstream version they are based on (`0.19.1-cachemoney.0`), made with changesets' prerelease mode. See [ADR 0027](../repositories/sandcastle/docs/adr/0027-fork-publishes-under-its-own-name.md).

---

## 2. Canonical Domain Vocabulary

Recorded in the fork's [GLOSSARY.md](../repositories/sandcastle/GLOSSARY.md) in commit `d56d0e0`, in its existing format:

| Term | Definition | Avoid |
|---|---|---|
| **upstream** | `mattpocock/sandcastle` | "original" (it also named the fork) |
| **fork** | `cachemoney/sandcastle` | "original" |
| **Host repo** | The git repository on the host that Sandcastle works in: the one holding the config directory, whose active branch is the target branch. | "project", "working copy", "repo" alone when the sandbox's copy could be meant |
| **Absorbed submodule** | A host repo that is a git submodule of another repository (its superproject) and keeps its history in the superproject's `.git` directory rather than its own. It is a host repo like any other to Sandcastle. | "submodule" on its own (ambiguous between the host repo being one and containing some), "nested repo" |

A host repo that _contains_ submodules is a different problem (Series 8) and has no term of its own yet.

---

## 3. Inventory: the 17 Changes and Where Each One Goes

pbs's changes against stock `0.14.0`, from `.tmp/sandcastle-backport/findings.md`, with the home agreed in the grilling rounds:

| # | Change in pbs | Upstream `0.19.0` | Home in the fork | Status |
|---|---|---|---|---|
| 1 | Absorbed-submodule shim: `prepareSandcastleHost` creates a temporary linked worktree as `cwd`, fast-forward-only sync, log copy-back, cleanup (about 170 lines) | Not handled | Library, Series 1 | Done, `a9652ca` |
| 2 | Host repo _has_ submodules: `submodule-worktrees.py` host hook | Not handled | Library feature, Series 8 | Open |
| 3 | `bin/opencode` shim: v1 `export`/`import` → v2 `session export`/`session import` | Done upstream (ADR 0022) | Dropped | — |
| 4 | Shim: `--standalone` on the in-sandbox `opencode run` | Not done for `run` | Library, Series 2 | Done, `410ed85` |
| 5 | Mount `~/.config/opencode` plus `XDG_CONFIG_HOME`; read-only mount of mise installs | Not done | `opencode()`'s `config` option, nothing mounted; the mise mount is a documented opt-in. Series 4 | Done, `24a1620` |
| 6 | `npm install --no-audit --no-fund --prefer-offline`; `timeoutMs: 300_000` | `timeoutMs` exists, default 60 s | Stock template and `init` (Series 3); `--prefer-offline` in the new template (Series 4) | Done, `9e17912` and `24a1620` |
| 7 | Share the host npm cache (`~/.npm`, read-write in every sandbox) | Not done | A sandbox-only cache, in the new template (Series 4) | Done, `24a1620` |
| 8 | `GH_REPO` pinned in the sandbox env | Not done | An optional `.sandcastle/.env` key, pre-filled by `init` (Series 3) | Done, `9e17912` |
| 9 | `copyToWorktreeMs: 180_000` | Option exists, default 60 s | Default raised to 180 s (Series 3) | Done, `9e17912` |
| 10 | `preflightModels()` | n/a | New template (Series 4) | Done, `24a1620` |
| 11 | `runName(role)` | `AgentProvider` has `name` only | New template (Series 4) | Done, `24a1620` |
| 12 | `MODELS` per role; `PlanIssue` type | `init` writes one `opencode(<model>)` | `MODELS` filled from `--model` through a `{{MODEL}}` template argument; the `PlanIssue` alias dropped. Series 4 | Done, `24a1620` |
| 13 | Runtime pick `darwin ? seatbelt() : bwrap()` | `init` writes one provider | New template (Series 4) | Done, `24a1620` |
| 14 | Planner and merger skip install hooks | Done upstream | Keep upstream's | — |
| 15 | Review and merge gating | Improved upstream (`isAheadOfHead`) | Keep upstream's | — |
| 16 | `review-prompt.md` uses `git diff --stat` plus per-path inspection (Linux arg-length limit) | Unchanged since `0.14.0` | Dropped during Series 3: all seven providers pass the prompt on stdin at this HEAD, so the stated reason is gone | Dropped |
| 17 | `CODING_STANDARDS.md` (+300 lines), personal model IDs, the `GH_REPO` value | Project content | Not back-ported. The new template ships its own 27-line `CODING_STANDARDS.md` | — |

---

## 4. Decisions

### 4.1 Recorded as ADRs

On `cachemoney/main`, commit `5694f10`, numbered after upstream's latest:

| ADR | Decision |
|---|---|
| [0025](../repositories/sandcastle/docs/adr/0025-fork-changes-are-a-patch-stack.md) | Fork changes are a patch stack that rebases onto upstream |
| [0026](../repositories/sandcastle/docs/adr/0026-absorbed-submodule-is-a-host-repo.md) | An absorbed submodule is a host repo: one shared `.git` reader with a structural validation rule |
| [0027](../repositories/sandcastle/docs/adr/0027-fork-publishes-under-its-own-name.md) | The fork publishes under its own name and is installed under upstream's |
| [0028](../repositories/sandcastle/docs/adr/0028-opencode-run-standalone-on-v2.md) | `opencode run` runs standalone on OpenCode v2, and the version probe is cached per sandbox (revises ADR 0022) |

### 4.2 Settled in the Grilling Rounds, Not in an ADR

- **Scope order.** The host repo _being_ an absorbed submodule comes first; a host repo _having_ submodules is a larger feature that `misc` depends on. (Round 1, Q2)
- **Running in the checkout itself.** With the library fix, planner and merger see uncommitted changes, and merges land on the submodule's checked-out branch, so the superproject shows a new submodule commit. That is Sandcastle's normal head-strategy behaviour. (Round 2, Q2)
- **Structural validation only.** An absorbed submodule is recognized by its layout. Cross-checking the superproject's `.gitmodules` and index was rejected. (Round 2, Q3; ADR 0026)
- **`--standalone` with no option.** There is no escape hatch short of pinning OpenCode v1. (Round 2, Q4; ADR 0028)
- **OpenCode config without a mount.** The host's `opencode.json` is passed through `opencode()`'s existing `config` option; a read-only mount is the fallback. *(recorded: confirmed live on v2.5.1)* (Round 2, Q5)
- **A sandbox-only npm cache,** `~/.cache/sandcastle/npm`, shared by sandboxes and never read by the host. (Round 2, Q6)
- **Two homes for the template changes.** A new template, `parallel-planner-with-review-opencode`, holds the OpenCode-only and native-sandbox-only parts; the generic parts go into the stock template and `init` as separate small commits. (Round 2, Q7)
- **`GH_REPO` as an `.env` key,** documented in the generated `.env.example` and pre-filled by `init` when the `origin` remote parses to `owner/repo`. (Round 2, Q8)
- **Submodules in worktrees are a library feature,** not a host hook; shipping the hook inside the new template is the fallback if the feature proves too invasive. (Round 2, Q10)
- **`init` refuses choices a template is not written for,** and fills all four `MODELS` roles from `--model`. (Round 3, Q3)
- **Native options stay in the template.** `bwrap()`, `seatbelt()` and the stock templates keep upstream's behaviour. (Round 3, Q4)
- **Populating submodules is automatic,** with no option. (Round 3, Q5; the rules are in §7.4)
- **Commits made inside a submodule are rescued before cleanup.** (Round 3, Q6; §7.4)
- **Publishing is by hand,** from `cachemoney/main`, by the owner. (Round 3, Q7)
- **Verification needs a key from the owner:** `OPENCODE_API_KEY` in the fork's `.sandcastle/.env`. Until then the OpenCode × bwrap claims are reported UNVERIFIABLE. (Round 3, Q8)
- **pbs stays on upstream's package for now.** Moving it onto the fork's package and the new template is a separate, later task. (Round 3, Q9)
- **The restore of pbs's `main.mts`** goes on pbs `main` and is pushed; the superproject's submodule commit is left to the owner. (Round 1, Q1; Round 4, Q5)
- **Assumed unless objected to,** and not objected to: the Windows git overlay (`src/mountUtils.ts`) keeps its linked-worktree assumption; the `bin/opencode` shim is not carried into the new template.

---

## 5. Implementation Plan and Status

Each series is its own set of commits and is green on its targeted checks before the next starts. The plan listed eight series; the publish script (planned as series 5) landed with series 2, and the review-prompt `--stat` change (planned in series 3) was dropped.

The stack on `cachemoney/main`, bottom to top:

```text
d56d0e0  docs: define host repo and absorbed submodule in the glossary
5694f10  docs: record the fork's decisions as ADRs 0025-0028
a9652ca  fix: an absorbed submodule is a host repo                 (series 1)
410ed85  fix: opencode run is standalone on OpenCode v2             (series 2)
9ad2e73  chore: publish-fork publishes under the fork's own name    (series 5)
9e17912  feat: init gives the install hook time, and names the repo for gh (series 3)
24a1620  feat: an init template for OpenCode in a native sandbox    (series 4)
```

The five code commits (`5694f10..24a1620`) touch 44 files, +2442 and −289.

| Series | Scope | Commit | Status |
|---|---|---|---|
| 1 | Absorbed submodules | `a9652ca` | Pushed |
| 2 | Standalone `opencode run` on v2 | `410ed85` | Pushed |
| 5 | `scripts/publish-fork.ts` | `9ad2e73` | Pushed |
| 3 | Generic fixes in the stock template and `init` | `9e17912` | Pushed |
| 4 | New template `parallel-planner-with-review-opencode` | `24a1620` | Pushed |
| 6 | Checks | — | Partial (§6) |
| 7 | Restore pbs's `main.mts` | — | Not started (§7.3) |
| 8 | Submodules in worktrees | — | Not started (§7.4) |

### 5.1 Series 1: An Absorbed Submodule Is a Host Repo (`a9652ca`)

- **New `src/gitLayout.ts`,** the one `.git` reader. `readGitLayout(dir)` returns a `GitLayout`: a discriminated union of `DirectoryLayout`, `LinkedWorktreeLayout` and `AbsorbedSubmoduleLayout`, each carrying its git dir and common dir.
- **The four existing readers use it** and no longer parse a pointer themselves: `resolveGitDirPins` (`src/hostGitDir.ts`), `resolveGitMounts` (`src/SandboxFactory.ts`), `gitDirsOf` (`src/gitMountsAtStart.ts`) and `controlPathsOf` (`src/protectGitMounts.ts`). `src/hostGit.ts` takes the pins from the new shape.
- **The validation rule** (ADR 0026): the pointer's target exists as a directory, has no `commondir` file of its own, lies under the `modules` directory of a `.git` directory, and holds a `HEAD`. Anything else is refused as before. The full suite corrected the rule mid-series: git names an absorbed submodule's git dir after its _full path_ in the superproject (`.git/modules/repositories/sandcastle`), not directly under `modules`.
- **Tests:** `tests/absorbedSubmodule.test.ts`, end to end on a real temporary absorbed submodule through the public API: the fixture, worktrees of its own registered under its git dir, reuse of a worktree, the git dir at a nested path, refusals, protected mounts, merge-to-head and the head strategy *(the case list of seven is recorded)*. One legacy unit test in `src/resolveGitVolumeMounts.test.ts` fed a worktree admin dir with no `commondir`, which git never produces; its fixture was made a faithful worktree rather than loosening the reader.
- **Docs and changeset:** an aside in `docs/guide/where-commits-land.md`; `.changeset/absorbed-submodule-is-a-host-repo.md` (patch).
- **What Sandcastle writes into an absorbed submodule's git dir.** The same as into any common dir, each file created if missing so it can be mounted read-only (`src/protectGitMounts.ts`): a `commondir` holding `./`, an empty `config.worktree`, and the `hooks` and `info` dirs. A `commondir` that names the git dir itself still reads as an absorbed submodule (`src/gitLayout.ts`), so later runs are not refused.
- **Not covered:** the Windows git overlay (`src/mountUtils.ts`).

### 5.2 Series 2: Standalone `opencode run` on OpenCode v2 (`410ed85`)

- **`opencode()` reads `opencode --version` once per sandbox** and adds `--standalone` to `opencode run` when the major version is 2 or later. v1 has no such flag and its command is unchanged. The session commands share that one reading (ADR 0028).
- **A provider hook.** `AgentProvider` gains an optional `prepareSandbox(handle)`, which Sandcastle calls before an iteration, and `buildPrintCommand()` now receives the sandbox. `src/Orchestrator.ts` calls the hook where the sandbox handle is in scope.
- **Tests:** `tests/opencodeRunStandalone.test.ts`: runs standalone on v2; leaves v1's command as it was; reads the version once per sandbox however many iterations run; keeps `extraArgs` after the flag; shares that one reading with session capture; gets the flag through `run()` too. `tests/printPromptStdin.test.ts` excludes the version probe from its count of agent commands.
- **Docs and changeset:** the `opencode()` entry and the interface blocks in `docs/guide/agent-provider-api.md`; `api-report/index.api.md` regenerated; `.changeset/opencode-run-standalone-on-v2.md` (patch).

### 5.3 Series 5: `scripts/publish-fork.ts` (`9ad2e73`)

- Typed TypeScript run through tsx, in the house style, and listed in `scripts/tsconfig.json`.
- Builds, stages what `npm pack` would put in the package, publishes the staging directory without running lifecycle scripts (the `prepare` script is husky, not a build), and rewrites two fields in the staged `package.json`: `name` to `@cachemoney/sandcastle` and `repository` to the fork's own repo. Nothing in the checkout changes.
- Flags: `--dry-run` (everything but the publish) and `--skip-build`. A version without the `-cachemoney.` prerelease tag is refused, as it would be a fork release under a version number upstream may use. It is run from `cachemoney/main`.
- [ADR 0027](../repositories/sandcastle/docs/adr/0027-fork-publishes-under-its-own-name.md) was updated to say both. A dry-run rehearsal was clean *(recorded)*.
- No release has been published. The plan named this file `publish-fork.mjs`; it is `.ts`.

### 5.4 Series 3: Generic Fixes in the Stock Template and `init` (`9e17912`)

- **Install hook.** The stock `parallel-planner-with-review` template writes its hook as `{ command: "npm install", timeoutMs: 300_000 }`, and `init` keeps the timeout while it writes in the package manager's install command. With npm that command is `npm install --no-audit --no-fund`.
- **`GH_REPO`.** The `.env.example` that `init` writes for GitHub Issues gains `GH_REPO`, filled from the repo's `origin` remote. The lookup goes through `hostGit()`, the hardened choke point for every host-side git call (the ratchet's `raw-git-spawn` rule).
- **Copy timeout.** The default of `timeouts.copyToWorktreeMs` rises from 60 s to 180 s (`src/CopyToWorktree.ts`).
- **Lint debt paid on the way:** `import.meta.dirname` replaces `fileURLToPath` in `src/InitService.ts`, removing an import and two debt items.
- **Tests:** `tests/initPackageManager.test.ts` (the timeout surviving the rewrite, the `GH_REPO` pre-fill for each remote-URL form), `tests/parallelPlannerTemplates.test.ts`, `tests/printPromptStdin.test.ts` and `src/InitService.test.ts` move with the change.
- **Docs and changeset:** `docs/guide/cli.md`, `config-directory.md`, `environment-variables.md` (a `GH_REPO` entry beside `GH_HOST`), `run.md` (the new default) and `urls.json`; `.changeset/init-install-hook-and-gh-repo.md` (patch).

### 5.5 Series 4: `parallel-planner-with-review-opencode` (`24a1620`)

- **New template** in `src/templates/parallel-planner-with-review-opencode/`: `template.json`, `main.mts` (300 lines, at the ratchet's limit), four prompts copied verbatim from the stock template (ADR 0009: a template may import only `@ai-hero/sandcastle` and third-party packages, and shares no code), and a 27-line `CODING_STANDARDS.md`.
- **`MODELS`** declares planner, implementer, reviewer and merger, each `"{{MODEL}}"`; `init` replaces the argument with its `--model`. `runName(role)` gives each run a name of role, model and start time.
- **OpenCode config without a mount.** The host's `opencode.json` (`$XDG_CONFIG_HOME`, else `~/.config/opencode/opencode.json`) is read, stripped of `model` and `default_agent`, which Sandcastle sets itself, and passed through `opencode()`'s `config` option.
- **A sandbox-only npm cache,** `~/.cache/sandcastle/npm`, set with `npm_config_cache` and mounted at the same path. It is not the host's `~/.npm`, which a sandbox could write to through its mount.
- **Hooks.** `npm install --no-audit --no-fund --prefer-offline` with `timeoutMs: 300_000`, only for worktree phases; `copyToWorktree: ["node_modules"]`.
- **Sandbox.** `seatbelt(options)` on macOS, `bwrap(options)` on Linux and WSL2. Neither falls back to running the agent unsandboxed.
- **Preflight.** `preflightModels()` asks each distinct model to reply "OK" once, with `opencode --standalone run --model <model>` on a throwaway XDG data and state home, 60 s per model, before any work starts. A failed role aborts the run.
- **Pipeline.** Plan with `Output.object({ tag: "plan" })`; then one sandbox per issue (`createSandbox`) for implement and review; then one merger run. Review and merge are gated by `isAheadOfHead`, upstream's rule.
- **`init`.** The template's registry entry declares what it is written for (`fixed`: agent `opencode`, sandboxes `bwrap` and `seatbelt`, issue tracker `github-issues`). `checkTemplateChoices` refuses any other `--agent`, `--sandbox` or issue tracker, naming what the template takes. `{{MODEL}}` is a template argument.
- **Tests:** `src/InitService.test.ts` (the model reaching every role, the template keeping its own agent and sandbox, each refusal) and `tests/initPackageManager.test.ts` (the every-combination enumeration honors what a template is written for).
- **Docs and changeset:** `docs/guide/cli.md` (`--template`), `loops-tasks-and-timeouts.md` (the template table), `kinds-of-sandbox.md` (the mise install mount as a documented opt-in, since the toolchain resolver follows symlinks, not wrapper scripts); `.changeset/opencode-native-planner-template.md` (minor).
- Nothing in the repo type-checks templates. This one was type-checked against `src/` with a throwaway tsconfig *(recorded)*.

---

## 6. Verification Record

### 6.1 What Has Been Run

- **Per series, before each commit** *(recorded)*: `npm run typecheck` clean; `npm run lint` reporting none new; the series' targeted test files green; the six docs checks green in the main checkout.
- **Full suite on the Series 1 commit** *(recorded)*: 3292 passed, 25 failed in 3 files.
- **Full suite on the branch head `24a1620`, in the worktree** (2026-12-16, log `/tmp/opencode/sandcastle-full-test-branch.log`): 164 test files passed and 3 failed; 3309 tests passed, 25 failed, 135 skipped; 322 s. It finished after the run that started it had stopped.
- **`npm run typecheck` and `npm run lint`, in the main checkout** (2026-12-17): both exit 0. The ratchets report none new: 3 typecheck violations, 45 test, 659 lint, all in the baseline.
- **`npm test`, in the main checkout on the branch head** (2026-12-17, Node v26.14.0, log `/tmp/opencode/sandcastle-full-test-main.log`): exit 1. 164 test files passed and 3 failed, 6 skipped; 3315 tests passed, 19 failed, 135 skipped; 337 s.

No failure points at a fork commit. The 19 of the last run:

| File | Failures | Cause | Evidence |
|---|---|---|---|
| `tests/stdinPipeErrors.test.ts` | 15 | Node 26. The tsx loader prints that `module.register()` is deprecated on stderr, and these tests assert an empty stderr | All 15 pass under Node v22.23.5, a version CI runs (`ci.yml`: 22 and 24) |
| `tests/bwrap-toolchain.test.ts` | 3 | This machine. A second `claude` sits in `/usr/bin`, which is on the tests' `PATH`, so `init` finds a CLI the sandbox can run and rightly does not warn | The same 3 fail on upstream `main` (`431582a`) on this machine, 2026-12-17 |
| `tests/bwrap.test.ts` | 1 | Load. "rejects exec with sudo…" timed out at 5000 ms while creating a sandbox | The file passes alone, 12 of 12, that test in 538 ms |

The worktree run's 7 failures in `scripts/docs-examples.test.ts` do not appear in the main checkout: they were the worktree's `node_modules` symlink, which put the check's cache outside its `rootDir`.

### 6.2 What Has Not Been Run

- **Everything that needs a working OpenCode credential** (§6.3): `run()` with `opencode()` in `bwrap()`, which is the proof of series 2; `run()` and `createWorktree()` in an absorbed submodule; the new template's preflight and loop; the config passthrough. OpenCode rejects the key in `repositories/sandcastle/.sandcastle/.env` today. `.sandcastle/setup-verify-keys.sh` is the wizard that writes the file.
- **The whole suite under a Node version CI runs.** Under Node 22 only the two files above were run.
- **A live run of the new template** against a real repo and the GitHub issue tracker.

Until the first of these runs, series 2 is covered by unit tests with a fake CLI and is UNVERIFIED end to end.

### 6.3 The `verify` World of 2026-12-17

World `20261218-034210-fa12`, built from `24a1620`. Ledger: `CLEAN`. Evidence kept in `/tmp/sandcastle-verify/20261218-034210-fa12` (`LEDGER-1.md`, `logs/`, `observed.jsonl`). `doctor` found bwrap and podman ready, and `docker info` failing on this machine.

| Claim | Entry point | Verdict | Evidence |
|---|---|---|---|
| Series 1: an absorbed submodule is a host repo | `createSandbox()` with `bwrap()`, from a script in a checkout whose `.git` points at `<superproject>/.git/modules/world` | **VERIFIED**, no agent | The worktree is registered under that git dir. Inside the sandbox `git rev-parse` names the admin dir as git dir and the module git dir as common dir. The module git dir's `config` and `hooks/`, and the worktree's `.git` pointer, are read-only (`Read-only file system`); the worktree and `objects/` are writable. `<superproject>/.git` shows only `modules`: its `HEAD` and `config` are absent, by relative path too, and no file of the superproject's own changed. A clean worktree is removed on `close()`, a dirty one is kept, and the branch remains. |
| Series 4: `init` scaffolds the new template | `sandcastle init --template parallel-planner-with-review-opencode --agent opencode --model opencode/big-pickle --sandbox bwrap --issue-tracker github-issues --create-label false --build-image false --install-template-deps false` | **VERIFIED** | Exit 0. `.sandcastle/main.ts` has four roles on the model and no `{{MODEL}}` left; `.env.example` has the `GH_REPO` entry. `--agent codex` and `--sandbox docker` each exit 1, naming what the template takes. |
| Series 2: standalone `opencode run` on v2 | `run()` with `opencode("opencode/big-pickle")` and `bwrap()`, head strategy | **UNVERIFIABLE**, credential | `opencode exited with code 1: Reconnect OpenCode Console to continue.` The same call fails the same way without Sandcastle, with and without `--standalone`, on an isolated home. The sandbox side held: `[verify] observed bwrap:3341018 (host toolchain, opencode): env ok`, and the ledger's env section shows only the declared `OPENCODE_API_KEY` reached the sandbox. |

---

## 7. Open Work

### 7.1 Push the Branch: Done

`cachemoney/main` was pushed to `origin` on 2026-12-17 and now tracks `origin/cachemoney/main`. The workspace's submodule pin points at `24a1620` (commit `6f505e5`) and `.gitmodules` names the fork, so a clone of the workspace resolves it.

### 7.2 Series 6: Checks

1. Done 2026-12-17: `npm run typecheck`, `npm run lint` and `npm test` in the main checkout (§6.1).
2. Done 2026-12-17: every failure of that run is traced to this machine's Node version, its `/usr/bin/claude`, or load (§6.1). None is the fork's.
3. Done as far as the credential allows, 2026-12-17: one world, three claims, verdicts in §6.3.
4. Open: the claims that need a working OpenCode credential (§6.2). Reconnect the OpenCode Console, or provide a key OpenCode accepts, then make a new world for them.

### 7.3 Series 7: Restore pbs's `main.mts`

The agreement is to restore `698d62b`'s `.sandcastle/main.mts` verbatim, as its own commit on pbs `main`, and push it. Three facts stand in the way, checked 2026-12-17:

- pbs's local `main` is 15 commits behind `origin/main` and its working tree is clean.
- `origin/main` changed `.sandcastle/main.mts` on 2026-12-07 (`fa457e1`): it is the Nov 24 file (403 lines) plus a host `PATH` filter (423 lines, blob `285824a`). The filter drops `PATH` entries inside the repo, such as `<repo>/node_modules/.bin` added by `npm run`, before putting the `bin/opencode` shim first.
- The filter's stated reason is a Sandcastle behaviour: the bwrap and seatbelt providers scan `PATH` once at sandbox creation and freeze a read-only bind mount for every symlinked package root in each `PATH` directory. If `npm install` inside the sandbox later prunes a package, later commands fail with `bwrap: Can't find source path`.

So a verbatim restore on top of `origin/main` would silently drop that fix, and `698d62b` predates it by five days. **Decision needed** before any restore:

- (a) Fast-forward pbs `main`, restore `698d62b` and re-apply the `PATH` filter on top. Keeps both.
- (b) Restore `698d62b` verbatim, as agreed, and accept that the filter is lost.
- (c) Skip the restore: move pbs onto the fork's package and the new template now, and delete the shim, since the fork makes both of its jobs unnecessary. This was deferred as a later task in Round 3, Q9.

Whichever is chosen, the frozen-bind-mount behaviour in the filter's comment is a library issue of the same kind as series 1 and 2 fixed. **Decision needed:** fold it into series 8, give it its own series, or leave it.

### 7.4 Series 8: Submodules in Worktrees

The host repo _has_ submodules. Git keeps each submodule's repository under the parent's `.git/modules/<name>`, and that git dir is shared by every linked worktree, so `git submodule update` in a worktree rewrites the shared module's `core.worktree`. When Sandcastle deletes the worktree, the main checkout's submodule points at a directory that no longer exists. `~/Work/research/misc/.sandcastle/submodule-worktrees.py` is the host hook that works around it today, and `misc` depends on it.

Rules agreed in the grilling rounds:

- It is a library feature for any bind-mount provider (`bwrap`, `seatbelt`, `docker`, `podman`), with no option. The fallback, if it proves too invasive, is to ship the Python hook inside the new template.
- **A new worktree** gets each initialized submodule checked out as a linked worktree of its module git dir, at the pinned commit.
- **A reused worktree** is moved to the pinned commit when clean, and left alone with a warning when dirty, as ADR 0003 does for the worktree itself.
- **Submodules not initialized in the main checkout** are left for the agent, with a log line.
- **The shared git dir is left usable:** `core.worktree` in the module git dir is repaired when an earlier run left it pointing at a deleted worktree, and the submodule is marked so `git submodule update` skips it.
- **Mounts.** Each submodule's git dir is mounted and protected, the layer series 1 touched: `SandboxFactory.resolveGitMounts`, `gitMountsAtStart.gitDirsOf` and `protectGitMounts.controlPathsOf`. That is why series 1 went first.
- **Cleanup.** Worktree removal removes the submodule worktrees. Before removing one whose `HEAD` is past the pinned commit, or that is dirty, Sandcastle creates a branch in its module git dir, `sandcastle/submodule/<worktree>-<name>`, and logs the name, because a linked worktree on a detached `HEAD` holds commits no ref protects.

It needs its own ADR (ADR 0026 names it as its own decision), a glossary term if one is missing, a changeset, a user-docs home, and tests on a real temporary superproject with a submodule, through the public API.

### 7.5 Housekeeping

- Remove the verification worktree `.tmp/sandcastle-backport/wt-series1` (`git -C repositories/sandcastle worktree remove .tmp/sandcastle-backport/wt-series1` run from the workspace root, after checking it is still clean). It is detached at `24a1620` and shares `node_modules` with the main checkout through a symlink.
- `.tmp/sandcastle-backport/` also holds `findings.md`, the extracted `pbs-main.fullest.mts`, and three diffs; keep them until series 7 is settled.
- `/tmp/opencode/sandcastle-full-test-*.log` are the four full-suite logs; the `sc-*.log` files beside them are the single-file runs and the verify runs of 2026-12-17.

### 7.6 Follow-Ups in the Fork

- **The verify skill's feature map does not know the new template.** `.agents/skills/verify/features/init.md` lists the `--template` and `--sandbox` values without `parallel-planner-with-review-opencode`, `bwrap` and `seatbelt`. Add them on `cachemoney/main`.
- **The key file now exists.** `repositories/sandcastle/.sandcastle/.env` holds `OPENCODE_API_KEY` (git-ignored, mode 600), which OpenCode rejects at the time of writing.

---

## 8. Out of Scope

- **A first release.** The owner runs `scripts/publish-fork.ts` when the checks pass; it needs an npm login and the `@cachemoney` scope. Publishing cannot be undone.
- **pbs on the fork's package.** Changing its `package.json` and `.sandcastle/` to the fork's release and the new template is a later task (§7.3, option c, would pull it in).
- **The Windows git overlay** for absorbed submodules.
- **`CODING_STANDARDS.md` content, personal model IDs and the `GH_REPO` value.** They stay in each host repo.
- **Upstream PRs.** Nothing here is proposed to `mattpocock/sandcastle`.

---

## 9. Resuming

- **Branch and commits:** `repositories/sandcastle`, `cachemoney/main`, §5.
- **Decisions:** ADRs 0025–0028 in `repositories/sandcastle/docs/adr/`, the terms in `repositories/sandcastle/GLOSSARY.md`, and §4.2 here.
- **Research:** `.tmp/sandcastle-backport/findings.md` (git-ignored), the thread linked above, and upstream's own `docs/agents/*.md`.
- **Commands, from `repositories/sandcastle`:** `npm run typecheck`, `npm run lint`, `npm test` (about five and a half minutes for the full suite on this machine), and the `verify` skill in `.agents/skills/verify`.
- **Next:** §7.2, step 4, once a working OpenCode credential exists. Series 7 waits on a decision; series 8 can start now.
