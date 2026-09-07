from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from helpers import initialize, run_script


class MigrationTests(unittest.TestCase):
    def test_schema_100_migration_is_no_op(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            memory = initialize(Path(directory))
            before = memory.read_bytes()
            result = run_script(
                "migrate_memory.py", memory, "--to", "1.0.0", "--dry-run", "--json"
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('"status": "no_op"', result.stdout)
            self.assertEqual(memory.read_bytes(), before)

    def test_unknown_target_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            memory = initialize(Path(directory))
            result = run_script("migrate_memory.py", memory, "--to", "2.0.0", "--dry-run")
            self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()

