#!/usr/bin/env python3
"""Audit project memory for structural drift and maintenance candidates."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from pathlib import Path

from pm_common import (
    MEMORY_FILENAME,
    RECORD_ID_RE,
    get_section,
    print_json,
    read_text,
    scan_project_memories,
    validate_document,
)


INDEX_SECTIONS = (
    "Version Registry",
    "Current Work and Roadmap",
    "Open Problems, Risks, and Blockers",
    "Decision Index",
    "Experiment Index",
    "Artifact Index",
    "Session Index",
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--stale-session-days", type=int, default=7)
    parser.add_argument("--large-file-chars", type=int, default=500_000)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    text = read_text(args.file)
    validation = validate_document(text)
    findings: list[dict[str, str]] = []
    record_ids = {record.record_id for record in validation.records}
    project_root = args.file.resolve().parent

    canonical_root = validation.metadata.get("canonical_root")
    if isinstance(canonical_root, str) and Path(canonical_root).resolve() != args.file.resolve().parent:
        validation.errors.append(
            "canonical_root does not match the directory containing PROJECT_MEMORY.md"
        )

    memory_scan = scan_project_memories(project_root)
    expected_memory = project_root / MEMORY_FILENAME
    if expected_memory not in memory_scan.paths:
        findings.append(
            {
                "severity": "error",
                "kind": "memory_uniqueness",
                "message": f"total project root has no regular {MEMORY_FILENAME}: {expected_memory}",
            }
        )
    for path in memory_scan.paths:
        if path != expected_memory:
            findings.append(
                {
                    "severity": "error",
                    "kind": "memory_uniqueness",
                    "message": f"conflicting project memory inside total project root: {path}",
                }
            )
    for error in memory_scan.errors:
        findings.append(
            {
                "severity": "error",
                "kind": "memory_scope_scan",
                "message": error,
            }
        )

    for error in validation.errors:
        findings.append({"severity": "error", "kind": "validation", "message": error})
    for warning in validation.warnings:
        findings.append({"severity": "warning", "kind": "validation", "message": warning})

    for section_name in INDEX_SECTIONS:
        for record_id in set(RECORD_ID_RE.findall(get_section(text, section_name))):
            if record_id not in record_ids:
                findings.append(
                    {
                        "severity": "warning",
                        "kind": "orphan_index_reference",
                        "message": f"{section_name} references missing record {record_id}",
                    }
                )

    for record in validation.records:
        linked_text = " ".join(
            (record.metadata.get("relations", ""), record.metadata.get("evidence", ""))
        )
        for linked_id in set(RECORD_ID_RE.findall(linked_text)):
            if linked_id not in record_ids:
                findings.append(
                    {
                        "severity": "warning",
                        "kind": "broken_record_reference",
                        "message": f"{record.record_id} references missing record {linked_id}",
                    }
                )

    cutoff = datetime.now().astimezone() - timedelta(days=args.stale_session_days)
    for record in validation.records:
        if record.record_type != "SES" or record.metadata.get("status") != "active":
            continue
        try:
            updated = datetime.fromisoformat(record.metadata["updated_at"].replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        if updated < cutoff:
            findings.append(
                {
                    "severity": "warning",
                    "kind": "stale_active_session",
                    "message": f"{record.record_id} has been active since {updated.isoformat()}",
                }
            )

    if len(text) > args.large_file_chars:
        findings.append(
            {
                "severity": "info",
                "kind": "large_document",
                "message": f"document has {len(text)} characters; prefer filtered extraction",
            }
        )

    payload = {
        "ok": not any(item["severity"] == "error" for item in findings),
        "path": str(args.file.resolve()),
        "document_characters": len(text),
        "record_count": len(validation.records),
        "memory_files": [str(path) for path in memory_scan.paths],
        "skipped_directory_links": [str(path) for path in memory_scan.skipped_directory_links],
        "findings": findings,
    }
    if args.as_json:
        print_json(payload)
    else:
        for item in findings:
            print(f"{item['severity'].upper()} [{item['kind']}]: {item['message']}")
        print(f"audit {'passed' if payload['ok'] else 'failed'}: {len(findings)} findings")
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
