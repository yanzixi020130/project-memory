#!/usr/bin/env python3
"""Atomically replace a prepared memory document using SHA-256 compare-and-swap."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pm_common import (
    ProjectLock,
    atomic_write,
    now_iso,
    parse_frontmatter,
    print_json,
    read_text,
    replace_frontmatter_values,
    sha256_text,
    validate_document,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("current", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--operation-id", required=True)
    parser.add_argument("--session-id", required=True)
    parser.add_argument("--json", action="store_true", dest="as_json")
    return parser.parse_args()


def emit(payload: dict[str, object], as_json: bool) -> None:
    if as_json:
        print_json(payload)
    else:
        for key, value in payload.items():
            print(f"{key}: {value}")


def main() -> int:
    args = parse_args()
    current_path = args.current.resolve()
    candidate_path = args.candidate.resolve()
    if not current_path.is_file() or not candidate_path.is_file():
        print("error: current and candidate must both exist", file=sys.stderr)
        return 2

    try:
        with ProjectLock(str(current_path)):
            current_text = read_text(current_path)
            current_hash = sha256_text(current_text)
            if args.operation_id in current_text:
                emit(
                    {
                        "status": "already_applied",
                        "path": str(current_path),
                        "operation_id": args.operation_id,
                        "sha256": current_hash,
                    },
                    args.as_json,
                )
                return 0
            if current_hash.casefold() != args.expected_sha256.casefold():
                emit(
                    {
                        "status": "conflict",
                        "path": str(current_path),
                        "expected_sha256": args.expected_sha256,
                        "actual_sha256": current_hash,
                    },
                    args.as_json,
                )
                return 3

            candidate_text = read_text(candidate_path)
            if args.operation_id not in candidate_text:
                print("error: candidate does not contain the supplied operation_id", file=sys.stderr)
                return 2
            current_meta, _ = parse_frontmatter(current_text)
            candidate_meta, _ = parse_frontmatter(candidate_text)
            for key in ("schema_version", "project_id", "canonical_root"):
                if current_meta.get(key) != candidate_meta.get(key):
                    print(f"error: candidate changes protected field {key}", file=sys.stderr)
                    return 2
            revision = current_meta.get("document_revision")
            if not isinstance(revision, int):
                print("error: current document_revision is invalid", file=sys.stderr)
                return 1
            timestamp = now_iso()
            candidate_text = replace_frontmatter_values(
                candidate_text,
                {
                    "document_revision": revision + 1,
                    "updated_at": timestamp,
                    "last_validated_at": timestamp,
                    "last_modified_by_session": args.session_id,
                },
            )
            validation = validate_document(candidate_text)
            if not validation.ok:
                emit(
                    {
                        "status": "invalid_candidate",
                        "errors": validation.errors,
                        "warnings": validation.warnings,
                    },
                    args.as_json,
                )
                return 1
            atomic_write(current_path, candidate_text)
            emit(
                {
                    "status": "applied",
                    "path": str(current_path),
                    "operation_id": args.operation_id,
                    "document_revision": revision + 1,
                    "sha256": sha256_text(candidate_text),
                    "warnings": validation.warnings,
                },
                args.as_json,
            )
            return 0
    except TimeoutError as error:
        print(f"error: {error}", file=sys.stderr)
        return 4


if __name__ == "__main__":
    raise SystemExit(main())

