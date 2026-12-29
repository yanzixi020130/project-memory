from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import initialize, run_script

from pm_common import find_memories, read_text, validate_document


class InitTests(unittest.TestCase):
    def test_initializes_one_memory_without_git(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "total"
            child = root / "研发版本" / "src"
            child.mkdir(parents=True)
            memory = initialize(root, "仪表项目")

            self.assertTrue(memory.is_file())
            self.assertEqual(find_memories(child), [memory])
            result = validate_document(read_text(memory))
            self.assertTrue(result.ok, result.errors)
            self.assertEqual(result.metadata["project_name"], "仪表项目")
            self.assertEqual(Path(result.metadata["canonical_root"]), root.resolve())

    def test_repeated_init_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            original = memory.read_bytes()
            result = run_script("init_project_memory.py", root, "--project-name", "Different")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(memory.read_bytes(), original)

    def test_child_init_reuses_ancestor_memory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            child = root / "研发版本"
            child.mkdir()
            result = run_script("init_project_memory.py", child, "--project-name", "Child")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(str(memory.resolve()), result.stdout)
            self.assertFalse((child / "PROJECT_MEMORY.md").exists())

    def test_descendant_memory_blocks_initialization(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "total"
            child = root / "研发版本"
            child.mkdir(parents=True)
            conflict = child / "PROJECT_MEMORY.md"
            conflict.write_text("conflict", encoding="utf-8")
            result = run_script("init_project_memory.py", root, "--project-name", "Total")
            self.assertEqual(result.returncode, 2)
            self.assertIn(str(conflict.resolve()), result.stderr)

    def test_root_and_descendant_memory_are_reported_as_conflict(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            before = memory.read_bytes()
            child = root / "整理版本"
            child.mkdir()
            child_memory = child / "PROJECT_MEMORY.md"
            child_memory.write_bytes(before)
            result = run_script("init_project_memory.py", root, "--project-name", "Total")
            self.assertEqual(result.returncode, 2)
            self.assertIn(str(child_memory.resolve()), result.stderr)
            self.assertEqual(memory.read_bytes(), before)

    def test_multilevel_descendant_memory_is_found(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "total"
            nested = root / "研发版本" / "module" / "deep"
            nested.mkdir(parents=True)
            conflict = nested / "PROJECT_MEMORY.md"
            conflict.write_text("nested conflict", encoding="utf-8")
            result = run_script("init_project_memory.py", root, "--project-name", "Total")
            self.assertEqual(result.returncode, 2)
            self.assertIn(str(conflict.resolve()), result.stderr)

    def test_initialization_does_not_scan_outside_total_root(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root = base / "total"
            outside = base / "outside"
            root.mkdir()
            outside.mkdir()
            (outside / "PROJECT_MEMORY.md").write_text("outside", encoding="utf-8")
            result = run_script("init_project_memory.py", root, "--project-name", "Total")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((root / "PROJECT_MEMORY.md").is_file())
            self.assertTrue((outside / "PROJECT_MEMORY.md").is_file())

    def test_directory_symlink_is_not_followed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root = base / "total"
            outside = base / "outside"
            root.mkdir()
            outside.mkdir()
            (outside / "PROJECT_MEMORY.md").write_text("outside", encoding="utf-8")
            link = root / "linked"
            try:
                link.symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError) as error:
                junction = subprocess.run(
                    ["cmd", "/c", "mklink", "/J", str(link), str(outside)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if junction.returncode != 0:
                    self.skipTest(
                        "directory links are unavailable: "
                        f"symlink={error}; junction={junction.stderr.strip()}"
                    )
            result = run_script("init_project_memory.py", root, "--project-name", "Total")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((root / "PROJECT_MEMORY.md").is_file())


if __name__ == "__main__":
    unittest.main()

