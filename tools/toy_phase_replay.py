"""Export or check the fixed, synthetic sample 0 → 1 replay proposed in #423."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import subprocess
from pathlib import Path

from src.tools import toy_resonance_dataset as producer

PRODUCER_SHA256 = "002d3857301225e8075fe2999f1a28d27ba67e5d781fb9ba174386ef8df5dc28"
BASIS = "toy-relative-a-minus-b-v1"
SCHEMA = "toy-phase-replay/v1"


def declared_delta(source_radians: float, seed: int, coupling: float) -> float:
    """One step from sample 0. Sample 1 is deliberately absent from the inputs."""
    rng = random.Random(seed)
    for _ in range(5):  # sample 0: two phase draws, two signal draws, one consent draw
        rng.random()
    drift = -0.02 + 0.02 * (rng.random() - rng.random())
    return (drift - coupling * 0.02 * math.sin(source_radians + drift)) / math.tau


def reference_replay() -> dict:
    digest = hashlib.sha256(Path(producer.__file__).read_bytes()).hexdigest()
    if digest != PRODUCER_SHA256:
        raise ValueError("Producer changed: review the sample and RNG contract before replay")
    n, seed, coupling = 256, 42, 0.35
    run = {"schema": SCHEMA, "producerSha256": digest, "n": n, "seed": seed, "coupling": coupling}
    run_id = hashlib.sha256(
        json.dumps(run, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    samples = producer.generate_mycel_signals(n=n, seed=seed, coupling=coupling)
    delta = declared_delta(samples.phases[0], seed=seed, coupling=coupling)
    slice_id = f"toy:{run_id}:a-minus-b"
    basis = {"unit": "turns", "basisId": BASIS}
    source_provenance = {
        "kind": "calculation",
        "source": "repo:src/tools/toy_resonance_dataset.py",
        "revision": run_id,
        "digest": digest,
        "digestStatus": "VERIFIED",
        "claimLayer": "MODEL",
        "authorityStatus": "derived",
    }

    def snapshot(index: int, half: str, state_id: str) -> dict:
        return {
            **basis,
            "frameId": f"toy:{run_id}:sample:{index}",
            "sliceId": slice_id,
            "sampleIndex": index,
            "sampleCoordinate": samples.t[index],
            "boundary": {"pairId": "B-Q0-Q1", "half": half, "stateId": state_id},
            "quantity": "ToyDataset.phases (a-b)",
            "phase": (samples.phases[index] / math.tau) % 1,
            "handedness": "RIGHT",
            "provenance": {**source_provenance, "locator": f"ToyDataset.phases[{index}]"},
        }

    source = snapshot(0, "EXIT", "hud:N04")
    target = snapshot(1, "ENTRY", "hud:N05")
    recipe = {
        **source_provenance,
        "source": "repo:tools/toy_phase_replay.py",
        "digest": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    transform = {
        **basis,
        "transformId": f"toy:{run_id}:step:0-1:v1",
        "deltaTurns": delta,
        "provenance": {**recipe, "locator": "declared_delta"},
    }
    receipt = {
        **basis,
        "sliceId": slice_id,
        "sourceFrameId": source["frameId"],
        "targetFrameId": target["frameId"],
        "phaseBefore": source["phase"],
        "phaseAfter": target["phase"],
        "handedness": "RIGHT",
        "transformId": transform["transformId"],
        "provenance": {**recipe, "locator": "reference_replay"},
    }
    return {
        "scope": "SIMULATION_PROXY",
        "winding": "NOT_PRESERVED",
        "run": {**run, "id": run_id},
        "source": source,
        "target": target,
        "transform": transform,
        "receipt": receipt,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", type=Path, help="check a saved JSON export against a fresh run")
    args = parser.parse_args()
    reference = reference_replay()
    candidate = json.loads(args.check.read_text(encoding="utf-8")) if args.check else reference
    validator = Path(__file__).with_name("check_toy_phase_replay.mjs")
    result = subprocess.run(
        ["node", "--experimental-strip-types", str(validator)],
        input=json.dumps({"candidate": candidate, "reference": reference}, allow_nan=False),
        text=True,
    )
    if result.returncode:
        raise SystemExit(result.returncode)
    if args.check:
        print("PASS · SIMULATION_PROXY · samples 0 → 1")
    else:
        print(json.dumps(candidate, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
