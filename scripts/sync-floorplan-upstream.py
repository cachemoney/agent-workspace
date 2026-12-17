#!/usr/bin/env python3
"""Track upstream Floorplan releases and classify harness-sensitive porting work.

Read-only against the target git clone in --dry-run mode (default). With
--create-issue, opens one deduplicated ready-for-agent GitHub issue on
--target-repo when new upstream commits are found.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


SENSITIVE_RULES: list[tuple[str, re.Pattern[str], str]] = [
    (
        "Ask Engine & Registry Runtime",
        re.compile(
            r"^skills/floorplan/(?:assets/(?:serve\.mjs|graph-query\.js|agents\.mjs)"
            r"|scripts/(?:lib/agent\.mjs|open\.mjs|build\.mjs))$"
        ),
        "Check `ENGINES`, `'files'` Tool Mode & ~12 KB `overview()` cap, `resolveCli()`, "
        "`scrubAgentEnv()`, `describeTool()`, `failCode()`, and `/*__FLOORPLAN_AGENTS__*/` ordering.",
    ),
    (
        "Viewer & UI Extensions",
        re.compile(r"^skills/floorplan/assets/(?:viewer\.html|ui/.*)$"),
        "Check `AGENT` registry usage, `S.engine === 'claude'`, and zero hardcoded \"Claude or Codex\" copy.",
    ),
    (
        "Agent Skill & References",
        re.compile(r"^skills/floorplan/(?:SKILL\.md|workflow\.json|references/.*)$"),
        "Check `SKILL.md` <= 24,000 UTF-8 bytes & <= 1,024 char description, Step 6 subagent guardrail, and `allowed-tools` lock.",
    ),
    (
        "Manifests, Packaging & Checksums",
        re.compile(r"^(?:\.claude-plugin/|\.codex-plugin/|\.agents/|package\.json$|tools/checksums\.mjs$)"),
        "Check 4-manifest version lockstep, `package.json` `\"pi\"` object, `PARTS`, and `CHECKSUMS.txt`.",
    ),
    (
        "Supply-Chain, Release & Harness Tests",
        re.compile(
            r"^tests/(?:(?:supply-chain|release|ask|agents|blueprint-change|read-only-install|unattended)\.test\.mjs|helpers\.mjs)$"
        ),
        "Check `noClis()` host isolation, manifest whitelists, and fake-CLI fixtures.",
    ),
    (
        "Documentation & Changelog",
        re.compile(r"^(?:README\.md|CHANGELOG\.md|CONTRIBUTING\.md|docs/.*)$"),
        "Check 6-harness capability disclosure, fork URLs (`cachemoney/floorplan`), and `tests/release.test.mjs` link/stale-copy checks.",
    ),
]


def run_git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def classify_paths(name_status_lines: list[str]) -> tuple[dict[str, tuple[str, list[str]]], list[str]]:
    sensitive: dict[str, tuple[str, list[str]]] = {}
    neutral: list[str] = []

    for line in name_status_lines:
        if not line.strip():
            continue
        parts = line.split("\t")
        status = parts[0]
        paths = parts[1:]
        target_path = paths[-1]
        matched = False
        for category, pattern, invariant in SENSITIVE_RULES:
            if any(pattern.match(p) for p in paths):
                bucket = sensitive.setdefault(category, (invariant, []))
                bucket[1].append(f"`{target_path}` ({status})")
                matched = True
                break
        if not matched:
            neutral.append(f"`{target_path}` ({status})")

    return sensitive, neutral


def render_report(
    repo: Path,
    upstream: str,
    branch: str,
    base8: str,
    head8: str,
    commits: list[str],
    diffstat: str,
    sensitive: dict[str, tuple[str, list[str]]],
    neutral: list[str],
) -> str:
    marker = f"<!-- floorplan-upstream-sync: {base8}..{head8} -->"
    lines: list[str] = [
        marker,
        "",
        f"# Sync Floorplan upstream (`{base8}..{head8}`)",
        "",
        f"Upstream `{upstream}/{branch}` has **{len(commits)}** new commit(s) relative to `{base8}`.",
        "",
        "## Commits",
        "",
    ]
    lines.extend(f"- `{c}`" for c in commits)
    lines.extend(["", "## Diffstat", "", "```text", diffstat or "(no file diff)", "```", ""])

    lines.extend(["## Harness-Sensitive Surfaces", ""])
    if sensitive:
        for category, (invariant, files) in sensitive.items():
            lines.append(f"### {category}")
            lines.append(f"- **Invariant check:** {invariant}")
            for entry in files:
                lines.append(f"  - {entry}")
            lines.append("")
    else:
        lines.append("- None detected in this range.")
        lines.append("")

    lines.extend(["## Harness-Neutral Changes", ""])
    if neutral:
        lines.append("Expected clean merge (language/framework scanners, fixtures, and domain tests):")
        lines.extend(f"- {entry}" for entry in neutral)
    else:
        lines.append("- None.")
    lines.append("")

    lines.extend(
        [
            "## Four-Harness Porting Checklist",
            "",
            "- [ ] **antigravity** (`agy`): verify `antigravityRun`, static settings denies, raw schema, Blueprint Change, and `agy plugin validate .`",
            "- [ ] **opencode**: verify `opencodeRun`, `OPENCODE_CONFIG_CONTENT` `floorplan_ask`, `onClose(0)`, and `provider.*` error mapping",
            "- [ ] **pi**: verify `piRun`, `--no-session`, `instructionsFile`, `convos`, exit-0 error stop reasons, and `package.json` `\"pi\"` metadata",
            "- [ ] **copilot**: verify `copilotRun`, piped `stdin`, `#5692` `session.start` ID priority, and root `plugin.json` / `.github/plugin/marketplace.json`",
            "",
            "## Merge & Verification Commands",
            "",
            "```bash",
            f"git -C {repo} merge --no-ff {head8}",
            f"(cd {repo} && npm test && claude plugin validate . && agy plugin validate .)",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def find_existing_issue(target_repo: str, marker_query: str) -> str | None:
    res = subprocess.run(
        [
            "gh",
            "issue",
            "list",
            "--repo",
            target_repo,
            "--state",
            "all",
            "--search",
            marker_query,
            "--json",
            "number,url,body",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    issues = json.loads(res.stdout or "[]")
    full_marker = f"<!-- {marker_query} -->"
    for issue in issues:
        if full_marker in (issue.get("body") or ""):
            return str(issue["url"])
    return None


def create_github_issue(target_repo: str, title: str, body: str) -> str:
    res = subprocess.run(
        [
            "gh",
            "issue",
            "create",
            "--repo",
            target_repo,
            "--title",
            title,
            "--label",
            "ready-for-agent",
            "--body-file",
            "-",
        ],
        input=body,
        check=True,
        capture_output=True,
        text=True,
    )
    return res.stdout.strip()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="repositories/floorplan", help="Path to Floorplan checkout")
    parser.add_argument("--upstream", default="upstream", help="Upstream git remote name")
    parser.add_argument("--branch", default="main", help="Upstream branch to track")
    parser.add_argument("--since", default=None, help="Explicit base commit SHA instead of merge-base")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Print Markdown report (default)")
    mode.add_argument("--create-issue", action="store_true", help="Open deduplicated GitHub issue")
    parser.add_argument("--target-repo", default="cachemoney/agent-workspace", help="GitHub repo for --create-issue")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo = Path(args.repo)

    remote_check = run_git(repo, "remote", "get-url", args.upstream, check=False)
    if remote_check.returncode != 0:
        print(
            f"Error: remote '{args.upstream}' not found in {repo}.\n"
            f"Add it with:\n  git -C {repo} remote add {args.upstream} https://github.com/haydenschmitty/floorplan.git",
            file=sys.stderr,
        )
        return 1

    fetch_res = run_git(repo, "fetch", args.upstream, args.branch, check=False)
    if fetch_res.returncode != 0:
        print(fetch_res.stderr.strip() or f"Error: failed to fetch {args.upstream}/{args.branch}", file=sys.stderr)
        return fetch_res.returncode or 1

    ref = f"{args.upstream}/{args.branch}"
    head = run_git(repo, "rev-parse", ref).stdout.strip()
    if args.since:
        base = run_git(repo, "rev-parse", args.since).stdout.strip()
    else:
        base = run_git(repo, "merge-base", "HEAD", ref).stdout.strip()

    head8 = head[:8]
    base8 = base[:8]
    count = int(run_git(repo, "rev-list", "--count", f"{base}..{head}").stdout.strip())
    if count == 0:
        print(f"Up to date with {ref} ({head8}).")
        return 0

    commits = [
        line
        for line in run_git(repo, "log", "--no-merges", "--format=%h %ad %an %s", "--date=short", f"{base}..{head}").stdout.splitlines()
        if line.strip()
    ]
    name_status = run_git(repo, "diff", "--name-status", f"{base}..{head}").stdout.splitlines()
    diffstat = run_git(repo, "diff", "--stat", f"{base}..{head}").stdout.strip()

    sensitive, neutral = classify_paths(name_status)
    report = render_report(repo, args.upstream, args.branch, base8, head8, commits, diffstat, sensitive, neutral)

    if not args.create_issue:
        print(report)
        return 0

    marker_query = f"floorplan-upstream-sync: {base8}..{head8}"
    existing = find_existing_issue(args.target_repo, marker_query)
    if existing:
        print(existing)
        return 0

    title = f"Sync Floorplan upstream ({base8}..{head8}): {len(commits)} commits"
    url = create_github_issue(args.target_repo, title, report)
    print(url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
