import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tools import toy_phase_replay as replay

ROOT = Path(replay.__file__).resolve().parents[1]


def test_declared_step_uses_source_sample_and_matching_rng():
    for seed in (7, 42, 123):
        phases = replay.producer.generate_mycel_signals(seed=seed).phases
        actual = (phases[1] - phases[0]) / math.tau
        predicted = replay.declared_delta(phases[0], seed, 0.35)
        assert abs(math.remainder(predicted - actual, 1)) < 1e-10
        wrong = replay.declared_delta(phases[0], seed + 1, 0.35)
        assert abs(math.remainder(wrong - actual, 1)) > 1e-10


def test_changed_producer_requires_review(monkeypatch):
    monkeypatch.setattr(replay, "PRODUCER_SHA256", "0" * 64)
    with pytest.raises(ValueError, match="Producer changed"):
        replay.reference_replay()


@pytest.fixture(scope="module")
def exported():
    if not shutil.which("node"):
        pytest.skip("Optional integration requires Node with TypeScript stripping")
    probe = subprocess.run(["node", "--experimental-strip-types", "-e", ""], capture_output=True)
    if probe.returncode:
        pytest.skip("Installed Node lacks TypeScript stripping")
    output = subprocess.check_output([sys.executable, "-m", "tools.toy_phase_replay"], cwd=ROOT)
    return json.loads(output)


def check_saved(path, candidate):
    path.write_text(json.dumps(candidate), encoding="utf-8")
    return subprocess.run(
        [sys.executable, "-m", "tools.toy_phase_replay", "--check", str(path)],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )


def test_export_roundtrip(exported, tmp_path):
    result = check_saved(tmp_path / "replay.json", exported)
    assert result.returncode == 0, result.stderr
    assert "PASS" in result.stdout
    assert exported["source"]["phase"] == pytest.approx(0.9987812395239011, abs=1e-12, rel=0)
    assert exported["target"]["phase"] == pytest.approx(0.9949478544744789, abs=1e-12, rel=0)


@pytest.mark.parametrize(
    ("path", "replacement", "error"),
    [
        (("source", "sampleIndex"), 1, "source"),
        (("target", "boundary", "half"), "EXIT", "target"),
        (("source", "boundary", "stateId"), "hud:N05", "source"),
        (("target", "boundary", "pairId"), "B-Q1-Q3", "target"),
        (("target", "quantity"), "PLV", "target"),
        (("receipt", "sliceId"), "other", "receipt.sliceId"),
        (("receipt", "unit"), "radians", "receipt.unit"),
        (("receipt", "basisId"), "other", "receipt.basisId"),
        (("receipt", "phaseAfter"), 0.5, "receipt.phaseAfter"),
        (("receipt", "provenance", "locator"), "other", "provenance"),
        (("run", "seed"), 7, "run"),
        (("winding",), "PRESERVED", "winding"),
    ],
)
def test_wrong_binding(exported, tmp_path, path, replacement, error):
    candidate = json.loads(json.dumps(exported))
    field = candidate
    for part in path[:-1]:
        field = field[part]
    field[path[-1]] = replacement
    result = check_saved(tmp_path / "wrong.json", candidate)
    assert result.returncode != 0
    assert error in result.stderr


def test_reversed_observations(exported, tmp_path):
    candidate = {**exported, "source": exported["target"], "target": exported["source"]}
    result = check_saved(tmp_path / "reversed.json", candidate)
    assert result.returncode != 0
    assert "Replayed source" in result.stderr


def test_matching_endpoints_do_not_authorize_a_fitted_rule(exported, tmp_path):
    candidate = json.loads(json.dumps(exported))
    fitted = candidate["target"]["phase"] - candidate["source"]["phase"]
    candidate["transform"].update(transformId="fitted", deltaTurns=fitted)
    candidate["receipt"]["transformId"] = "fitted"
    result = check_saved(tmp_path / "fitted.json", candidate)
    assert result.returncode != 0
    assert "Replayed transform" in result.stderr


def test_extra_full_turn_with_original_transform_id(exported, tmp_path):
    candidate = json.loads(json.dumps(exported))
    candidate["transform"]["deltaTurns"] += 1
    result = check_saved(tmp_path / "extra-turn.json", candidate)
    assert result.returncode != 0
    assert "Replayed transform" in result.stderr
