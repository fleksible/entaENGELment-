"""A bot proposal is data. Only the trusted base supplies code and paths."""

from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

from tools import dependabot_uv as uv
from tools import publish_uv_draft as writer

REPO = "owner/example"
BASE = "a" * 40
HEAD = "b" * 40
MESSAGE = """FOKUS: signed group

---
updated-dependencies:
- dependency-name: Foo_Core
  dependency-version: '1.10'
  dependency-group: python-lock
...

Signed-off-by: dependabot[bot]
"""


@pytest.fixture
def source():
    pr = {
        "state": "open",
        "user": {"login": uv.BOT},
        "base": {"ref": "main", "repo": {"full_name": REPO}},
        "head": {"ref": "dependabot/uv/python-lock", "repo": {"full_name": REPO}, "sha": HEAD},
        "commits": 1,
        "changed_files": 1,
    }
    commit = {
        "sha": HEAD,
        "author": {"login": uv.BOT},
        "commit": {"verification": {"verified": True}, "message": MESSAGE},
        "parents": [{"sha": BASE}],
        "files": [{"status": "modified", "filename": "requirements-dev.txt", "sha": "c" * 40}],
    }
    return pr, commit


def test_signed_export_only_proposal(source):
    assert uv.proposal(*source, REPO, BASE, HEAD) == {"foo-core": "1.10"}


@pytest.mark.parametrize(
    "change",
    [
        lambda p, c: p["head"]["repo"].update(full_name="fork/repo"),
        lambda p, c: p["user"].update(login="human"),
        lambda p, c: p.update(state="closed"),
        lambda p, c: p.update(commits=2),
        lambda p, c: p["head"].update(ref="dependabot/npm_and_yarn/example"),
        lambda p, c: c["commit"]["verification"].update(verified=False),
        lambda p, c: c["author"].update(login="human"),
        lambda p, c: c["parents"][0].update(sha="stale"),
        lambda p, c: c.update(sha="stale"),
        lambda p, c: c["files"][0].update(filename="pyproject.toml"),
        lambda p, c: c["files"][0].update(status="renamed"),
        lambda p, c: p.update(changed_files=2),
    ],
)
def test_reject_untrusted_or_partial_inputs(source, change):
    change(*source)
    with pytest.raises(ValueError):
        uv.proposal(*source, REPO, BASE, HEAD)


@pytest.mark.parametrize(
    "message",
    [
        "No signed update data",
        MESSAGE + MESSAGE,
        MESSAGE.replace("1.10", "1.10 --upgrade"),
        MESSAGE.replace("Foo_Core", "--index"),
        MESSAGE.replace("python-lock", "other-group"),
        MESSAGE.replace("1.10", "1.0rc1"),
        MESSAGE.replace("  dependency-group", "  dependency-version: '2.0'\n  dependency-group"),
        MESSAGE.replace(
            "\n...",
            "\n- dependency-name: foo-core\n  dependency-version: '2.0'\n  dependency-group: python-lock\n...",
        ),
    ],
)
def test_only_unambiguous_release_pins(source, message):
    source[1]["commit"]["message"] = message
    with pytest.raises(ValueError):
        uv.proposal(*source, REPO, BASE, HEAD)


def test_resolver_must_preserve_every_other_record_and_metadata():
    old = {"name": "foo", "version": "1.0", "source": {"registry": "https://pypi.org/simple"}}
    other = [{"name": "numpy", "version": version} for version in ("1.0", "2.0")]
    before = {"revision": 1, "package": [old, *other]}
    after = deepcopy(before)
    after["package"][0]["version"] = "1.1"
    uv.check_scope(before, after, {"foo": "1.1"})
    for bad in [
        {**after, "revision": 2},
        {"revision": 1, "package": after["package"][1:]},
        {"revision": 1, "package": after["package"][:-1]},
        {"revision": 1, "package": [*after["package"], old]},
        {"revision": 1, "package": [dict(old, version="1.1", source={"path": "."}), *other]},
    ]:
        with pytest.raises(ValueError):
            uv.check_scope(before, bad, {"foo": "1.1"})
    with pytest.raises(ValueError):
        uv.check_scope(before, after, {"foo": "1.2"})
    with pytest.raises(ValueError):
        uv.check_scope(after, before, {"foo": "1.0"})


def test_generator_skips_an_already_exact_bot_diff(source, tmp_path, monkeypatch):
    base = tmp_path / "base"
    (base / "tools").mkdir(parents=True)
    (base / "Fractalsense").mkdir()
    for path in (*uv.FILES, "tools/python_lock.py", "pyproject.toml"):
        (base / path).write_text("base")
    lock = (
        '[[package]]\nname="foo-core"\nversion="1.0"\nsource={registry="https://pypi.org/simple"}\n'
    )
    (base / "uv.lock").write_text(lock)
    monkeypatch.setattr(uv.python_lock, "ROOT", base)
    monkeypatch.setattr(uv.python_lock, "check", Mock())
    commands = []

    def run(argv, cwd, check):
        commands.append(argv[-1])
        assert check and cwd != base
        if argv[0] == "uv":
            assert argv == ["uv", "lock", "--no-build", "--upgrade-package", "foo-core==1.10"]
            (cwd / "uv.lock").write_text(lock.replace("1.0", "1.10"))
        if argv[-1] == "export":
            for path in uv.python_lock.EXPORTS:
                (cwd / path).write_text("base")

    monkeypatch.setattr(uv.subprocess, "run", run)
    monkeypatch.setattr(uv.subprocess, "check_output", Mock(return_value="c" * 40))
    out = tmp_path / "candidate"
    assert uv.generate(*source, REPO, BASE, HEAD, out)
    assert commands == ["foo-core==1.10", "export", "check"]
    assert (base / "uv.lock").read_text() == lock
    assert all((out / path).is_file() for path in uv.FILES)
    source[1]["files"][0]["filename"] = "uv.lock"
    assert not uv.generate(*source, REPO, BASE, HEAD, tmp_path / "skip")
    assert not (tmp_path / "skip").exists()


@pytest.mark.parametrize("mode", ["new", "duplicate", "changed", "retry", "collision", "symlink"])
def test_writer_can_only_offer_a_fresh_draft(mode, tmp_path, source, monkeypatch):
    for filename in uv.FILES:
        path = tmp_path / filename
        path.parent.mkdir(exist_ok=True)
        path.write_text("checked data")
    (tmp_path / "unexpected").write_text("not published")
    if mode == "symlink":
        path.rename(tmp_path / "moved")
        path.symlink_to(tmp_path / "moved")
    writes = {}
    branch = f"automation/uv-480-{HEAD}"

    def api(endpoint, **body):
        if body:
            writes[endpoint] = body
            return {"sha": "result", "html_url": "draft"}
        if endpoint.startswith("pulls?"):
            assert "state=all" in endpoint
            return [1] if mode == "duplicate" else []
        if endpoint == "pulls/480":
            return source[0]
        if endpoint == "git/ref/heads/main":
            return {"object": {"sha": "changed" if mode == "changed" else BASE}}
        if endpoint == f"git/commits/{BASE}":
            return {"tree": {"sha": "base-tree"}}
        if endpoint == f"git/matching-refs/heads/{branch}":
            if mode in ("retry", "collision"):
                return [{"ref": f"refs/heads/{branch}", "object": {"sha": "prior"}}]
            return []
        assert endpoint == "git/commits/prior"
        return {
            "tree": {"sha": "wrong" if mode == "collision" else "result"},
            "parents": [{"sha": BASE}],
        }

    monkeypatch.setattr(writer, "api", api)
    if mode in ("changed", "collision", "symlink"):
        with pytest.raises(ValueError):
            writer.publish(tmp_path, "480", HEAD, BASE, REPO)
        assert not ({"git/refs", "pulls"} & writes.keys())
        return
    writer.publish(tmp_path, "480", HEAD, BASE, REPO)
    if mode == "duplicate":
        assert not writes
        return
    assert {e["path"] for e in writes["git/trees"]["tree"]} == set(uv.FILES)
    assert writes["pulls"]["draft"] is True and writes["pulls"]["head"] == branch
    assert "#416" in writes["pulls"]["body"] and HEAD in writes["pulls"]["body"]
    if mode == "new":
        assert writes["git/refs"]["ref"] == f"refs/heads/{branch}"
        assert writes["git/commits"]["parents"] == [BASE]
    else:
        assert "git/refs" not in writes


def test_workflow_trust_boundary():
    root = Path(__file__).resolve().parents[2]
    workflow = yaml.safe_load((root / ".github/workflows/dependabot-uv.yml").read_text())
    prepare, publish = (workflow["jobs"][name] for name in ("prepare", "publish"))
    assert prepare["permissions"] == {"contents": "read", "pull-requests": "read"}
    assert publish["needs"] == "prepare" and "ready == 'true'" in publish["if"]
    for job in (prepare, publish):
        assert "refs/heads/main" in job["if"]
        assert job["steps"][0]["with"] == {"ref": "${{ github.sha }}", "persist-credentials": False}
    download = publish["steps"][1]["with"]
    assert download["name"] == prepare["steps"][-1]["with"]["name"]
    assert "run-id" not in download and "repository" not in download
