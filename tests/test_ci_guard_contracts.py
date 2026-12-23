"""Exercise the workflow fragments that decide whether checks can pass."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="Bash is required")


def _steps(workflow: str, job: str) -> list[dict]:
    document = yaml.safe_load((ROOT / ".github/workflows" / workflow).read_text())
    return document["jobs"][job]["steps"]


def _run(script: str, cwd: Path, **values: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, **values}
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    return subprocess.run(
        ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", script],
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=15,
    )


@pytest.fixture
def metatron_workspace(tmp_path: Path) -> Path:
    (tmp_path / "tools").mkdir()
    shutil.copyfile(ROOT / "tools/metatron_check.py", tmp_path / "tools/metatron_check.py")
    return tmp_path


def _metatron_script() -> str:
    return next(
        step["run"]
        for step in _steps("metatron-guard.yml", "metatron-pr-check")
        if "PR_BODY" in step.get("env", {})
    )


@pytest.mark.parametrize(
    "body",
    [
        "",
        "Documentation update without a focus marker.",
        "FOKUS: Parser\nFOKUS-SWITCH: Parser -> UI\nChanged task.",
        "FOKUS: Parser\nFOKUS-SWITCH: Parser -> UI\nProceed?\n"
        "FOKUS-SWITCH: UI -> Release\nChanged task again.",
        "FOKUS: Parser\nFOKUS-SWITCH 1: Parser -> UI\nChanged task.",
        "FOKUS: Parser\nFOKUS-SWITCH 1: Parser -> UI\n"
        "FOKUS-SWITCH 2: UI -> Release\nProceed with the second switch?",
    ],
    ids=["empty", "missing-focus", "missing-question", "second-switch", "numbered", "borrowed"],
)
def test_pr_guard_rejects_rule_violations(metatron_workspace: Path, body: str) -> None:
    result = _run(_metatron_script(), metatron_workspace, PR_BODY=body)
    assert result.returncode != 0, result.stdout


@pytest.mark.parametrize(
    "body",
    [
        "FOKUS: Parser",
        "FOKUS: Parser\nFOKUS-SWITCH: Parser -> UI\nProceed?",
        "FOKUS: Parser\nFOKUS-SWITCH 1: Parser -> UI\nProceed?\n"
        "FOKUS-SWITCH 2: UI -> Release\nProceed again?",
    ],
)
def test_pr_guard_accepts_documented_focus(metatron_workspace: Path, body: str) -> None:
    result = _run(_metatron_script(), metatron_workspace, PR_BODY=body)
    assert result.returncode == 0, result.stdout + result.stderr


def test_pr_guard_rejects_execution_error(tmp_path: Path) -> None:
    result = _run(_metatron_script(), tmp_path, PR_BODY="FOKUS: Parser")
    assert result.returncode != 0


@pytest.mark.parametrize("completed", [False, True])
def test_pr_guard_checks_visible_focus_in_actual_template(
    metatron_workspace: Path, completed: bool
) -> None:
    body = (ROOT / ".github/PULL_REQUEST_TEMPLATE.md").read_text()
    if completed:
        body = body.replace("<!-- Brief task focus (2-5 words) -->", "Parser maintenance")
    result = _run(_metatron_script(), metatron_workspace, PR_BODY=body)
    assert (result.returncode == 0) == completed, result.stdout + result.stderr


@pytest.mark.parametrize(
    "body",
    [
        "<!-- FOKUS: hidden -->",
        "FOKUS: Parser\nFOKUS-SWITCH: Parser -> UI\n<!-- Proceed? -->",
        "FOKUS: Parser\nFOKUS-SWITCH: Parser -> UI\n<!-- Proceed?",
        "FOKUS: <!-- hidden -->\n\nA later paragraph is not a focus value.",
    ],
)
def test_pr_guard_does_not_use_hidden_markers_or_questions(
    metatron_workspace: Path, body: str
) -> None:
    result = _run(_metatron_script(), metatron_workspace, PR_BODY=body)
    assert result.returncode != 0, result.stdout


DEPENDABOT_BODY = (
    "Bumps [electron](https://github.com/electron/electron) from 44.9.1 to 45.0.0.\n"
    "- [Release notes](https://github.com/electron/electron/releases)\n"
)


@pytest.mark.parametrize(
    ("author", "title", "accepted"),
    [
        ("dependabot[bot]", "FOKUS: deps: Bump electron from 44.9.1 to 45.0.0", True),
        ("dependabot[bot]", "Bump electron from 44.9.1 to 45.0.0", False),
        ("fleksible", "FOKUS: deps: Bump electron from 44.9.1 to 45.0.0", False),
    ],
    ids=["dependabot-title", "dependabot-no-prefix", "human-title-only"],
)
def test_pr_guard_reads_configured_prefix_only_for_dependabot(
    metatron_workspace: Path, author: str, title: str, accepted: bool
) -> None:
    result = _run(
        _metatron_script(),
        metatron_workspace,
        PR_BODY=DEPENDABOT_BODY,
        PR_TITLE=title,
        PR_AUTHOR=author,
    )
    assert (result.returncode == 0) == accepted, result.stdout + result.stderr


AGGREGATE_RESULTS = ("JS_RESULT", "PYTHON_RESULT", "CORE_RESULT", "WORKSPACE_RESULT")


@pytest.mark.parametrize("job", AGGREGATE_RESULTS)
@pytest.mark.parametrize("outcome", ["failure", "skipped", "cancelled", ""])
def test_test_aggregate_rejects_non_success(tmp_path: Path, job: str, outcome: str) -> None:
    step = _steps("test.yml", "all-tests-pass")[0]
    values = dict.fromkeys(AGGREGATE_RESULTS, "success")
    values[job] = outcome
    assert _run(step["run"], tmp_path, **values).returncode != 0


def test_test_aggregate_accepts_success(tmp_path: Path) -> None:
    step = _steps("test.yml", "all-tests-pass")[0]
    result = _run(step["run"], tmp_path, **dict.fromkeys(AGGREGATE_RESULTS, "success"))
    assert result.returncode == 0, result.stdout + result.stderr


def test_required_aggregate_covers_every_test_job_and_reusable_layer() -> None:
    """A test layer outside `needs` could fail while the required check is green."""
    workflows = ROOT / ".github/workflows"
    jobs = yaml.safe_load((workflows / "test.yml").read_text())["jobs"]
    aggregate = jobs["all-tests-pass"]
    needs = set(aggregate["needs"])
    assert aggregate["name"] == "All Tests Pass"
    assert needs == set(jobs) - {"all-tests-pass"}
    assert set(aggregate["steps"][0]["env"].values()) == {
        f"${{{{ needs.{job}.result }}}}" for job in needs
    }
    called = {job["uses"].rpartition("/")[2] for job in jobs.values() if "uses" in job}
    assert called == {"ci-python-runtime.yml", "ci-js-workspace.yml"}
    for name in called:
        # A group built from github.workflow would equal the caller's group and
        # cancel the calling run.
        document = yaml.safe_load((workflows / name).read_text())
        assert "github.workflow" not in document["concurrency"]["group"]


@pytest.mark.parametrize(
    ("allow_skip", "key", "expected_exit", "expected_output"),
    [
        ("true", "", 0, "available=false\nskip_allowed=true\n"),
        ("false", "", 1, "available=false\nskip_allowed=false\n"),
        ("false", "synthetic-test-key", 0, "available=true\nskip_allowed=false\n"),
    ],
)
def test_hmac_availability_contract(
    tmp_path: Path, allow_skip: str, key: str, expected_exit: int, expected_output: str
) -> None:
    step = next(
        step
        for step in _steps("deepjump-audit.reusable.yml", "deepjump-audit")
        if step.get("id") == "hmac"
    )
    output = tmp_path / "github-output"
    result = _run(
        step["run"],
        tmp_path,
        ALLOW_UNSIGNED_STATUS_SKIP=allow_skip,
        ENTA_HMAC_SECRET=key,
        GITHUB_OUTPUT=str(output),
    )
    assert result.returncode == expected_exit, result.stdout + result.stderr
    assert output.read_text() == expected_output


# No PR runs release.yml, so its shell steps are exercised here.


def _release_step(job: str, name: str) -> str:
    return next(step["run"] for step in _steps("release.yml", job) if step.get("name") == name)


def _git(cwd: Path, *args: str) -> None:
    identity = ("-c", "user.name=Test", "-c", "user.email=test@example.invalid")
    signing = ("-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false")
    subprocess.run(["git", *identity, *signing, *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def release_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    for name in ("INBOX/raw.md", "NICHTRAUM/maybe/idea.md", "docs/INBOX/kept.md", "src/code.py"):
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text("x\n")
    shutil.copyfile(ROOT / ".gitattributes", repo / ".gitattributes")
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "first change")
    return repo


def test_release_signs_only_in_a_job_without_repository_code() -> None:
    document = yaml.safe_load((ROOT / ".github/workflows/release.yml").read_text())
    jobs = document["jobs"]
    assert document["permissions"] == {"contents": "read"}
    signing = {"id-token", "attestations"}
    assert [n for n, job in jobs.items() if signing & set(job.get("permissions", {}))] == [
        "attest-files"
    ]
    actions = [s["uses"].partition("@")[0] for s in jobs["attest-files"]["steps"] if "uses" in s]
    assert actions == ["actions/download-artifact", "actions/attest", "actions/upload-artifact"]
    # Nothing is signed before the gate and nothing is released without a signature.
    assert jobs["build-files"]["needs"] == "gate-check"
    assert jobs["attest-files"]["needs"] == "build-files"
    assert jobs["create-release"]["needs"] == "attest-files"


def test_release_archive_leaves_out_untrusted_and_undecided_content(release_repo: Path) -> None:
    script = _release_step("build-files", "Build source archive")
    result = _run(script, release_repo, GITHUB_REF_NAME="v0.1.0-rc1")
    assert result.returncode == 0, result.stderr
    with tarfile.open(release_repo / "dist/entaengelment-v0.1.0-rc1.tar.gz") as archive:
        files = {m.name.partition("/")[2] for m in archive.getmembers() if m.isfile()}
    assert files == {".gitattributes", "docs/INBOX/kept.md", "src/code.py"}


def test_release_sbom_is_built_like_the_one_checked_on_every_pr() -> None:
    name = "Generate and reconcile Python SBOM"
    checked = next(s["run"] for s in _steps("sbom.yml", "sbom") if s.get("name") == name)
    assert _release_step("build-files", name).replace("dist/", "") == checked


@pytest.mark.parametrize(
    ("tag", "previous", "prerelease"),
    [("v0.1.0-rc1", None, True), ("v0.1.0", "v0.1.0-rc1", False)],
)
def test_release_is_a_draft_with_every_file_and_verification_help(
    release_repo: Path, tmp_path: Path, tag: str, previous: str | None, prerelease: bool
) -> None:
    if previous:
        _git(release_repo, "tag", previous)
        _git(release_repo, "commit", "-q", "--allow-empty", "-m", "second change")
    _git(release_repo, "tag", tag)
    files = [f"entaengelment-{tag}.sigstore.json", f"entaengelment-{tag}.tar.gz", "sbom.json"]
    (release_repo / "dist").mkdir()
    for name in files:
        (release_repo / "dist" / name).write_text("x")
    stub = tmp_path / "bin/gh"
    stub.parent.mkdir()
    stub.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$RUNNER_TEMP/gh-args"\n')
    stub.chmod(0o755)
    values = {
        "GITHUB_REF_NAME": tag,
        "GITHUB_REPOSITORY": "owner/repo",
        "RUNNER_TEMP": str(tmp_path),
        "PATH": f"{stub.parent}{os.pathsep}{os.environ['PATH']}",
    }
    for name in ("Generate Release Notes", "Create Release"):
        result = _run(_release_step("create-release", name), release_repo, **values)
        assert result.returncode == 0, result.stderr

    args = (tmp_path / "gh-args").read_text().splitlines()
    assert args[:3] == ["release", "create", tag]
    assert args[3:6] == [f"dist/{name}" for name in files]
    assert {"--draft", "--verify-tag"} <= set(args)
    assert ("--prerelease" in args) == prerelease
    notes = (tmp_path / "notes.md").read_text()
    assert ("second change" in notes) == bool(previous)
    assert ("first change" in notes) != bool(previous)
    assert f"--source-ref refs/tags/{tag}\n" in notes
    assert "--signer-workflow owner/repo/.github/workflows/release.yml \\\n" in notes
