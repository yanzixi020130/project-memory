from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import initialize, run_script

from pm_common import atomic_write, read_text

TIMESTAMP = "2026-09-04T10:00:00+08:00"



def git(repository: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repository), *arguments],
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError(f"git command failed: {arguments}\n{result.stderr}")
    return result.stdout.strip()


def create_repository(root: Path, name: str, *, remote: str | None = None) -> Path:
    repository = root / name
    repository.mkdir(parents=True)
    git(repository, "init", "-q", "--initial-branch=main")
    git(repository, "config", "user.name", "Project Memory Tests")
    git(repository, "config", "user.email", "project-memory@example.invalid")
    (repository / "tracked.txt").write_text("initial\n", encoding="utf-8")
    git(repository, "add", "tracked.txt")
    git(repository, "commit", "-q", "-m", "initial")
    if remote:
        git(repository, "remote", "add", "origin", remote)
    return repository


def repository_row(
    root: Path,
    repository: Path,
    repository_id: str,
    *,
    branch: str | None = None,
    commit: str | None = None,
    remote: str | None = None,
    worktree: str = "clean",
    relative_path: str | None = None,
) -> str:
    path = relative_path or repository.relative_to(root).as_posix()
    recorded_branch = branch or git(repository, "branch", "--show-current")
    recorded_commit = commit or git(repository, "rev-parse", "HEAD")
    recorded_remote = remote if remote is not None else "-"
    return (
        f"| {repository_id} | SCOPE-TEST | {path} | test role | {recorded_branch} | "
        f"{recorded_commit} | {recorded_remote} | {worktree} | {TIMESTAMP} |"
    )


def artifact_row(
    root: Path,
    repository: Path,
    artifact: Path,
    *,
    evidence_class: str,
    captured_commit: str,
    artifact_id: str = "ART-TEST-001",
    expected_hash: str | None = None,
) -> str:
    digest = expected_hash or hashlib.sha256(artifact.read_bytes()).hexdigest()
    return (
        f"| {artifact_id} | SCOPE-TEST | REPO-TEST | {artifact.relative_to(root).as_posix()} | "
        f"report | {evidence_class} | {TIMESTAMP} | {captured_commit} | {digest} | - | test | validated |"
    )


def set_registry_rows(memory: Path, repositories: list[str], artifacts: list[str] | None = None) -> None:
    text = read_text(memory)
    if repositories:
        text = text.replace(
            "<!-- PM:INDEX:REPOSITORIES -->",
            "\n".join(repositories) + "\n<!-- PM:INDEX:REPOSITORIES -->",
        )
    if artifacts:
        text = text.replace(
            "<!-- PM:INDEX:ARTIFACTS -->",
            "\n".join(artifacts) + "\n<!-- PM:INDEX:ARTIFACTS -->",
        )
    atomic_write(memory, text)


def verify(memory: Path) -> tuple[subprocess.CompletedProcess[str], dict[str, object]]:
    result = run_script("verify_repository_state.py", memory, "--json")
    return result, json.loads(result.stdout)

def raw_repository_row(
    repository_id: str,
    relative_path: str,
    *,
    branch: str = "main",
    commit: str = "0" * 40,
    role: str = "test role",
) -> str:
    return (
        f"| {repository_id} | SCOPE-TEST | {relative_path} | {role} | {branch} | "
        f"{commit} | - | clean | {TIMESTAMP} |"
    )


class RepositoryVerificationTests(unittest.TestCase):
    def test_matching_commit_is_current(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            repository = create_repository(root, "研发版本")
            set_registry_rows(memory, [repository_row(root, repository, "REPO-TEST")])
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(payload["repositories"][0]["status"], "current")
            self.assertEqual(payload["repositories"][0]["actual"]["branch"], "main")

    def test_multiple_independent_repositories(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            research = create_repository(root, "研发版本")
            production = create_repository(root, "正式版本")
            rows = [
                repository_row(root, research, "REPO-RESEARCH"),
                repository_row(root, production, "REPO-PRODUCTION"),
            ]
            set_registry_rows(memory, rows)
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(
                [item["status"] for item in payload["repositories"]],
                ["current", "current"],
            )

    def test_head_change_is_stale(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            repository = create_repository(root, "研发版本")
            row = repository_row(root, repository, "REPO-TEST")
            (repository / "tracked.txt").write_text("second\n", encoding="utf-8")
            git(repository, "add", "tracked.txt")
            git(repository, "commit", "-q", "-m", "second")
            set_registry_rows(memory, [row])
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(payload["repositories"][0]["status"], "stale")
            self.assertIn("HEAD commit changed", payload["repositories"][0]["differences"])

    def test_branch_change_is_stale(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            repository = create_repository(root, "研发版本")
            row = repository_row(root, repository, "REPO-TEST")
            git(repository, "checkout", "-q", "-b", "feature")
            set_registry_rows(memory, [row])
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(payload["repositories"][0]["status"], "stale")
            self.assertIn("branch changed", payload["repositories"][0]["differences"])

    def test_remote_url_change_is_stale(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            old_remote = "https://example.invalid/old.git"
            new_remote = "https://example.invalid/new.git"
            repository = create_repository(root, "研发版本", remote=old_remote)
            row = repository_row(root, repository, "REPO-TEST", remote=old_remote)
            git(repository, "remote", "set-url", "origin", new_remote)
            set_registry_rows(memory, [row])
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(payload["repositories"][0]["status"], "stale")
            self.assertIn("remote URL changed", payload["repositories"][0]["differences"])

    def test_dirty_worktree_reports_staged_unstaged_and_untracked(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            repository = create_repository(root, "研发版本")
            row = repository_row(root, repository, "REPO-TEST")
            tracked = repository / "tracked.txt"
            tracked.write_text("staged\n", encoding="utf-8")
            git(repository, "add", "tracked.txt")
            tracked.write_text("unstaged after staged\n", encoding="utf-8")
            (repository / "untracked.txt").write_text("new\n", encoding="utf-8")
            set_registry_rows(memory, [row])
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 1)
            report = payload["repositories"][0]
            self.assertEqual(report["status"], "stale")
            self.assertEqual(report["actual"]["worktree"]["summary"], "dirty")
            self.assertEqual(report["actual"]["worktree"]["staged"], ["tracked.txt"])
            self.assertEqual(report["actual"]["worktree"]["unstaged"], ["tracked.txt"])
            self.assertEqual(report["actual"]["worktree"]["untracked"], ["untracked.txt"])

    def test_missing_repository_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            set_registry_rows(memory, [raw_repository_row("REPO-TEST", "missing")])
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(payload["repositories"][0]["status"], "missing")

    def test_non_git_directory_is_unverifiable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            non_git = root / "整理版本"
            non_git.mkdir()
            set_registry_rows(
                memory,
                [raw_repository_row("REPO-TEST", non_git.relative_to(root).as_posix())],
            )
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(payload["repositories"][0]["status"], "unverifiable")
            self.assertFalse(payload["repositories"][0]["actual"]["is_git"])

    def test_duplicate_repository_id_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            first = create_repository(root, "研发版本")
            second = create_repository(root, "正式版本")
            set_registry_rows(
                memory,
                [
                    repository_row(root, first, "REPO-DUPLICATE"),
                    repository_row(root, second, "REPO-DUPLICATE"),
                ],
            )
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 1)
            self.assertTrue(
                all("duplicate repository_id" in item["differences"] for item in payload["repositories"])
            )

    def test_duplicate_repository_path_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            repository = create_repository(root, "研发版本")
            set_registry_rows(
                memory,
                [
                    repository_row(root, repository, "REPO-FIRST"),
                    repository_row(root, repository, "REPO-SECOND"),
                ],
            )
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 1)
            self.assertTrue(
                all("duplicate repository path" in item["differences"] for item in payload["repositories"])
            )

    def test_absolute_and_parent_path_escape_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root = base / "total"
            outside = base / "outside"
            root.mkdir()
            outside.mkdir()
            memory = initialize(root)
            rows = [
                raw_repository_row("REPO-ABSOLUTE", str(outside)),
                raw_repository_row("REPO-PARENT", "../outside"),
            ]
            set_registry_rows(memory, rows)
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 1)
            differences = [item["differences"] for item in payload["repositories"]]
            self.assertTrue(any("absolute path is not allowed" in value for value in differences[0]))
            self.assertTrue(any("path escapes total project root" in value for value in differences[1]))
            self.assertTrue(all(item["actual"] is None for item in payload["repositories"]))

    def test_registered_subdirectory_is_not_accepted_as_git_top_level(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            repository = create_repository(root, "研发版本")
            nested = repository / "nested"
            nested.mkdir()
            row = raw_repository_row("REPO-TEST", nested.relative_to(root).as_posix())
            set_registry_rows(memory, [row])
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 1)
            self.assertIn(
                "Git top-level does not match registered repository path",
                payload["repositories"][0]["differences"],
            )

    def test_modified_artifact_is_stale(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            repository = create_repository(root, "研发版本")
            artifact = repository / "report.json"
            artifact.write_text('{"value": 1}\n', encoding="utf-8")
            git(repository, "add", "report.json")
            git(repository, "commit", "-q", "-m", "add report")
            captured_commit = git(repository, "rev-parse", "HEAD")
            artifact_record = artifact_row(
                root,
                repository,
                artifact,
                evidence_class="current_state",
                captured_commit=captured_commit,
            )
            repository_record = repository_row(root, repository, "REPO-TEST")
            artifact.write_text('{"value": 2}\n', encoding="utf-8")
            set_registry_rows(memory, [repository_record], [artifact_record])
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(payload["artifacts"][0]["status"], "stale")
            self.assertIn("artifact SHA-256 changed", payload["artifacts"][0]["differences"])

    def test_deleted_artifact_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            repository = create_repository(root, "研发版本")
            artifact = repository / "report.json"
            artifact.write_text('{"value": 1}\n', encoding="utf-8")
            git(repository, "add", "report.json")
            git(repository, "commit", "-q", "-m", "add report")
            captured_commit = git(repository, "rev-parse", "HEAD")
            artifact_record = artifact_row(
                root,
                repository,
                artifact,
                evidence_class="current_state",
                captured_commit=captured_commit,
            )
            repository_record = repository_row(root, repository, "REPO-TEST")
            artifact.unlink()
            set_registry_rows(memory, [repository_record], [artifact_record])
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(payload["artifacts"][0]["status"], "missing")

    def test_historical_snapshot_remains_current_after_repository_advances(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            repository = create_repository(root, "研发版本")
            artifact = repository / "report.json"
            artifact.write_text('{"value": 1}\n', encoding="utf-8")
            git(repository, "add", "report.json")
            git(repository, "commit", "-q", "-m", "capture report")
            captured_commit = git(repository, "rev-parse", "HEAD")
            artifact_record = artifact_row(
                root,
                repository,
                artifact,
                evidence_class="historical_snapshot",
                captured_commit=captured_commit,
            )
            (repository / "later.txt").write_text("later\n", encoding="utf-8")
            git(repository, "add", "later.txt")
            git(repository, "commit", "-q", "-m", "later work")
            repository_record = repository_row(root, repository, "REPO-TEST")
            set_registry_rows(memory, [repository_record], [artifact_record])
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(payload["artifacts"][0]["status"], "current")
            self.assertEqual(payload["artifacts"][0]["captured_commit"], captured_commit)

    def test_current_state_reference_is_stale_after_repository_advances(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            repository = create_repository(root, "研发版本")
            artifact = repository / "report.json"
            artifact.write_text('{"value": 1}\n', encoding="utf-8")
            git(repository, "add", "report.json")
            git(repository, "commit", "-q", "-m", "capture report")
            captured_commit = git(repository, "rev-parse", "HEAD")
            artifact_record = artifact_row(
                root,
                repository,
                artifact,
                evidence_class="current_state",
                captured_commit=captured_commit,
            )
            (repository / "later.txt").write_text("later\n", encoding="utf-8")
            git(repository, "add", "later.txt")
            git(repository, "commit", "-q", "-m", "later work")
            repository_record = repository_row(root, repository, "REPO-TEST")
            set_registry_rows(memory, [repository_record], [artifact_record])
            result, payload = verify(memory)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(payload["artifacts"][0]["status"], "stale")
            self.assertIn(
                "captured commit is no longer repository HEAD",
                payload["artifacts"][0]["differences"],
            )
