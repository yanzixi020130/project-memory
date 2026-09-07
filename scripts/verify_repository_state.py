#!/usr/bin/env python3
"""Verify registered local Git repositories and artifact evidence without mutating them."""

from __future__ import annotations
import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from pm_common import (
    get_section,
    is_iso_datetime,
    parse_markdown_table,
    print_json,
    read_text,
    resolve_project_path,
    sha256_file,
    sha256_text,
    validate_document,
)


REPOSITORY_ID_RE = re.compile(r"REPO-[A-Z0-9][A-Z0-9-]*")
SHA256_RE = re.compile(r"[0-9a-fA-F]{64}")
COMMIT_RE = re.compile(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})")
EVIDENCE_CLASSES = {"historical_snapshot", "current_state"}


def cell(row: dict[str, str], *headers: str) -> str:
    for header in headers:
        if header in row:
            return row[header].strip()
    return ""


def optional(value: str) -> str | None:
    stripped = value.strip()
    return None if stripped in {"", "-"} else stripped

def run_git(repository: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repository), *arguments],
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def nul_paths(result: subprocess.CompletedProcess[str]) -> list[str]:
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "git command failed")
    return sorted(value for value in result.stdout.split("\0") if value)


def collect_repository_state(repository: Path) -> dict[str, Any]:
    try:
        top_level_result = run_git(repository, "rev-parse", "--show-toplevel")
    except FileNotFoundError:
        return {"is_git": False, "error": "git executable was not found"}
    if top_level_result.returncode != 0:
        return {
            "is_git": False,
            "error": top_level_result.stderr.strip() or "path is not a Git repository",
        }

    top_level = Path(top_level_result.stdout.strip()).resolve()
    branch_result = run_git(repository, "symbolic-ref", "--quiet", "--short", "HEAD")
    detached = branch_result.returncode != 0
    branch = "DETACHED" if detached else branch_result.stdout.strip()
    head_result = run_git(repository, "rev-parse", "HEAD")
    if head_result.returncode != 0:
        return {
            "is_git": True,
            "top_level": str(top_level),
            "error": head_result.stderr.strip() or "repository has no readable HEAD commit",
        }

    staged = nul_paths(run_git(repository, "diff", "--cached", "--name-only", "-z"))
    unstaged = nul_paths(run_git(repository, "diff", "--name-only", "-z"))
    untracked = nul_paths(run_git(repository, "ls-files", "--others", "--exclude-standard", "-z"))
    worktree = {
        "summary": "dirty" if staged or unstaged or untracked else "clean",
        "staged": staged,
        "unstaged": unstaged,
        "untracked": untracked,
    }
    fingerprint_payload = {
        "head": head_result.stdout.strip(),
        "staged": staged,
        "unstaged": unstaged,
        "untracked": untracked,
    }
    worktree_fingerprint = sha256_text(
        json.dumps(fingerprint_payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    )

    remote_result = run_git(repository, "remote", "get-url", "origin")
    remote_url = remote_result.stdout.strip() if remote_result.returncode == 0 else None
    upstream_result = run_git(
        repository, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"
    )
    upstream = upstream_result.stdout.strip() if upstream_result.returncode == 0 else None
    return {
        "is_git": True,
        "top_level": str(top_level),
        "branch": branch,
        "detached": detached,
        "head_commit": head_result.stdout.strip(),
        "worktree": worktree,
        "worktree_fingerprint": worktree_fingerprint,
        "remote_url": remote_url,
        "upstream": upstream,
    }


def repository_rows(text: str) -> list[dict[str, str]]:
    return parse_markdown_table(get_section(text, "Repository Registry"), "Repository ID")


def artifact_rows(text: str) -> list[dict[str, str]]:
    return parse_markdown_table(get_section(text, "Artifact Index"), "Artifact ID")

def verify_repositories(root: Path, rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    prepared: list[dict[str, Any]] = []
    ids = [cell(row, "Repository ID") for row in rows]
    id_counts = Counter(ids)
    path_keys: list[str | None] = []
    for row in rows:
        resolved, path_error = resolve_project_path(root, cell(row, "Relative path"))
        path_keys.append(str(resolved).casefold() if resolved else None)
        prepared.append({"row": row, "path": resolved, "path_error": path_error})
    path_counts = Counter(key for key in path_keys if key is not None)

    reports: list[dict[str, Any]] = []
    for prepared_row, path_key in zip(prepared, path_keys):
        row = prepared_row["row"]
        repository_id = cell(row, "Repository ID")
        relative_path = cell(row, "Relative path")
        role = cell(row, "Role")
        recorded = {
            "branch": cell(row, "Branch"),
            "head_commit": cell(row, "HEAD commit", "Commit"),
            "remote_url": cell(row, "Remote URL", "Remote"),
            "worktree": cell(row, "Worktree"),
            "last_verified_at": cell(row, "Last verified at", "Updated at"),
        }
        report: dict[str, Any] = {
            "repository_id": repository_id,
            "relative_path": relative_path,
            "role": role,
            "status": "unverifiable",
            "recorded": recorded,
            "actual": None,
            "differences": [],
        }
        differences: list[str] = report["differences"]
        if not REPOSITORY_ID_RE.fullmatch(repository_id):
            differences.append("repository_id is missing or invalid")
        if id_counts[repository_id] > 1:
            differences.append("duplicate repository_id")
        if prepared_row["path_error"]:
            differences.append(prepared_row["path_error"])
        if path_key is not None and path_counts[path_key] > 1:
            differences.append("duplicate repository path")
        if not role or role == "-":
            differences.append("role is missing")
        if not recorded["last_verified_at"] or not is_iso_datetime(recorded["last_verified_at"]):
            differences.append("last_verified_at is missing or not timezone-aware ISO-8601")
        if differences:
            reports.append(report)
            continue

        repository = prepared_row["path"]
        if not repository.exists() or not repository.is_dir():
            report["status"] = "missing"
            differences.append("repository path is missing")
            reports.append(report)
            continue
        actual = collect_repository_state(repository)
        report["actual"] = actual
        if not actual.get("is_git") or actual.get("error"):
            differences.append(actual.get("error", "path is not a Git repository"))
            reports.append(report)
            continue
        if Path(actual["top_level"]).resolve() != repository.resolve():
            differences.append("Git top-level does not match registered repository path")
            reports.append(report)
            continue

        for field in ("branch", "head_commit", "worktree"):
            if not optional(recorded[field]):
                differences.append(f"recorded {field} is missing")
        if differences:
            reports.append(report)
            continue

        if recorded["branch"] != actual["branch"]:
            differences.append("branch changed")
        if recorded["head_commit"].casefold() != actual["head_commit"].casefold():
            differences.append("HEAD commit changed")
        if optional(recorded["remote_url"]) != actual["remote_url"]:
            differences.append("remote URL changed")
        if recorded["worktree"] != actual["worktree"]["summary"]:
            differences.append("worktree status changed")
        report["status"] = "stale" if differences else "current"
        reports.append(report)
    return reports

def verify_artifacts(
    root: Path,
    rows: list[dict[str, str]],
    repository_reports: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    repository_by_id = {
        report["repository_id"]: report
        for report in repository_reports
        if report["repository_id"] and "duplicate repository_id" not in report["differences"]
    }
    artifact_ids = [cell(row, "Artifact ID") for row in rows]
    artifact_counts = Counter(artifact_ids)
    reports: list[dict[str, Any]] = []
    for row in rows:
        artifact_id = cell(row, "Artifact ID")
        repository_id = cell(row, "Repository ID")
        relative_path = cell(row, "Relative path", "Path")
        evidence_class = cell(row, "Evidence class")
        captured_at = cell(row, "Captured at")
        captured_commit = cell(row, "Captured commit")
        expected_hash = cell(row, "SHA-256")
        expected_fingerprint = optional(cell(row, "Worktree fingerprint"))
        path, path_error = resolve_project_path(root, relative_path)
        report: dict[str, Any] = {
            "artifact_id": artifact_id,
            "repository_id": repository_id,
            "relative_path": relative_path,
            "evidence_class": evidence_class,
            "status": "unverifiable",
            "captured_at": captured_at,
            "captured_commit": captured_commit,
            "expected_sha256": expected_hash,
            "actual_sha256": None,
            "differences": [],
        }
        differences: list[str] = report["differences"]
        if not artifact_id or artifact_id == "-":
            differences.append("artifact_id is missing")
        if artifact_counts[artifact_id] > 1:
            differences.append("duplicate artifact_id")
        if path_error:
            differences.append(path_error)
        if evidence_class not in EVIDENCE_CLASSES:
            differences.append("evidence_class must be historical_snapshot or current_state")
        if not captured_at or not is_iso_datetime(captured_at):
            differences.append("captured_at is missing or not timezone-aware ISO-8601")
        if not SHA256_RE.fullmatch(expected_hash):
            differences.append("SHA-256 is missing or invalid")
        repository_report = repository_by_id.get(repository_id)
        if repository_id in {"", "-"}:
            differences.append("repository_id is missing")
        elif repository_report is None:
            differences.append("repository_id is not uniquely registered")
        elif repository_report["status"] == "missing":
            report["status"] = "missing"
            differences.append("registered repository is missing")
        elif not repository_report.get("actual") or repository_report["actual"].get("error"):
            differences.append("registered repository cannot be verified")
        if differences:
            reports.append(report)
            continue

        repository_path, _ = resolve_project_path(root, repository_report["relative_path"])
        if path is None or repository_path is None:
            reports.append(report)
            continue
        try:
            path.relative_to(repository_path)
        except ValueError:
            differences.append("artifact path is outside its registered repository")
            reports.append(report)
            continue
        if not path.is_file():
            report["status"] = "missing"
            differences.append("artifact file is missing")
            reports.append(report)
            continue

        actual_hash = sha256_file(path)
        report["actual_sha256"] = actual_hash
        if actual_hash.casefold() != expected_hash.casefold():
            differences.append("artifact SHA-256 changed")
        if not COMMIT_RE.fullmatch(captured_commit):
            differences.append("captured_commit is missing or invalid")
        actual_repository = repository_report["actual"]
        if evidence_class == "current_state":
            if captured_commit.casefold() != actual_repository["head_commit"].casefold():
                differences.append("captured commit is no longer repository HEAD")
            if (
                expected_fingerprint
                and expected_fingerprint.casefold()
                != actual_repository["worktree_fingerprint"].casefold()
            ):
                differences.append("worktree fingerprint changed")
        report["status"] = "stale" if differences else "current"
        reports.append(report)
    return reports

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="Root-level PROJECT_MEMORY.md")
    parser.add_argument("--json", action="store_true", dest="as_json")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.file.is_file():
        print(f"error: project memory does not exist: {args.file}", file=sys.stderr)
        return 2
    memory_path = args.file.resolve()
    text = read_text(memory_path)
    validation = validate_document(text)
    root = memory_path.parent
    canonical_root = validation.metadata.get("canonical_root")
    if not isinstance(canonical_root, str) or Path(canonical_root).resolve() != root:
        validation.errors.append(
            "canonical_root does not match the directory containing PROJECT_MEMORY.md"
        )
    repositories = verify_repositories(root, repository_rows(text))
    artifacts = verify_artifacts(root, artifact_rows(text), repositories)
    statuses = [item["status"] for item in repositories + artifacts]
    payload = {
        "ok": not validation.errors and all(status == "current" for status in statuses),
        "path": str(memory_path),
        "project_root": str(root),
        "local_only": True,
        "remote_verification": "not_performed",
        "validation_errors": validation.errors,
        "repositories": repositories,
        "artifacts": artifacts,
    }
    if args.as_json:
        print_json(payload)
    else:
        for report in repositories:
            print(f"repository {report['repository_id']}: {report['status']}")
            for difference in report["differences"]:
                print(f"  - {difference}")
        for report in artifacts:
            print(f"artifact {report['artifact_id']}: {report['status']}")
            for difference in report["differences"]:
                print(f"  - {difference}")
        print("remote verification: not performed")
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

