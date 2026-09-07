from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from helpers import initialize, run_script


class AuditTests(unittest.TestCase):
    def test_fresh_empty_memory_passes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            memory = initialize(Path(directory))
            result = run_script("audit_memory.py", memory, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('"ok": true', result.stdout)

    def test_descendant_memory_fails_uniqueness_audit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            memory = initialize(Path(directory))
            child = memory.parent / "正式版本" / "nested"
            child.mkdir(parents=True)
            conflict = child / "PROJECT_MEMORY.md"
            conflict.write_bytes(memory.read_bytes())
            result = run_script("audit_memory.py", memory, "--json")
            self.assertEqual(result.returncode, 1)
            self.assertIn("memory_uniqueness", result.stdout)


if __name__ == "__main__":
    unittest.main()

