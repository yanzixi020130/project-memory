#!/usr/bin/env python3
"""Initialize the sole PROJECT_MEMORY.md for a total project."""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from pathlib import Path

from pm_common import (
    MEMORY_FILENAME,
    SCHEMA_VERSION,
    atomic_write,
    find_memories,
    now_iso,
    print_json,
    read_text,
    scan_project_memories,
    validate_document,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Total project root, not a component repository")
    parser.add_argument("--project-name", required=True)
    parser.add_argument(
        "--template",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "assets" / "PROJECT_MEMORY.template.md",
    )
    parser.add_argument("--json", action="store_true", dest="as_json")
    return parser.parse_args()


def escaped_for_quoted_yaml(value: str) -> str:
    encoded = json.dumps(value, ensure_ascii=False)
    return encoded[1:-1]


def emit_conflicts(paths: list[Path], errors: list[str], *, as_json: bool, owner: Path) -> None:
    payload = {
        "created": False,
        "owner_root": str(owner),
        "conflicts": [str(path) for path in paths],
        "scan_errors": errors,
    }
    if as_json:
        print_json(payload)
        return
    for path in paths:
        print(f"error: conflicting project memory: {path}", file=sys.stderr)
    for error in errors:
        print(f"error: {error}", file=sys.stderr)


def reuse_existing(path: Path, *, as_json: bool) -> int:
    result = validate_document(read_text(path))
    payload = {"created": False, "reused": True, "path": str(path), "validation": result.as_dict()}
    if as_json:
        print_json(payload)
    else:
        print(f"existing project memory: {path}")
        print("valid" if result.ok else "invalid")
    return 0 if result.ok else 1


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        print(f"error: total project root is not a directory: {root}", file=sys.stderr)
        return 2
    target = root / MEMORY_FILENAME

    ancestor_memories = [path for path in find_memories(root.parent) if path.parent != root]
    if ancestor_memories:
        if len(ancestor_memories) > 1:
            emit_conflicts(ancestor_memories, [], as_json=args.as_json, owner=root)
            return 2
        owner_memory = ancestor_memories[0]
        owner_root = owner_memory.parent.resolve()
        scan = scan_project_memories(owner_root)
        conflicts = [path for path in scan.paths if path != owner_memory]
        if conflicts or scan.errors:
            emit_conflicts(conflicts, scan.errors, as_json=args.as_json, owner=owner_root)
            return 2
        return reuse_existing(owner_memory, as_json=args.as_json)

    scan = scan_project_memories(root)
    conflicts = [path for path in scan.paths if path != target]
    if target.is_symlink():
        conflicts.insert(0, target)
    if conflicts or scan.errors:
        emit_conflicts(conflicts, scan.errors, as_json=args.as_json, owner=root)
        return 2
    if target.is_file():
        return reuse_existing(target, as_json=args.as_json)
    if target.exists():
        print(f"error: project memory path is not a regular file: {target}", file=sys.stderr)
        return 2

    template = read_text(args.template)
    created_at = now_iso()
    replacements = {
        "{{SCHEMA_VERSION}}": SCHEMA_VERSION,
        "{{DOCUMENT_REVISION}}": "1",
        "{{PROJECT_ID}}": "PRJ-" + uuid.uuid4().hex[:12].upper(),
        "{{PROJECT_NAME_YAML}}": escaped_for_quoted_yaml(args.project_name),
        "{{PROJECT_NAME_DISPLAY}}": args.project_name,
        "{{CANONICAL_ROOT}}": escaped_for_quoted_yaml(str(root)),
        "{{CANONICAL_ROOT_DISPLAY}}": str(root),
        "{{CREATED_AT}}": created_at,
        "{{UPDATED_AT}}": created_at,
    }
    text = template
    for token, value in replacements.items():
        text = text.replace(token, value)
    unresolved = sorted(set(re.findall(r"\{\{[A-Z0-9_]+\}\}", text)))
    if unresolved:
        print(f"error: unresolved template placeholders: {', '.join(unresolved)}", file=sys.stderr)
        return 2
    result = validate_document(text)
    if not result.ok:
        print_json(result.as_dict())
        return 1
    atomic_write(target, text)
    payload = {
        "created": True,
        "path": str(target),
        "project_id": result.metadata["project_id"],
        "schema_version": SCHEMA_VERSION,
        "document_revision": 1,
    }
    if args.as_json:
        print_json(payload)
    else:
        print(f"created: {target}")
        print(f"project_id: {payload['project_id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
