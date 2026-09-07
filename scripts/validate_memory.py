#!/usr/bin/env python3
"""Validate a PROJECT_MEMORY.md document or its source template."""

from __future__ import annotations

import argparse
from pathlib import Path

from pm_common import print_json, read_text, validate_document


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--template", action="store_true")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    result = validate_document(read_text(args.file), template=args.template)
    if not args.template and result.ok:
        if args.file.name != "PROJECT_MEMORY.md":
            result.errors.append("project memory filename must be PROJECT_MEMORY.md")
        canonical_root = result.metadata.get("canonical_root")
        if not isinstance(canonical_root, str) or Path(canonical_root).resolve() != args.file.resolve().parent:
            result.errors.append(
                "canonical_root does not match the directory containing PROJECT_MEMORY.md"
            )
    if args.as_json:
        print_json(result.as_dict())
    else:
        for error in result.errors:
            print(f"ERROR: {error}")
        for warning in result.warnings:
            print(f"WARNING: {warning}")
        print(
            f"{'valid' if result.ok else 'invalid'}: {args.file} "
            f"({len(result.records)} records, {len(result.warnings)} warnings)"
        )
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
