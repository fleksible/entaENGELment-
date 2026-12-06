"""Publish a fresh, review-only branch from the five generated files of this run."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import urlencode

from tools.python_lock import EXPORTS


def api(endpoint: str, **payload):
    args = ["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/{endpoint}"]
    if payload:
        args.extend(["--method", "POST", "--input", "-"])
    return json.loads(
        subprocess.check_output(args, input=json.dumps(payload) if payload else None, text=True)
    )


def publish(directory: Path, number: str, source: str, base: str, repo: str) -> None:
    if not re.fullmatch(r"[1-9]\d*", number) or not re.fullmatch(r"[0-9a-f]{40}", source):
        raise ValueError("Invalid proposal identity")
    branch = f"automation/uv-{number}-{source}"
    query = urlencode({"state": "all", "head": f"{repo.split('/')[0]}:{branch}"})
    if api(f"pulls?{query}"):
        print("A draft was already offered for this source. Leaving it untouched.")
        return

    def ensure_current() -> None:
        pr = api(f"pulls/{number}")
        if not (
            pr["state"] == "open"
            and pr["base"]["ref"] == "main"
            and pr["head"]["repo"]["full_name"] == repo
            and pr["head"]["sha"] == source
            and pr["user"]["login"] == "dependabot[bot]"
            and api("git/ref/heads/main")["object"]["sha"] == base
        ):
            raise ValueError("Proposal or main changed during generation")

    ensure_current()
    # Never apply an artifact as a patch or execute it. Names and modes come from main.
    files = []
    for path in ("uv.lock", *EXPORTS):
        file = directory / path
        if not file.is_file() or file.is_symlink() or file.resolve() != directory.resolve() / path:
            raise ValueError(f"Missing or unsafe output {path}")
        files.append(
            {
                "path": path,
                "type": "blob",
                "mode": "100644",
                "content": file.read_text(encoding="utf-8"),
            }
        )
    base_tree = api(f"git/commits/{base}")["tree"]["sha"]
    tree = api("git/trees", base_tree=base_tree, tree=files)["sha"]
    if tree == base_tree:
        raise ValueError("Empty generated diff")
    refs = api(f"git/matching-refs/heads/{branch}")
    existing = [r["object"]["sha"] for r in refs if r["ref"] == f"refs/heads/{branch}"]
    if existing:
        # Recover a successful branch creation followed by a failed PR request.
        current = api(f"git/commits/{existing[0]}")
        if current["tree"]["sha"] != tree or [p["sha"] for p in current["parents"]] != [base]:
            raise ValueError("Existing branch differs from this candidate")
    else:
        commit = api(
            "git/commits",
            message=f"FOKUS: Rebuild lock and exports for #{number} at {source}",
            parents=[base],
            tree=tree,
        )
        api("git/refs", ref=f"refs/heads/{branch}", sha=commit["sha"])
    ensure_current()
    draft = api(
        "pulls",
        head=branch,
        base="main",
        draft=True,
        title=f"FOKUS: Rebuild Python lock and exports for #{number}",
        body=(
            f"FOKUS: Regenerate the signed updates from #{number} (`{source}`) "
            f"on `{base}` with the pinned uv and all four exports.\n\n"
            "Generated companion for #416. The original bot diff remains separate. "
            "Review the dependency changes and require fresh CI, audit and SBOM results "
            "on this head before any merge. Native updater recovery remains unverified."
        ),
    )
    print(draft["html_url"])


if __name__ == "__main__":
    publish(
        Path(os.environ["RUNNER_TEMP"]) / "candidate",
        os.environ["NUMBER"],
        os.environ["SOURCE"],
        os.environ["GITHUB_SHA"],
        os.environ["GITHUB_REPOSITORY"],
    )
