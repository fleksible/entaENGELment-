"""The uv pin, its allowed range and the Dependabot view must stay consistent."""

import re
import subprocess
import tomllib
from fnmatch import fnmatch

import yaml

from tools.python_lock import ROOT, UV_VERSION


def test_every_bootstrap_installs_the_one_pinned_uv():
    pins = {}
    for path in sorted((ROOT / ".github").rglob("*.yml")):
        for version in re.findall(r"uv==([0-9.]+)", path.read_text(encoding="utf-8")):
            pins.setdefault(version, []).append(path.name)
    assert set(pins) == {UV_VERSION}, pins


def test_uv_range_starts_at_the_pin_and_stays_open_for_dependabot():
    """An exact version here blocks Dependabot, which ships its own uv (#416)."""
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert config["tool"]["uv"]["required-version"] == f">={UV_VERSION}"


def declares_packages(text: str) -> bool:
    return any(line.strip() and not line.lstrip().startswith("#") for line in text.splitlines())


def test_uv_lock_is_the_only_active_python_dependency_file():
    """Beside a requirements file Dependabot edits that one and skips the lock (#416)."""
    tracked = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
    assert "uv.lock" in tracked
    active = [
        path
        for path in tracked
        if not path.startswith("NICHTRAUM/")
        and fnmatch(path.rsplit("/", 1)[-1].lower(), "*requirements*.txt")
        and declares_packages((ROOT / path).read_text(encoding="utf-8"))
    ]
    assert active == []


def test_dependabot_reads_transitive_packages_from_the_lock():
    config = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text(encoding="utf-8"))
    (entry,) = (e for e in config["updates"] if e["package-ecosystem"] == "uv")
    assert not any(fnmatch("uv.lock", glob) for glob in entry["exclude-paths"])
    assert {"dependency-type": "all"} in entry["allow"]
