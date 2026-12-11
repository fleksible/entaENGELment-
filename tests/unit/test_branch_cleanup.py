"""Verify that the legacy cleanup entry point only reports branch differences."""

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "branch_cleanup.sh"


def git(worktree: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(worktree), *args], text=True)


def commit(worktree: Path, message: str) -> None:
    git(
        worktree,
        "-c",
        "user.name=Branch Test",
        "-c",
        "user.email=branch-test@example.invalid",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "--allow-empty",
        "-qm",
        message,
    )


def test_branch_cleanup_reports_current_refs_without_deleting_branches(tmp_path: Path) -> None:
    upstream = tmp_path / "upstream"
    git(tmp_path, "init", "-qb", "main", str(upstream))
    commit(upstream, "baseline")
    git(upstream, "branch", "merged-upstream")
    git(upstream, "switch", "-qc", "diverged-upstream")
    commit(upstream, "diverged")
    git(upstream, "switch", "-q", "main")
    git(tmp_path, "clone", "-q", "--single-branch", str(upstream), "copy")
    checkout = tmp_path / "copy"
    git(checkout, "branch", "merged-local")
    git(checkout, "switch", "-qc", "review")
    commit(checkout, "review change")
    commit(upstream, "new upstream change")
    upstream_refs = git(upstream, "show-ref", "--heads")
    local_refs = git(checkout, "show-ref", "--heads")

    report = subprocess.check_output(["bash", str(SCRIPT)], cwd=checkout, text=True)

    assert "Commits only on origin/main: 1" in report
    assert "Commits only in checkout:    1" in report
    merged, diverged = report.split("Branches with commits outside origin/main:")
    assert "merged-upstream" in merged
    assert "diverged-upstream" in diverged
    assert git(checkout, "show-ref", "--heads") == local_refs
    assert git(upstream, "show-ref", "--heads") == upstream_refs

    result = subprocess.run(["bash", str(SCRIPT), "--execute"], cwd=checkout, check=False)
    assert result.returncode == 2
    assert git(checkout, "show-ref", "--heads") == local_refs
    assert git(upstream, "show-ref", "--heads") == upstream_refs
