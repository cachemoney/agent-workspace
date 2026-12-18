# Sandcastle Fork Backport Specification

**Status:** Complete for fork distribution & upstream sync. Series 1–5, 8, and 9 plus the GitHub distribution, upstream sync, and `Fork CI` workflow (`f551b16..6409b14`) are on `origin/cachemoney/main` (`6409b14`, pushed 2026-12-18). `Fork CI` run `50383365211` passed Linux (Node 22 + Node 24, real `bwrap`, `bwrapContainer`, `coverage:floor` 83.36%) and auto-updated `origin/cachemoney/dist` (`085e0ff`); release tag `v0.20.0-cachemoney.1` is pushed and live-verified via `npm install github:cachemoney/sandcastle#v0.20.0-cachemoney.1`. Series 7 (§7.3) and the root-workspace ADR 0004 decision (§7.7) remain open.  
**Compiled from:** the T3 Code thread [Backport sandcastle changes to fork](t3-thread://v2/ede5e993-a593-48fd-9427-47a1632c4199/8af851cf-b45d-4b9d-9ad1-039571533606): four grilling rounds and the implementation of series 1–4 on 2026-12-16. The run stopped on a usage limit at 2026-12-17 05:46 UTC, minutes after the fourth series was committed.  
**Target repository:** `repositories/sandcastle` (`origin`: `cachemoney/sandcastle`, a fork with issues disabled; upstream: `mattpocock/sandcastle`; base `2581ce9`, upstream `0.20.0`, latest fork tag `v0.20.0-cachemoney.1`)  
**Working branch:** `cachemoney/main`, seventeen commits on top of `main` (`905237e..6409b14`). `main` mirrors upstream.  
**Source of the changes:** `~/Work/research/misc/repositories/picture-book-studio` (pbs) at `698d62b`, file `.sandcastle/main.mts` (blob `87e2599`, 659 lines), and `~/Work/research/misc/.sandcastle/submodule-worktrees.py`.  
**Last checked:** 2026-12-18 (on `6409b14` / `v0.20.0-cachemoney.1`), against git, `Fork CI` run `50383365211` (Ubuntu Linux Node 22 + Node 24 with real `bwrap` and `update-dist`), local macOS `npx tsx scripts/sync-upstream.ts --check-only` (`1727 passed, 143 skipped, 0 failed`), live `npm install github:cachemoney/sandcastle#v0.20.0-cachemoney.1`, and `seatbelt()` `verify` world `20261218-193227-8c50` (`79f155d`), plus the prior pre-rebase Linux runs and `verify` worlds. A claim marked *(recorded)* comes from the thread's account and was not re-run.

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

The fork is not an attempt to merge upstream. It is synced by rebase via `scripts/sync-upstream.ts` and distributed directly from GitHub (no public npm registry publishing). The source on `cachemoney/main` keeps upstream's package name (`@ai-hero/sandcastle`) and leaves `package.json` and `CHANGELOG.md` identical to upstream `main`, eliminating version/changelog rebase conflicts. `scripts/release-fork.ts` builds `dist/` with a fork version derived from upstream's `package.json#version` (`<upstreamVersion>-cachemoney.<n>` for tagged releases, `<upstreamVersion>-cachemoney.dev.<sha>` for rolling builds), stages the `npm pack` files with a manifest that strips `scripts` and `devDependencies`, and commits them to an orphan `cachemoney/dist` branch (plus optional annotated tags such as `v0.20.0-cachemoney.1`). Host repos install directly via `"@ai-hero/sandcastle": "github:cachemoney/sandcastle#v0.20.0-cachemoney.1"` (pinned) or `"github:cachemoney/sandcastle#cachemoney/dist"` (rolling). `.github/workflows/fork-ci.yml` verifies Linux (`bwrap`) and updates `cachemoney/dist` on green pushes to `cachemoney/main`. See [ADR 0027](../repositories/sandcastle/docs/adr/0027-fork-distributes-from-github.md).

---

## 2. Canonical Domain Vocabulary

Recorded in the fork's [GLOSSARY.md](../repositories/sandcastle/GLOSSARY.md) in commits `905237e` and `1c594b9`, in its existing format:

| Term | Definition | Avoid |
|---|---|---|
| **upstream** | `mattpocock/sandcastle` | "original" (it also named the fork) |
| **fork** | `cachemoney/sandcastle` | "original" |
| **Host repo** | The git repository on the host that Sandcastle works in: the one holding the config directory, whose active branch is the target branch. | "project", "working copy", "repo" alone when the sandbox's copy could be meant |
| **Absorbed submodule** | A host repo that is a git submodule of another repository (its superproject) and keeps its history in the superproject's `.git` directory rather than its own. It is a host repo like any other to Sandcastle. | "submodule" on its own (ambiguous between the host repo being one and containing some), "nested repo" |
| **Pinned commit** | The commit the host repo records for a submodule it contains, at the submodule's path. | "gitlink commit", "submodule SHA" |
| **Submodule worktree** | A git worktree of a submodule the host repo contains, inside a worktree, on the submodule's pinned commit. It is never a worktree of its own, and the host repo's checkout of the submodule is left as it is. | "submodule checkout" (the host repo has one too), "nested worktree" |

A host repo that _contains_ submodules is series 8, decided in [ADR 0029](../repositories/sandcastle/docs/adr/0029-a-worktree-gets-its-own-checkout-of-every-submodule.md), which added the two terms above.

---

## 3. Inventory: the 17 Changes and Where Each One Goes

pbs's changes against stock `0.14.0`, from `.tmp/sandcastle-backport/findings.md`, with the home agreed in the grilling rounds:

| # | Change in pbs | Upstream `0.20.0` | Home in the fork | Status |
|---|---|---|---|---|
| 1 | Absorbed-submodule shim: `prepareSandcastleHost` creates a temporary linked worktree as `cwd`, fast-forward-only sync, log copy-back, cleanup (about 170 lines) | Not handled | Library, Series 1 | Done, `bc08312` |
| 2 | Host repo _has_ submodules: `submodule-worktrees.py` host hook | Not handled | Library feature, Series 8 + Series 9 | Done, `b118a26` and `79f155d` |
| 3 | `bin/opencode` shim: v1 `export`/`import` → v2 `session export`/`session import` | Done upstream (ADR 0022) | Dropped | — |
| 4 | Shim: `--standalone` on the in-sandbox `opencode run` | Not done for `run` | Library, Series 2 | Done, `6303514` |
| 5 | Mount `~/.config/opencode` plus `XDG_CONFIG_HOME`; read-only mount of mise installs | Not done | `opencode()`'s `config` option, nothing mounted; the mise mount is a documented opt-in. Series 4 | Done, `8512f7e` |
| 6 | `npm install --no-audit --no-fund --prefer-offline`; `timeoutMs: 300_000` | `timeoutMs` exists, default 60 s | Stock template and `init` (Series 3); `--prefer-offline` in the new template (Series 4) | Done, `8eaed81` and `8512f7e` |
| 7 | Share the host npm cache (`~/.npm`, read-write in every sandbox) | Not done | A sandbox-only cache, in the new template (Series 4) | Done, `8512f7e` |
| 8 | `GH_REPO` pinned in the sandbox env | Not done | An optional `.sandcastle/.env` key, pre-filled by `init` (Series 3) | Done, `8eaed81` |
| 9 | `copyToWorktreeMs: 180_000` | Option exists, default 60 s | Default raised to 180 s (Series 3) | Done, `8eaed81` |
| 10 | `preflightModels()` | n/a | New template (Series 4) | Done, `8512f7e` |
| 11 | `runName(role)` | `AgentProvider` has `name` only | New template (Series 4) | Done, `8512f7e` |
| 12 | `MODELS` per role; `PlanIssue` type | `init` writes one `opencode(<model>)` | `MODELS` filled from `--model` through a `{{MODEL}}` template argument; the `PlanIssue` alias dropped. Series 4 | Done, `8512f7e` |
| 13 | Runtime pick `darwin ? seatbelt() : bwrap()` | `init` writes one provider | New template (Series 4) | Done, `8512f7e` |
| 14 | Planner and merger skip install hooks | Done upstream | Keep upstream's | — |
| 15 | Review and merge gating | Improved upstream (`isAheadOfHead`) | Keep upstream's | — |
| 16 | `review-prompt.md` uses `git diff --stat` plus per-path inspection (Linux arg-length limit) | Unchanged since `0.14.0` | Dropped during Series 3: all seven providers pass the prompt on stdin at this HEAD, so the stated reason is gone | Dropped |
| 17 | `CODING_STANDARDS.md` (+300 lines), personal model IDs, the `GH_REPO` value | Project content | Not back-ported. The new template ships its own 27-line `CODING_STANDARDS.md` | — |

---

## 4. Decisions

### 4.1 Recorded as ADRs

On `cachemoney/main`, commits `48e8369` (ADRs 0025–0028), `5371747` (ADR 0029), `15be62a` (post-`0.20.0` amendments), and `79f155d` (resolving the ADR 0029 non-native **bind-mount sandbox provider** caveat). Upstream moved its own ADRs (`0001`–`0024`) out of `docs/adr/` to `mattpocock/sandcastle-decisions` in `eddd831` (#1921); fork ADRs stay in `docs/adr/` numbered from `0025` onward with no collision or renumbering needed, and upstream's `docs/adr/README.md` is left unedited.

| ADR | Decision |
|---|---|
| [0025](../repositories/sandcastle/docs/adr/0025-fork-changes-are-a-patch-stack.md) | Fork changes are a patch stack that rebases onto upstream (`scripts/sync-upstream.ts` + `.github/workflows/fork-ci.yml`); fork ADRs live in `docs/adr/` from `0025` onward |
| [0026](../repositories/sandcastle/docs/adr/0026-absorbed-submodule-is-a-host-repo.md) | An absorbed submodule is a host repo: one shared `.git` reader with a structural validation rule |
| [0027](../repositories/sandcastle/docs/adr/0027-fork-distributes-from-github.md) | The fork distributes pre-built artifacts from GitHub (`cachemoney/dist` orphan branch + `v<upstreamVersion>-cachemoney.<n>` tags) with `package.json`/`CHANGELOG.md` untouched on `cachemoney/main` |
| [0028](../repositories/sandcastle/docs/adr/0028-opencode-run-standalone-on-v2.md) | `opencode run` runs standalone on OpenCode v2, and the version probe is cached per sandbox (revises ADR 0022) |
| [0029](../repositories/sandcastle/docs/adr/0029-a-worktree-gets-its-own-checkout-of-every-submodule.md) | A worktree gets its own checkout of every submodule (including `docker()`/`podman()` worktree-record rewrites via `79f155d`) |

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

The stack on `cachemoney/main`, bottom to top (rebased onto `2581ce9`):

```text
905237e  docs: define host repo and absorbed submodule in the glossary
48e8369  docs: record the fork's decisions as ADRs 0025-0028
bc08312  fix: an absorbed submodule is a host repo                               (series 1)
6303514  fix: opencode run is standalone on OpenCode v2                         (series 2)
07bf0f4  chore: publish-fork publishes under the fork's own name                (series 5, superseded by f551b16)
8eaed81  feat: init gives the install hook time, and names the repo for gh      (series 3)
8512f7e  feat: an init template for OpenCode in a native sandbox                (series 4)
1c594b9  docs: define pinned commit and submodule worktree in the glossary
5371747  docs: record that a worktree gets its own checkout of every submodule
b118a26  feat: a worktree gets its own checkout of every submodule              (series 8)
06e75f7  docs: the verify skill's feature map knows the fork's template and sandboxes
15be62a  docs: align fork ADRs 0025, 0027, 0029 with upstream 0.20.0 rebase
79f155d  fix: rewrite submodule worktree gitdir records in non-native bind-mount sandboxes (series 9)
f551b16  chore: distribute fork via cachemoney/dist branch and GitHub tags
2a7e14f  chore: add upstream sync script and fork CI workflow
52aa65f  fix: provide fallback git author in release-fork commit-tree
6409b14  fix: run update-dist after linux CI without blocking on macos queue
```

The five code commits (`48e8369..8512f7e`) touch 44 files, +2456 and −290. Series 8's four (`8512f7e..06e75f7`) touch 22 files, +2019 and −46 (`25 files, +2023 and −49` through `15be62a`). Series 9 (`79f155d`) touches 7 files, +451 and −38. GitHub distribution and sync automation (`f551b16..6409b14`) replaces `scripts/publish-fork.ts` (and drops the temporary `0.21.0-cachemoney.0` prerelease commit `799447f`) with `scripts/release-fork*.ts`, `scripts/sync-upstream*.ts`, `.github/workflows/fork-ci.yml`, and updated ADRs 0025/0027.

| Series | Scope | Commit | Status |
|---|---|---|---|
| 1 | Absorbed submodules | `bc08312` | Pushed |
| 2 | Standalone `opencode run` on v2 | `6303514` | Pushed |
| 5 | GitHub distribution (`release-fork.ts`, `cachemoney/dist`, `sync-upstream.ts`, `fork-ci.yml`) | `f551b16..6409b14` | Pushed + `v0.20.0-cachemoney.1` released |
| 3 | Generic fixes in the stock template and `init` | `8eaed81` | Pushed |
| 4 | New template `parallel-planner-with-review-opencode` | `8512f7e` | Pushed |
| 6 | Checks | — | `Fork CI` Linux Node 22/24 + `update-dist` + macOS `e2e`/`tooling` + `seatbelt()` `verify` + live GitHub install done (§6) |
| 7 | Restore pbs's `main.mts` | — | Not started (§7.3) |
| 8 | Submodules in worktrees | `b118a26` | Pushed (§5.6) |
| 9 | Submodule worktree records in non-native bind-mount sandboxes | `79f155d` | Pushed (§5.8) |

### 5.1 Series 1: An Absorbed Submodule Is a Host Repo (`bc08312`)

- **New `src/gitLayout.ts`,** the one `.git` reader. `readGitLayout(dir)` returns a `GitLayout`: a discriminated union of `DirectoryLayout`, `LinkedWorktreeLayout` and `AbsorbedSubmoduleLayout`, each carrying its git dir and common dir.
- **The four existing readers use it** and no longer parse a pointer themselves: `resolveGitDirPins` (`src/hostGitDir.ts`), `resolveGitMounts` (`src/SandboxFactory.ts`), `gitDirsOf` (`src/gitMountsAtStart.ts`) and `controlPathsOf` (`src/protectGitMounts.ts`). `src/hostGit.ts` takes the pins from the new shape.
- **The validation rule** (ADR 0026): the pointer's target exists as a directory, has no `commondir` file of its own, lies under the `modules` directory of a `.git` directory, and holds a `HEAD`. Anything else is refused as before. The full suite corrected the rule mid-series: git names an absorbed submodule's git dir after its _full path_ in the superproject (`.git/modules/repositories/sandcastle`), not directly under `modules`.
- **Tests:** `tests/absorbedSubmodule.test.ts`, end to end on a real temporary absorbed submodule through the public API: the fixture, worktrees of its own registered under its git dir, reuse of a worktree, the git dir at a nested path, refusals, protected mounts, merge-to-head and the head strategy *(the case list of seven is recorded)*. One legacy unit test in `src/resolveGitVolumeMounts.test.ts` fed a worktree admin dir with no `commondir`, which git never produces; its fixture was made a faithful worktree rather than loosening the reader.
- **Docs and changeset:** an aside in `docs/guide/where-commits-land.md`; `.changeset/absorbed-submodule-is-a-host-repo.md` (patch).
- **What Sandcastle writes into an absorbed submodule's git dir.** The same as into any common dir, each file created if missing so it can be mounted read-only (`src/protectGitMounts.ts`): a `commondir` holding `./`, an empty `config.worktree`, and the `hooks` and `info` dirs. A `commondir` that names the git dir itself still reads as an absorbed submodule (`src/gitLayout.ts`), so later runs are not refused.
- **Not covered:** the Windows git overlay (`src/mountUtils.ts`).

### 5.2 Series 2: Standalone `opencode run` on OpenCode v2 (`6303514`)

- **`opencode()` reads `opencode --version` once per sandbox** and adds `--standalone` to `opencode run` when the major version is 2 or later. v1 has no such flag and its command is unchanged. The session commands share that one reading (ADR 0028).
- **A provider hook.** `AgentProvider` gains an optional `prepareSandbox(handle)`, which Sandcastle calls before an iteration, and `buildPrintCommand()` now receives the sandbox. `src/Orchestrator.ts` calls the hook where the sandbox handle is in scope.
- **Tests:** `tests/opencodeRunStandalone.test.ts`: runs standalone on v2; leaves v1's command as it was; reads the version once per sandbox however many iterations run; keeps `extraArgs` after the flag; shares that one reading with session capture; gets the flag through `run()` too. `tests/printPromptStdin.test.ts` excludes the version probe from its count of agent commands.
- **Docs and changeset:** the `opencode()` entry and the interface blocks in `docs/guide/agent-provider-api.md`; `api-report/index.api.md` regenerated; `.changeset/opencode-run-standalone-on-v2.md` (patch).

### 5.3 Series 5: GitHub Distribution (`release-fork.ts`), `sync-upstream.ts`, and `Fork CI` (`f551b16..6409b14`)

- Replaces `scripts/publish-fork.ts` (and drops npm-prerelease commit `799447f`) so `package.json` and `CHANGELOG.md` stay identical to upstream `main`.
- `scripts/release-fork.ts` (+ `-core.ts`, `-git.ts`, `-smoke.ts`, `.test.ts`) injects the fork version via `tsup --define.__SANDCASTLE_VERSION__`, stages the `npm pack` files with `scripts` and `devDependencies` stripped from `package.json` (keeping `"name": "@ai-hero/sandcastle"` and updating `repository.url`), commits them via git plumbing onto the orphan `cachemoney/dist` branch, optionally creates/pushes `v<upstreamVersion>-cachemoney.<n>`, and runs an isolated `npm install git+file://` + import + CLI `--version` smoke test.
- `scripts/sync-upstream.ts` (+ `-core.ts`, `.test.ts`) fast-forwards `main` to `upstream/main`, rebases `cachemoney/main`, displays `git range-diff`, and runs the local verification gate (`--check-only` runs the verification gate only).
- `.github/workflows/fork-ci.yml` verifies Linux (Node 22 + Node 24, real `bwrap`, `coverage:floor`) and macOS (`macos` runs in parallel), auto-updating `cachemoney/dist` when `linux` passes. Upstream bot/release workflows (`release.yml`, `lint-shrink.yml`, `agent-*.yml`, `macos-live.yml`) are disabled in GitHub Actions settings.
- Updated [ADR 0027](../repositories/sandcastle/docs/adr/0027-fork-distributes-from-github.md) and [ADR 0025](../repositories/sandcastle/docs/adr/0025-fork-changes-are-a-patch-stack.md); released `v0.20.0-cachemoney.1` (`085e0ff`).

### 5.4 Series 3: Generic Fixes in the Stock Template and `init` (`8eaed81`)

- **Install hook.** The stock `parallel-planner-with-review` template writes its hook as `{ command: "npm install", timeoutMs: 300_000 }`, and `init` keeps the timeout while it writes in the package manager's install command. With npm that command is `npm install --no-audit --no-fund`.
- **`GH_REPO`.** The `.env.example` that `init` writes for GitHub Issues gains `GH_REPO`, filled from the repo's `origin` remote. The lookup goes through `hostGit()`, the hardened choke point for every host-side git call (the ratchet's `raw-git-spawn` rule).
- **Copy timeout.** The default of `timeouts.copyToWorktreeMs` rises from 60 s to 180 s (`src/CopyToWorktree.ts`).
- **Lint debt paid on the way:** `import.meta.dirname` replaces `fileURLToPath` in `src/InitService.ts`, removing an import and two debt items.
- **Tests:** `tests/initPackageManager.test.ts` (the timeout surviving the rewrite, the `GH_REPO` pre-fill for each remote-URL form), `tests/parallelPlannerTemplates.test.ts`, `tests/printPromptStdin.test.ts` and `src/InitService.test.ts` move with the change.
- **Docs and changeset:** `docs/guide/cli.md`, `config-directory.md`, `environment-variables.md` (a `GH_REPO` entry beside `GH_HOST`), `run.md` (the new default) and `urls.json`; `.changeset/init-install-hook-and-gh-repo.md` (patch).

### 5.5 Series 4: `parallel-planner-with-review-opencode` (`8512f7e`)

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

### 5.6 Series 8: A Worktree Gets Its Own Checkout of Every Submodule (`b118a26`)

- **New `src/submoduleGitDirs.ts`**, the reader for submodules: the gitlinks of a tree (`git ls-tree`, through `hostGit()`), the submodules `.gitmodules` names, the git dir of the submodule at a path (through `gitLayout.ts`, and only when it lies under the host repo's own git dir), the module git dirs under a git dir, and the linked worktrees whose checkout lies inside a given worktree. A symlink is never followed.
- **New `src/submoduleCheckouts.ts`.** After `WorktreeManager.create()`, for each gitlink: `git worktree add --detach <worktree>/<path> <pinned commit>` from the host repo's own checkout; a reused submodule worktree that is clean goes back to the pinned commit and a dirty one stays; a checkout that is no submodule worktree is replaced only when it holds nothing beyond the pinned commit. Called from the three places that create a worktree (`run()`, `createSandbox()`, `createWorktree()`), and not for an isolated provider, whose git bundle has no submodules.
- **New `src/submoduleConfig.ts`.** `submodule.<name>.update=none` in the worktree's own `config.worktree`, with `extensions.worktreeConfig` enabled in the host repo's config; and `core.worktree` pointed back at the submodule's main checkout when it names something else.
- **New `src/submoduleRescue.ts`, `src/submoduleWorktreeRemoval.ts`, `src/submoduleTidy.ts`.** Removal keeps the commits only a submodule worktree held on `sandcastle/submodule/<path>/<worktree>`, keeps the worktree when one has uncommitted changes, and forgets each record once the worktree is gone. At the start of a run (`WorktreeManager.pruneStale()`), records a killed run or a hand-removed worktree left are pruned with the same rescue.
- **Mounts.** `protectGitMounts.ts` covers every submodule checkout inside the workspace as it does the workspace itself; `gitMountsAtStart.ts` makes the records of other worktrees' submodule worktrees optional.
- **Tests:** `tests/submoduleWorktrees.test.ts`, 24 tests on a real temporary superproject with a submodule at a nested path, through the public API, with a recording bind-mount provider for the mounts.
- **Docs and changesets:** ADR 0029; the terms **pinned commit** and **submodule worktree**; an aside in `docs/guide/where-commits-land.md`; `.changeset/submodules-are-checked-out-into-worktrees.md` (minor) and `.changeset/failed-start-keeps-a-dirty-reused-worktree.md` (patch).
- **Outside the series, because it defeated it:** `createSandbox()` removed a reused worktree with uncommitted changes when the sandbox then failed to start, which is also what would have discarded a checkout the series refuses to replace. It now removes only a clean one, and `createWorktree()`'s `close()` says when it couldn't remove.
- **The OpenCode template's prompts** say how to land work in a submodule and how to move its checkout, since `git submodule update` fails in a sandbox (§6.4).

### 5.7 Upstream `0.20.0` Sync (`431582a..2581ce9`)

Rebasing `cachemoney/main` onto `2581ce9` pulled in eight upstream commits (`6d1afe5`, `6da5c8f`, `671afe8`, `c0cc86b`, `eddd831`, `2311bc7`, `e8c75ba`, `2581ce9`). Interaction with the fork:

- **`671afe8` (`Version Packages`, `0.20.0`):** Cleared pre-`0.20.0` changesets and bumped `package.json` to `0.20.0`. Because `cachemoney/main` carries minor changesets alongside `failed-run-session.md`, changesets prerelease mode now computes `0.21.0-cachemoney.0` (ADR 0027 amended in `15be62a`).
- **`eddd831` (ADRs moved to `mattpocock/sandcastle-decisions`):** Deleted `docs/adr/0001`–`0024` and left `docs/adr/README.md`. Fork ADR cross-links were updated during the rebase, and ADR 0025 was amended in `15be62a` to drop the obsolete renumbering-on-collision rule.
- **`c0cc86b` (failed run session capture):** Captures agent sessions on error/idle timeout before teardown; compatible with Series 2's cached OpenCode version probe (`prepareSandbox`).
- **`2311bc7` (stalled origin fetch timeout on reuse):** Cleanly orthogonal to the fork.
- **`2581ce9` (worktree in-use lock in `.sandcastle/locks/`):** Cleanly composes with Series 8's close and error-handling paths (`createSandbox`, `createWorktree`, `WorktreeManager`); verified together in `tests/worktree-in-use.test.ts` and `tests/submoduleWorktrees.test.ts`.
- **`e8c75ba` (`src/worktreeRecordsInSandbox.ts` for non-native bind-mount sandbox providers):** Rewrites `gitdir` mounts inside `docker()`/`podman()` sandboxes so `git worktree prune` sees sandbox paths rather than host paths. Series 1 (**absorbed submodules**) gets this automatically via `gitDirsOf()`, which delegates to `readGitLayout()`. Series 8 (**submodule worktrees**) was extended to match in Series 9 (`79f155d`, §5.8). (**Native sandbox providers** `bwrap()` and `seatbelt()` mount at host paths and are left alone.)

### 5.8 Series 9 (`79f155d`) & GitHub Distribution (`f551b16..6409b14`)

- **New `src/submoduleWorktreeRecords.ts`** + `worktreeRecordDirsOf()` shared from `src/gitMountsAtStart.ts` and wired into `src/worktreeRecordsInSandbox.ts`: walks `modulesUnder(commonDir)` → `worktreeRecordsOf(gitDir)` for non-native **bind-mount sandbox providers** (`docker()`, `podman()`). A **submodule worktree** inside the sandbox's own **worktree** (excluding `.sandcastle/` worktree subdirs when running under the **head** strategy) has its `gitdir` mount rewritten to `posix.join(workspace.sandboxRepoDir, relativeSubmodulePath, ".git")`; all other **submodule worktree** records receive uniquely namespaced stand-in `.git` files under `/.sandcastle-other-worktrees/.submodules/<relAdmin>/`.
- **Tests:** `tests/submoduleWorktrees.test.ts` (25 tests, adding cross-submodule basename collision + **head**-strategy stand-in assertions) and `tests/bindMountWorktreeRecords.test.ts` (adding real `bwrapContainer` test for `git -C repos/sub worktree list/repair/prune`; skipped on macOS, passed on Linux in `Fork CI`).
- **Docs and changeset:** ADR 0029 updated to drop the non-native caveat; `.changeset/submodule-worktree-records-in-container-sandbox.md` (patch).
- **GitHub distribution (`f551b16..6409b14`, `v0.20.0-cachemoney.1`):** Replaced npm-registry `scripts/publish-fork.ts` and `799447f` with `scripts/release-fork.ts`, `scripts/sync-upstream.ts`, and `.github/workflows/fork-ci.yml` (§5.3), keeping `package.json` at `0.20.0` (`@ai-hero/sandcastle`) on `cachemoney/main` and pushing `cachemoney/dist` (`085e0ff`) + tag `v0.20.0-cachemoney.1`.

---

## 6. Verification Record

### 6.1 What Has Been Run

- **Post-rebase `Fork CI` on `6409b14` (GitHub Actions `ubuntu-latest` Node 22 & Node 24, 2026-12-18, run `50383365211`):**
  - `linux` (Node 22): `format:check`, Bubblewrap install + `bwrap --ro-bind / / true`, `typecheck`, `agent-config --check`, `build`, `api:report --check`, `lint`, `vitest run --project tooling --project legacy`, `coverage:floor` (including `--project e2e` with real `bwrap()` and `bindMountWorktreeRecords.test.ts` `bwrapContainer`), and `release-fork.ts --skip-build --dry-run --smoke-test` all **passed**.
  - `linux (node 24)`: Bubblewrap install, `build`, `vitest run --project tooling --project legacy`, and `vitest run --project e2e` all **passed**.
  - `update-dist`: built and pushed orphan `cachemoney/dist` to `origin`. (`macos` on GitHub Actions remained `queued` due to runner pool capacity; macOS `e2e`+`tooling` ran locally below.)
- **Post-rebase local verification gate on `2a7e14f` (`npx tsx scripts/sync-upstream.ts --check-only`, macOS Node v22.23.2, 2026-12-18):** `format:check` (751 files), `typecheck`, `agent-config --check`, `build`, `api:report --check`, `lint` (ratchets: 3 typecheck, 45 test, 659 lint — none new), `npx vitest run --project e2e --project tooling` (**124 test files passed, 11 skipped (135 total); 1727 tests passed, 143 skipped (1870 total); 0 failed**), and `scripts/release-fork.ts --skip-build --dry-run --smoke-test` (`Smoke test passed.`) all **passed**.
- **Live GitHub release & install smoke test on `6409b14` (macOS, 2026-12-18):** `npx tsx scripts/release-fork.ts --tag --push --smoke-test` pushed `cachemoney/dist` (`085e0ff`) and tag `v0.20.0-cachemoney.1`; in a fresh throwaway directory, `npm install --no-audit --no-fund "github:cachemoney/sandcastle#v0.20.0-cachemoney.1"` installed 8 packages in 5 s, imported `@ai-hero/sandcastle` (`run`) and `@ai-hero/sandcastle/sandboxes/seatbelt` (`seatbelt`), and `./node_modules/.bin/sandcastle --version` printed `0.20.0-cachemoney.1`.
- **Post-rebase static/doc checks on `79f155d` / `15be62a` / `06e75f7` (macOS, Node v22.23.2, 2026-12-18):** `npm run format:check`, `npm run typecheck`, `npm run lint`, `npm run api:report -- --check`, `scripts/docs-examples.test.ts` (11/11), `npm run docs:pairs`, and `npm run docs:urls` all pass.
- **Post-rebase full `npm test` on `79f155d` (macOS, Node v22.23.2, 2026-12-18):** 156 files passed, 11 skipped, 11 failed (178 total); 3405 tests passed, 145 skipped, 22 failed (3572 total); 96.85 s. All 22 failures are in upstream `--project legacy` tests (21 from macOS `/var`→`/private/var` and `/tmp`→`/private/tmp` symlink paths; 1 from a 300 ms `CopyToWorktree.test.ts` timing race). Upstream CI (`.github/workflows/ci.yml`) runs `--project legacy` on `ubuntu-latest` only and `--project e2e` on `macos-latest`.
- **Post-rebase `seatbelt()` `verify` world on `79f155d` (macOS, 2026-12-18):** World `20261218-193227-8c50` (with canonical `realpathSync` `$TMPDIR`, working around upstream `.sandcastle/verify/ledger.ts:82` comparing git's `/private/var/...` against raw `$TMPDIR`), **LEDGER: CLEAN**. Evidence kept in `/private/var/folders/d9/zh245y6s15793cr_rnq8z93m0000gn/T/sandcastle-verify/20261218-193227-8c50` (`LEDGER-1.md`, `logs/01-sandcastle.log`–`04-tsx.log`, `observed.jsonl`). Covers:
  - Series 4 (`init --template parallel-planner-with-review-opencode --agent opencode --model opencode/big-pickle --sandbox seatbelt --issue-tracker github-issues`, exit 0, 4 roles filled, `GH_REPO=` in `.env.example`, `--agent codex` and `--sandbox docker` exit 1): **VERIFIED**.
  - Series 1 (`createSandbox({ branch: "verify-s1", sandbox: seatbelt() })` on an **absorbed submodule**): `git rev-parse --git-dir` / `--git-common-dir`, read-only protection of module `config`, `hooks/`, worktree `.git`, and superproject `.git/config`, writable worktree commit, clean `close()`, and untouched superproject: **VERIFIED**, no agent.
  - Series 8 (`createSandbox({ branch: "verify-s8", sandbox: seatbelt() })` and `head` strategy on a **host repo** containing `repos/sub`): pinned commit, `git submodule update --init` (`Skipping submodule`), read-only protection of `repos/sub/.git`, module `config`, `hooks/`, and record `gitdir`, commit + pin + rescue branch `sandcastle/submodule/repos-sub/verify-s8`, and `head` strategy protection: **VERIFIED**, no agent.
- **Pre-rebase (on `431582a`), per series before each commit** *(recorded)*: `npm run typecheck` clean; `npm run lint` reporting none new; the series' targeted test files green; the six docs checks green in the main checkout.
- **Pre-rebase full suite on the Series 1 commit** *(recorded)*: 3292 passed, 25 failed in 3 files.
- **Pre-rebase full suite on the branch head `24a1620`, in the worktree** (2026-12-16, log `/tmp/opencode/sandcastle-full-test-branch.log`): 164 test files passed and 3 failed; 3309 tests passed, 25 failed, 135 skipped; 322 s. It finished after the run that started it had stopped.
- **Pre-rebase `npm run typecheck` and `npm run lint`, in the main checkout** (2026-12-17): both exit 0. The ratchets report none new: 3 typecheck violations, 45 test, 659 lint, all in the baseline.
- **Pre-rebase `npm test`, in the main checkout on the branch head** (2026-12-17, Node v26.14.0, log `/tmp/opencode/sandcastle-full-test-main.log`): exit 1. 164 test files passed and 3 failed, 6 skipped; 3315 tests passed, 19 failed, 135 skipped; 337 s.
- **Pre-rebase three more full runs with series 8**, the last on the committed tree `f67927e` (2026-12-18, logs `.tmp/sandcastle-series8/full-test*.log`): each 165 test files passed and 3 failed, 3337–3339 tests passed, 19–21 failed, 135 skipped; 356–483 s. `npm run typecheck` exits 0; the ratchets report none new; the five docs checks pass, the coverage check in 1.7 s once the machine is not loaded.

No failure points at a fork commit. The 19 of the 2026-12-17 run, and the extra one to two of 2026-12-18:

| File | Failures | Cause | Evidence |
|---|---|---|---|
| `tests/stdinPipeErrors.test.ts` | 15 | Node 26. The tsx loader prints that `module.register()` is deprecated on stderr, and these tests assert an empty stderr | All 15 pass under Node v22.23.5, a version CI runs (`ci.yml`: 22 and 24) |
| `tests/bwrap-toolchain.test.ts` | 3 | This machine. A second `claude` sits in `/usr/bin`, which is on the tests' `PATH`, so `init` finds a CLI the sandbox can run and rightly does not warn | The same 3 fail on upstream `main` (`431582a`) on this machine, 2026-12-17 |
| `tests/bwrap.test.ts`, `tests/containment.test.ts` | 0–3 | Load. A test timed out at 5000 ms while creating a sandbox (the machine was at a load average of 7) | Each file passes alone on the same tree: 12 of 12; 27 passed, 31 skipped |

The worktree run's 7 failures in `scripts/docs-examples.test.ts` do not appear in the main checkout: they were the worktree's `node_modules` symlink, which put the check's cache outside its `rootDir`.

### 6.2 What Has Not Been Run

- **Live OpenCode `verify` on the rebased `0.20.0` tip (`6409b14`):** macOS lacks `bwrap` and a configured OpenCode provider in `~/.config/opencode/opencode.json`. (Pre-rebase `bwrap()` and live CLIProxy OpenCode runs passed in §6.3 and §6.4, and post-rebase Linux `bwrap()`, `--project legacy`, and `bwrapContainer` in `tests/bindMountWorktreeRecords.test.ts` all passed in `Fork CI` run `50383365211`.)
- **Docker and Podman** for series 8 and series 9: `doctor` found `docker info` failing on both machines; the mount and rewrite logic is covered via unit/e2e mount inspection (`tests/submoduleWorktrees.test.ts`) and `bwrapContainer` (`tests/bindMountWorktreeRecords.test.ts` on Linux).
- **A live run of the new template** against a real repo and the GitHub issue tracker: its preflight, its loop, a merge. Its parts have each run (§6.4 E; the Floorplan route in §7.7 ran its sandbox options with a real model).

The OpenCode credential was never the blocker it seemed. The key in `repositories/sandcastle/.sandcastle/.env` is for OpenCode Console, which rejects it (`Reconnect OpenCode Console to continue`, re-measured 2026-12-17). The host's `opencode.json` defines two OpenAI-compatible providers behind the owner's CLIProxy (`zai`, `olc`), taking `CLIPROXY_API_KEY`, and `zai/glm-5.3-flash` and `zai/glm-5.4` answer through it. With that model and key, series 2 and series 4's config passthrough are VERIFIED (§6.4 E).

### 6.3 The `verify` World of 2026-12-17

World `20261218-034210-fa12`, built from `24a1620`. Ledger: `CLEAN`. Evidence kept in `/tmp/sandcastle-verify/20261218-034210-fa12` (`LEDGER-1.md`, `logs/`, `observed.jsonl`). `doctor` found bwrap and podman ready, and `docker info` failing on this machine.

| Claim | Entry point | Verdict | Evidence |
|---|---|---|---|
| Series 1: an absorbed submodule is a host repo | `createSandbox()` with `bwrap()`, from a script in a checkout whose `.git` points at `<superproject>/.git/modules/world` | **VERIFIED**, no agent | The worktree is registered under that git dir. Inside the sandbox `git rev-parse` names the admin dir as git dir and the module git dir as common dir. The module git dir's `config` and `hooks/`, and the worktree's `.git` pointer, are read-only (`Read-only file system`); the worktree and `objects/` are writable. `<superproject>/.git` shows only `modules`: its `HEAD` and `config` are absent, by relative path too, and no file of the superproject's own changed. A clean worktree is removed on `close()`, a dirty one is kept, and the branch remains. |
| Series 4: `init` scaffolds the new template | `sandcastle init --template parallel-planner-with-review-opencode --agent opencode --model opencode/big-pickle --sandbox bwrap --issue-tracker github-issues --create-label false --build-image false --install-template-deps false` | **VERIFIED** | Exit 0. `.sandcastle/main.ts` has four roles on the model and no `{{MODEL}}` left; `.env.example` has the `GH_REPO` entry. `--agent codex` and `--sandbox docker` each exit 1, naming what the template takes. |
| Series 2: standalone `opencode run` on v2 | `run()` with `opencode("opencode/big-pickle")` and `bwrap()`, head strategy | **UNVERIFIABLE**, credential | `opencode exited with code 1: Reconnect OpenCode Console to continue.` The same call fails the same way without Sandcastle, with and without `--standalone`, on an isolated home. The sandbox side held: `[verify] observed bwrap:3341018 (host toolchain, opencode): env ok`, and the ledger's env section shows only the declared `OPENCODE_API_KEY` reached the sandbox. |

The table's third row was answered on 2026-12-18: with the owner's CLIProxy provider, the same claim is VERIFIED (§6.4 E).

### 6.4 The Two Worlds of 2026-12-18

One claim script (`.tmp/sandcastle-series8/verify-submodules.ts`, git-ignored; 35 checks in five sections), run through the public API with a real `bwrap()` and, in E, a real agent. Each world's project was made a superproject with one submodule at a nested path, `repos/sub`.

| World | Built from | Result | Ledger | Evidence kept |
|---|---|---|---|---|
| `20261218-172146-2767` | `f67927e` | **ALL CLAIMS PASS**, 35 of 35 | `CLEAN` | `/tmp/sandcastle-verify/20261218-172146-2767` (`LEDGER-1.md`, `logs/02-tsx.log`, `observed.jsonl`) |
| `20261218-172308-0ca0` | `24a1620`, the commit before | **18 CLAIMS FAILED** | `LEAK (1)` | `/tmp/sandcastle-verify/20261218-172308-0ca0` |

Verdicts:

- `VERIFIED: (no agent) × bwrap via createSandbox()` and `createWorktree()`: series 8, a host repo that contains submodules (sections A–D).
- `VERIFIED: opencode × bwrap via run() and Sandbox.run()`, model `zai/glm-5.3-flash`: series 2, standalone `opencode run` on v2, and series 4's config passthrough (section E).
- The pair for series 8: FAILED in the world from `24a1620`, VERIFIED in the world from `f67927e`.

Observed inside a sandbox of the change's world:

- the submodule worktree is at the pinned commit, and the worktree is clean;
- `repos/sub/.git`, the submodule git dir's `config`, its `hooks/` and its record's `gitdir` are `Read-only file system`;
- a commit made in the submodule worktree succeeds, and is in the submodule's git dir at once;
- `git submodule update --init` in the worktree exits 0 (`Skipping submodule`) and changes nothing;
- `close()` removes the worktree and leaves no record; the host repo's own checkout is as it was;
- a commit only a submodule worktree held is kept on `sandcastle/submodule/repos-sub/verify-rescue`;
- under the head strategy the submodule's pointer, `config` and `hooks` are read-only, git in the submodule works, and moving its checkout from inside it works;
- a record left by a worktree removed by hand is pruned at the next run, its commit kept on `sandcastle/submodule/repos-sub/sub`, and a `core.worktree` naming a gone directory is pointed back at the checkout;
- the ledger's env section names only `CLIPROXY_API_KEY` beyond `PWD`, `HOME`, `TMPDIR`, `SHLVL`, `PATH` and OpenCode's own two variables, in all four sandboxes.

What the "before" world shows, each the complement of a passing check: the worktree's `repos/sub` is empty, so `git -C repos/sub rev-parse HEAD` answers with the superproject's `HEAD`; the submodule git dir's `config` and `hooks` are writable from a sandbox, under the worktree and under the head strategy; the agent inside the sandbox reads the superproject's commit where it asked for the submodule's; `createWorktree()` checks nothing out; a stale `core.worktree` stops even `git config` in the checkout. That world's one leak is a worktree the script's probe made dirty: its `touch repos/sub/.git` succeeded there, where the change's world refuses it, and Sandcastle kept the worktree as it should.

**A correction, measured in a world.** `git submodule update` on the checkout fails inside a sandbox once the submodule's `config` is protected: git's `ensure_core_worktree` rewrites that key on every run (`builtin/submodule--helper.c`), and renames a new file over the mount (`Device or resource busy`). The chmod experiment of 2026-12-17 that said otherwise was misled, since a rename replaces an unwritable file. ADR 0029, the user docs and the OpenCode template's prompts record it.

---

## 7. Open Work

### 7.1 Push the Branch & Distribution Artifacts: Done

`cachemoney/main` was pushed to `origin` on 2026-12-17, again on 2026-12-18 with series 8, rebased onto upstream `0.20.0` (`2581ce9`) + updated with `15be62a` and Series 9 (`79f155d`), and updated with the GitHub distribution, sync, and `Fork CI` commits (`f551b16..6409b14`). It tracks `origin/cachemoney/main`. Orphan branch `cachemoney/dist` (`085e0ff`) and tag `v0.20.0-cachemoney.1` are pushed to `origin`, and the workspace's submodule pin is updated to `6409b14`.

### 7.2 Series 6: Checks

1. Done 2026-12-17 (pre-rebase): `npm run typecheck`, `npm run lint` and `npm test` in the main checkout (§6.1).
2. Done 2026-12-17 (pre-rebase): every failure of that run is traced to this machine's Node version, its `/usr/bin/claude`, or load (§6.1). None is the fork's.
3. Done 2026-12-17 and 2026-12-18 (pre-rebase): three `verify` worlds, verdicts in §6.3 and §6.4.
4. Done 2026-12-18 (pre-rebase): the claims that needed OpenCode ran with the owner's CLIProxy provider (§6.2).
5. Done 2026-12-18 (post-`0.20.0` rebase): `Fork CI` run `50383365211` passed Linux (Node 22 + Node 24, real `bwrap()`, `bwrapContainer` in `tests/bindMountWorktreeRecords.test.ts`, `coverage:floor` 83.36%, `update-dist`), local macOS `npx tsx scripts/sync-upstream.ts --check-only` (`1727 passed, 143 skipped, 0 failed`), `seatbelt()` `verify` world `20261218-193227-8c50` (`CLEAN`), and live `npm install github:cachemoney/sandcastle#v0.20.0-cachemoney.1` (§6.1). Optional follow-up on Linux: live `opencode` × `bwrap` `verify` on the rebased tip (§6.2).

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

Done 2026-12-18: `e836b1b`, ADR 0029 and two glossary terms. What was built is in §5.6; what it was measured to do is in §6.4. Where it differs from the rules agreed below:

- The rescue branch is `sandcastle/submodule/<path>/<worktree>`, not `<worktree>-<name>`: two submodules can share a name, not a path.
- A submodule worktree with uncommitted changes keeps the worktree, where the rule gave it a branch: a branch can't keep uncommitted changes.
- A checkout that is no submodule worktree is replaced only when it holds nothing beyond the pinned commit: at it, clean, and, when it is a repository of its own, with no ref of its own. The hook replaced any clean checkout of the commit.
- A removed worktree's submodule records are forgotten only once the worktree itself is gone, so a removal that fails leaves a worktree with working submodules.
- A submodule's own submodules are left to the agent.
- On Windows nothing is checked out and no mount is added, as in ADR 0026.
- The mounts are found from the git dirs (`submoduleGitDirs.ts`), not through `SandboxFactory.resolveGitMounts`: a module git dir already lies inside a mounted `.git`.
- One change outside the series: `createSandbox()` removed a reused worktree with uncommitted changes when the sandbox then failed to start. It now removes only a clean one.

The rules as they were agreed:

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

- Done 2026-12-18: the verification worktree `.tmp/sandcastle-backport/wt-series1` was removed after it was checked clean. It served once more as the checkout for the "before" world (§6.4).
- `.tmp/sandcastle-backport/` also holds `findings.md`, the extracted `pbs-main.fullest.mts`, and three diffs; keep them until series 7 is settled.
- `/tmp/opencode/sandcastle-full-test-*.log` are the four full-suite logs; the `sc-*.log` files beside them are the single-file runs and the verify runs of 2026-12-17.

### 7.6 Follow-Ups in the Fork

- Done 2026-12-18, `f67927e`: the verify skill's feature map lists `parallel-planner-with-review-opencode` and the native sandbox providers.
- **The key file exists but is for OpenCode Console.** `repositories/sandcastle/.sandcastle/.env` holds `OPENCODE_API_KEY` (git-ignored, mode 600), which OpenCode Console rejects. The owner's CLIProxy key is `CLIPROXY_API_KEY` in the environment; it is not in that file, so `doctor` still reports the `zai` and `olc` providers' key as missing. Adding the line `CLIPROXY_API_KEY=` there would let `doctor` and the harness's own scripts use them.

### 7.7 The Fork in This Workspace

- **From inside Floorplan: set up 2026-12-18.** `repositories/floorplan/.sandcastle/` holds the OpenCode template, with `GH_REPO=cachemoney/agent-workspace` since Floorplan has issues disabled. The issues are #27–#33, labelled `Sandcastle`; #26 is the spec and #34 changes the workspace itself. Floorplan keeps no dependency: `.sandcastle/setup.sh` installs what `main.mts` imports under `node_modules/`, which Floorplan ignores, with no lockfile, from the fork's checkout until a release exists. `npm run sandcastle` starts it. Commit `7d80ce8` on Floorplan `main`, not pushed (so other clones, e.g. macOS, sit at `origin/main` `94f81b4` without `.sandcastle/` until `7d80ce8` is pushed or re-applied). Its plumbing ran for real, outside a world: a bwrap sandbox on Floorplan as the host repo (it is an absorbed submodule), `gh` listing the workspace's nine issues inside it, Floorplan's tests passing inside it, and `zai/glm-5.3-flash` answering through `Sandbox.run()`. That is series 1's agent path too.
- **From the workspace root: not set up.** Sandcastle's package must be resolvable from the root, and [ADR 0004](./adr/0004-separate-skills-catalog-repository-from-meta-workspace.md) keeps the meta-workspace root clean of node modules. A root `package.json` was made and removed again on 2026-12-18 for that reason. **Decision needed:** amend ADR 0004 for one development install at the root, or run from the submodules only.

### 7.8 Series 9: Submodule Worktree Records in Non-Native Bind-Mount Sandboxes (Done, `79f155d`)

Done 2026-12-18 in `79f155d` (§5.8): `src/submoduleWorktreeRecords.ts` + `src/worktreeRecordsInSandbox.ts` now rewrite **submodule worktree** `gitdir` mounts alongside the **host repo**'s own **worktree** records, covering both **worktree** and **head** branch strategies and uniquely namespacing sibling records under `/.sandcastle-other-worktrees/.submodules/`. Unit/e2e mount verification passes in `tests/submoduleWorktrees.test.ts` (25/25); real `bwrapContainer` execution in `tests/bindMountWorktreeRecords.test.ts` awaits a Linux run (§6.2).

---

## 8. Out of Scope

- **Public npm registry publishing.** The fork distributes internally from GitHub (`cachemoney/dist` and `v<upstreamVersion>-cachemoney.<n>` tags) rather than `@cachemoney/sandcastle` on npm.
- **pbs on the fork's package.** Changing its `package.json` and `.sandcastle/` to `github:cachemoney/sandcastle#v0.20.0-cachemoney.1` and the new template is a later task (§7.3, option c, would pull it in).
- **The Windows git overlay** for absorbed submodules.
- **`CODING_STANDARDS.md` content, personal model IDs and the `GH_REPO` value.** They stay in each host repo.
- **Upstream PRs.** Nothing here is proposed to `mattpocock/sandcastle`.

---

## 9. Resuming

- **Branch, dist, and tag:** `repositories/sandcastle`, `cachemoney/main` (`6409b14`), `cachemoney/dist` (`085e0ff`), tag `v0.20.0-cachemoney.1`, §5.
- **Install in host repos:** `npm install github:cachemoney/sandcastle#v0.20.0-cachemoney.1` (pinned) or `npm install github:cachemoney/sandcastle#cachemoney/dist` (rolling).
- **Decisions:** ADRs 0025–0029 in `repositories/sandcastle/docs/adr/`, the terms in `repositories/sandcastle/GLOSSARY.md`, and §4.2 here.
- **Research:** `.tmp/sandcastle-backport/findings.md` (git-ignored), the thread linked above, and upstream's own `docs/agents/*.md`.
- **Commands, from `repositories/sandcastle`:** `npx tsx scripts/sync-upstream.ts` (sync + rebase + local verify gate), `npx tsx scripts/release-fork.ts --tag --push --smoke-test` (cut pinned version tag), `npm run typecheck`, `npm run lint`, `npm test` (Linux) / `npx vitest run --project e2e --project tooling` (macOS), and the `verify` skill in `.agents/skills/verify`.
- **Next:** settle §7.3 (Series 7) and §7.7's root-workspace ADR 0004 decision.
