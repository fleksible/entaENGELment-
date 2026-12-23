#!/usr/bin/env python3
"""
receipt_lint.py

Hard-fail on YAML duplicate keys and enforce canonical evidence_ref style.

Why:
- YAML parsers (including PyYAML) silently overwrite duplicate keys by default.
- This creates invisible audit drift (first values are lost).
- Receipts are DRAFT, so we canonicalize now and enforce via CI.

Rules (strict):
- Reject duplicate keys anywhere in a YAML or JSON receipt.
- A directory without any receipt file fails instead of passing unchecked.
- For any `evidence_ref` string, disallow legacy ".json:" notation (use JSON pointer ".json#/..." instead).
"""

from __future__ import annotations

import argparse
from collections.abc import Iterator
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as e:  # pragma: no cover
    raise SystemExit("PyYAML is required. Install with: pip install pyyaml") from e


class DuplicateKeyError(ValueError):
    pass


class NoDuplicateSafeLoader(yaml.SafeLoader):
    """YAML loader that raises on duplicate mapping keys."""

    def construct_mapping(self, node, deep=False):
        mapping = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in mapping:
                # Try to include line/col if available
                mark = getattr(key_node, "start_mark", None)
                loc = ""
                if mark is not None:
                    loc = f" (line {mark.line + 1}, col {mark.column + 1})"
                raise DuplicateKeyError(f"Duplicate key: {key!r}{loc}")
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


def iter_receipt_files(path: Path) -> Iterator[Path]:
    """Yield receipt files; JSON is a YAML subset, so one loader covers both."""
    if path.is_file():
        yield path
        return
    for pattern in ("*.yml", "*.yaml", "*.json"):
        yield from sorted(path.rglob(pattern))


def find_evidence_refs(obj: Any) -> Iterator[str]:
    """Yield evidence_ref string values from a nested YAML structure."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "evidence_ref" and isinstance(v, str):
                yield v
            else:
                yield from find_evidence_refs(v)
    elif isinstance(obj, list):
        for item in obj:
            yield from find_evidence_refs(item)


def is_legacy_manifest_colon(ref: str) -> bool:
    # Disallow "ark_cephalo_manifest_v2.json:dot.path"
    # Allow JSON pointer "ark_cephalo_manifest_v2.json#/..."
    return ".json:" in ref and ".json#/" not in ref


def lint_file(path: Path, strict: bool) -> list[str]:
    errors: list[str] = []
    try:
        # NoDuplicateSafeLoader extends yaml.SafeLoader, so this is not an
        # unsafe load despite bandit's B506 heuristic.
        data = yaml.load(  # nosec B506
            path.read_text(encoding="utf-8"), Loader=NoDuplicateSafeLoader
        )
    except DuplicateKeyError as e:
        errors.append(f"{path}: {e}")
        return errors
    except Exception as e:  # pragma: no cover
        errors.append(f"{path}: YAML parse error: {e}")
        return errors

    for ref in find_evidence_refs(data):
        if is_legacy_manifest_colon(ref):
            errors.append(f"{path}: legacy evidence_ref style detected (use JSON pointer): {ref}")
        # Optional: enforce that manifest refs use JSON pointer
        if strict and ref.endswith(".json"):
            errors.append(f"{path}: evidence_ref missing JSON pointer fragment: {ref}")

    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "path",
        nargs="+",
        help="File or directory of receipts/YAML to lint (e.g. ark/p4/receipts).",
    )
    ap.add_argument(
        "--strict",
        action="store_true",
        help="Enable strict evidence_ref checks (recommended for CI).",
    )
    args = ap.parse_args()

    all_errors: list[str] = []
    checked = 0
    for raw in args.path:
        p = Path(raw)
        if not p.exists():
            all_errors.append(f"{p}: path does not exist")
            continue
        files = list(iter_receipt_files(p))
        if not files:
            all_errors.append(f"{p}: no receipt files found")
        checked += len(files)
        for receipt in files:
            all_errors.extend(lint_file(receipt, strict=args.strict))

    if all_errors:
        print("=== RECEIPT LINT: FAIL ===")
        for e in all_errors:
            print(f"- {e}")
        return 1

    print(f"=== RECEIPT LINT: PASS ({checked} files) ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
