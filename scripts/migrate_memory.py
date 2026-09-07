#!/usr/bin/env python3
"""Plan or apply an explicit PROJECT_MEMORY.md schema migration."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pm_common import SCHEMA_VERSION, parse_frontmatter, print_json, read_text, validate_document


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--to", required=True, dest="target")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    text = read_text(args.file)
    metadata, _ = parse_frontmatter(text)
    source = metadata.get("schema_version")
    if args.target != SCHEMA_VERSION:
        print(f"error: this release only supports target schema {SCHEMA_VERSION}", file=sys.stderr)
        return 2
    if source != SCHEMA_VERSION:
        print(
            f"error: no migration path is implemented from {source!r} to {args.target!r}",
            file=sys.stderr,
        )
        return 2
    validation = validate_document(text)
    payload = {
        "status": "no_op" if validation.ok else "invalid_source",
        "dry_run": args.dry_run,
        "source_schema": source,
        "target_schema": args.target,
        "changed": False,
        "validation": validation.as_dict(),
    }
    if args.as_json:
        print_json(payload)
    else:
        print(f"schema {source} already matches target {args.target}; no migration required")
        if not validation.ok:
            for error in validation.errors:
                print(f"ERROR: {error}")
    return 0 if validation.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

