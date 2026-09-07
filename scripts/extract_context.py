#!/usr/bin/env python3
"""Extract a budgeted project-memory briefing without creating another file."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from pm_common import FRONTMATTER_RE, Record, get_section, read_text, validate_document


L0_SECTIONS = (
    "Project Identity",
    "Current State",
    "Component and Scope Registry",
    "Repository Registry",
    "Current Work and Roadmap",
    "Open Problems, Risks, and Blockers",
    "Do-Not-Repeat Registry",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--scope", action="append", default=[])
    parser.add_argument("--version", action="append", default=[])
    parser.add_argument("--record-type", action="append", default=[])
    parser.add_argument("--status", action="append", default=[])
    parser.add_argument("--tag", action="append", default=[])
    parser.add_argument("--path", action="append", default=[], dest="paths")
    parser.add_argument("--query", action="append", default=[])
    parser.add_argument("--budget", type=int, default=12_000, help="Maximum output characters")
    return parser.parse_args()


def contains_any(value: str, needles: list[str]) -> bool:
    lowered = value.casefold()
    return any(needle.casefold() in lowered for needle in needles)


def matches(record: Record, args: argparse.Namespace) -> bool:
    metadata = record.metadata
    if args.scope and not contains_any(metadata.get("scope_ids", ""), args.scope):
        return False
    if args.version and not contains_any(metadata.get("version_ids", ""), args.version):
        return False
    if args.record_type and record.record_type not in {item.upper() for item in args.record_type}:
        return False
    if args.status and metadata.get("status", "").casefold() not in {item.casefold() for item in args.status}:
        return False
    if args.tag and not contains_any(metadata.get("tags", ""), args.tag):
        return False
    if args.paths and not contains_any(metadata.get("affected_paths", ""), args.paths):
        return False
    if args.query and not contains_any(record.block, args.query):
        return False
    return True


def main() -> int:
    args = parse_args()
    if args.budget < 1_000:
        print("error: --budget must be at least 1000 characters", file=sys.stderr)
        return 2
    text = read_text(args.file)
    validation = validate_document(text)
    if not validation.ok:
        for error in validation.errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    frontmatter = FRONTMATTER_RE.search(text)
    parts = ["# Project Memory Briefing"]
    if frontmatter:
        parts.append(frontmatter.group(0).strip())
    for heading in L0_SECTIONS:
        section = get_section(text, heading)
        if section:
            parts.append(section)

    has_filters = any(
        (args.scope, args.version, args.record_type, args.status, args.tag, args.paths, args.query)
    )
    selected = [record for record in validation.records if matches(record, args)]
    if not has_filters:
        selected = selected[-12:]
    if selected:
        parts.append("## Relevant Event Records")
        for record in selected:
            candidate = "\n\n".join(parts + [record.block])
            if len(candidate) > args.budget:
                parts.append(
                    f"> Context budget reached; omitted this and remaining records beginning with {record.record_id}."
                )
                break
            parts.append(record.block)

    output = "\n\n".join(parts).strip() + "\n"
    if len(output) > args.budget:
        output = output[: args.budget - 80].rstrip() + "\n\n> L0 briefing truncated to context budget.\n"
    print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

