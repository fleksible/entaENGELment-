"""Rebuild a signed Dependabot proposal using only the trusted base and exact pins."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from packaging.utils import canonicalize_name
from packaging.version import Version

from tools import python_lock
from tools.lockfile_scope_diff import UniqueKeyLoader

FILES = ("uv.lock", *python_lock.EXPORTS)
BOT = "dependabot[bot]"


def proposal(pr: dict, commit: dict, repo: str, base: str, head: str) -> dict[str, str]:
    """Never interpret a PR title, branch name or changelog as a solver argument."""
    if commit["commit"]["verification"]["verified"] is not True:
        raise ValueError("GitHub did not verify the Dependabot commit signature")
    if not (
        pr["state"] == "open"
        and pr["base"]["ref"] == "main"
        and pr["head"]["repo"]["full_name"] == pr["base"]["repo"]["full_name"] == repo
        and pr["head"]["ref"].startswith("dependabot/uv/")
        and pr["user"]["login"] == commit["author"]["login"] == BOT
        and pr["commits"] == 1
        and pr["head"]["sha"] == commit["sha"] == head
        and [p["sha"] for p in commit["parents"]] == [base]
    ):
        raise ValueError("Expected a current, verified, single Dependabot commit on main")
    files = commit["files"]
    if not (
        0 < len(files) == pr["changed_files"] == len({f["filename"] for f in files})
        and all(f["status"] == "modified" and f["filename"] in FILES for f in files)
    ):
        raise ValueError("Only modifications to the lock and its four exports are supported")

    parts = commit["commit"]["message"].split("\n---\n")
    if len(parts) != 2 or "\n...\n" not in parts[1]:
        raise ValueError("Missing or ambiguous Dependabot metadata")
    loader = UniqueKeyLoader(parts[1].split("\n...\n", 1)[0])
    try:
        entries = loader.get_single_data()["updated-dependencies"]
    finally:
        loader.dispose()
    if not isinstance(entries, list) or not entries:
        raise ValueError("No updates to resolve")
    pins: dict[str, str] = {}
    for entry in entries:
        if entry["dependency-group"] not in {"python-lock", "python-lock-security"}:
            raise ValueError("Unexpected update group")
        name = canonicalize_name(entry["dependency-name"], validate=True)
        version = entry["dependency-version"]
        if (
            name in pins
            or not isinstance(version, str)
            or not re.fullmatch(r"\d+(\.\d+)+", version)
        ):
            raise ValueError("Expected unique package names and exact release versions")
        pins[name] = version
    return pins


def check_scope(before: dict, after: dict, pins: dict[str, str]) -> None:
    """Preserve every unselected record, including platform and Python forks."""

    def remainder(lock: dict) -> dict:
        return {**lock, "package": [p for p in lock["package"] if p["name"] not in pins]}

    if remainder(before) != remainder(after):
        raise ValueError("Unexpected change outside the proposed packages")
    for name, version in pins.items():
        old = [p for p in before["package"] if p["name"] == name]
        new = [p for p in after["package"] if p["name"] == name]
        if not (
            len(old) == len(new) == 1
            and old[0]["source"] == new[0]["source"] == {"registry": "https://pypi.org/simple"}
            and Version(old[0]["version"]) < Version(version)
            and new[0]["version"] == version
        ):
            raise ValueError(f"Missing, forked, non-upgrade or unexpected resolution for {name}")


def generate(pr: dict, commit: dict, repo: str, base: str, head: str, output: Path) -> bool:
    pins = proposal(pr, commit, repo, base, head)
    root = python_lock.ROOT
    python_lock.check()
    before = tomllib.loads((root / "uv.lock").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for path in ("pyproject.toml", "uv.lock", "tools/python_lock.py"):
            (work / path).parent.mkdir(exist_ok=True)
            shutil.copyfile(root / path, work / path)
        args = ["uv", "lock", "--no-build"]
        for name, version in pins.items():
            args.extend(["--upgrade-package", f"{name}=={version}"])
        subprocess.run(args, cwd=work, check=True)
        check_scope(before, tomllib.loads((work / "uv.lock").read_text(encoding="utf-8")), pins)
        (work / "Fractalsense").mkdir()
        for command in ("export", "check"):
            subprocess.run([sys.executable, "tools/python_lock.py", command], cwd=work, check=True)

        # Compare the complete generated diff to the signed commit without checking it out.
        generated = {
            path: subprocess.check_output(
                ["git", "hash-object", str(work / path)], text=True
            ).strip()
            for path in FILES
            if (work / path).read_bytes() != (root / path).read_bytes()
        }
        if generated == {f["filename"]: f["sha"] for f in commit["files"]}:
            print("Bot diff already matches the lock and exports. No draft needed.")
            return False
        output.mkdir()
        for path in FILES:
            (output / path).parent.mkdir(exist_ok=True)
            shutil.copyfile(work / path, output / path)
        return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pr", type=Path)
    parser.add_argument("commit", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--head", required=True)
    args = parser.parse_args()
    base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=python_lock.ROOT, text=True)
    generate(
        json.loads(args.pr.read_text(encoding="utf-8")),
        json.loads(args.commit.read_text(encoding="utf-8")),
        args.repo,
        base.strip(),
        args.head,
        args.output,
    )


if __name__ == "__main__":
    main()
