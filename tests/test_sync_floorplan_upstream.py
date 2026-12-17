import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "sync-floorplan-upstream.py"


def git(cwd: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return res.stdout.strip()


def commit_file(repo: Path, rel_path: str, content: str, message: str) -> str:
    target = repo / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    git(repo, "add", rel_path)
    git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def make_upstream_and_fork(tmp_path: Path) -> tuple[Path, Path, str]:
    upstream = tmp_path / "upstream"
    upstream.mkdir()
    git(upstream, "init", "-q", "-b", "main")
    base_sha = commit_file(upstream, "README.md", "# Floorplan\n", "Initial release 0.11.0")

    fork = tmp_path / "fork"
    subprocess.run(["git", "clone", "-q", str(upstream), str(fork)], check=True)
    git(fork, "remote", "rename", "origin", "fork-origin")
    git(fork, "remote", "add", "upstream", str(upstream))
    commit_file(fork, "skills/floorplan/assets/agents.mjs", "export const ENGINE_ORDER = [];\n", "Downstream fork change")
    return upstream, fork, base_sha


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["uv", "run", str(SCRIPT), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )


def test_missing_upstream_remote_exits_nonzero_with_setup_hint(tmp_path: Path) -> None:
    repo = tmp_path / "no-upstream"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    commit_file(repo, "README.md", "# Floorplan\n", "Initial")

    res = run_cli("--repo", str(repo), "--dry-run")
    assert res.returncode != 0
    combined = res.stdout + res.stderr
    assert "remote add upstream" in combined


def test_up_to_date_short_circuits_cleanly(tmp_path: Path) -> None:
    _, fork, base_sha = make_upstream_and_fork(tmp_path)

    res = run_cli("--repo", str(fork), "--dry-run")
    assert res.returncode == 0
    assert f"Up to date with upstream/main ({base_sha[:8]})." in res.stdout


def test_classifies_harness_sensitive_and_neutral_commits_with_dedup_marker(tmp_path: Path) -> None:
    upstream, fork, base_sha = make_upstream_and_fork(tmp_path)

    commit_file(
        upstream,
        "skills/floorplan/assets/serve.mjs",
        "// upstream runtime update\n",
        "Update Ask Engine runtime",
    )
    commit_file(
        upstream,
        "skills/floorplan/SKILL.md",
        "# Floorplan\n",
        "Update SKILL instructions",
    )
    head_sha = commit_file(
        upstream,
        "skills/floorplan/scripts/lib/routes.mjs",
        "// new framework scanner\n",
        "Add framework route parser",
    )

    res = run_cli("--repo", str(fork), "--dry-run")
    assert res.returncode == 0, res.stderr
    out = res.stdout

    assert f"<!-- floorplan-upstream-sync: {base_sha[:8]}..{head_sha[:8]} -->" in out
    assert "Update Ask Engine runtime" in out
    assert "Add framework route parser" in out
    assert "Harness-Sensitive Surfaces" in out
    assert "Harness-Neutral Changes" in out
    assert "skills/floorplan/assets/serve.mjs" in out
    assert "skills/floorplan/SKILL.md" in out
    assert "skills/floorplan/scripts/lib/routes.mjs" in out
    for harness in ("antigravity", "opencode", "pi", "copilot"):
        assert harness in out
    assert f"git -C {fork} merge --no-ff {head_sha[:8]}" in out
    assert "npm test" in out
    assert "claude plugin validate ." in out
    assert "agy plugin validate ." in out


def test_since_flag_overrides_merge_base_range(tmp_path: Path) -> None:
    upstream, fork, base_sha = make_upstream_and_fork(tmp_path)
    mid_sha = commit_file(upstream, "skills/floorplan/scripts/lib/routes.mjs", "// mid\n", "Mid commit")
    head_sha = commit_file(upstream, ".claude-plugin/plugin.json", '{"version":"0.12.0"}\n', "Bump manifest")

    res = run_cli("--repo", str(fork), "--since", mid_sha, "--dry-run")
    assert res.returncode == 0, res.stderr
    assert f"<!-- floorplan-upstream-sync: {mid_sha[:8]}..{head_sha[:8]} -->" in res.stdout
    assert "Bump manifest" in res.stdout
    assert "Mid commit" not in res.stdout
    assert base_sha[:8] not in res.stdout
