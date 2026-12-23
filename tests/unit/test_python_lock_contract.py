"""The uv pin, its allowed range and the Dependabot view must stay consistent."""

import re
import tomllib
from fnmatch import fnmatch

import yaml

from tools.python_lock import EXPORTS, ROOT, UV_VERSION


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


def test_dependabot_updates_the_lock_and_never_the_generated_exports():
    config = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text(encoding="utf-8"))
    (entry,) = (e for e in config["updates"] if e["package-ecosystem"] == "uv")
    hidden = [
        path for path in EXPORTS if any(fnmatch(path, glob) for glob in entry["exclude-paths"])
    ]
    assert hidden == list(EXPORTS)
    assert not any(fnmatch("uv.lock", glob) for glob in entry["exclude-paths"])
    assert {"dependency-type": "all"} in entry["allow"]
