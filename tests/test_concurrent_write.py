from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from helpers import add_record, initialize, record_block, run_script, sha256

from pm_common import atomic_write, read_text


class ConcurrentWriteTests(unittest.TestCase):
    def test_stale_candidate_cannot_overwrite_newer_revision(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            old_hash = sha256(memory)
            base = read_text(memory)

            first_candidate = root / "first.md"
            first_block = record_block("EVT-20260904-001", "EVT", "op-first")
            atomic_write(
                first_candidate,
                add_record(base, first_block, "EVT-20260904-001", "EVT"),
            )
            first = run_script(
                "apply_memory_update.py",
                memory,
                first_candidate,
                "--expected-sha256",
                old_hash,
                "--operation-id",
                "op-first",
                "--session-id",
                "SES-20260904-A7F2",
            )
            self.assertEqual(first.returncode, 0, first.stderr)

            stale_candidate = root / "stale.md"
            stale_block = record_block("EVT-20260904-002", "EVT", "op-stale")
            atomic_write(
                stale_candidate,
                add_record(base, stale_block, "EVT-20260904-002", "EVT"),
            )
            stale = run_script(
                "apply_memory_update.py",
                memory,
                stale_candidate,
                "--expected-sha256",
                old_hash,
                "--operation-id",
                "op-stale",
                "--session-id",
                "SES-20260904-B8C3",
            )
            self.assertEqual(stale.returncode, 3)
            self.assertIn("status: conflict", stale.stdout)
            current = read_text(memory)
            self.assertIn("op-first", current)
            self.assertNotIn("op-stale", current)


if __name__ == "__main__":
    unittest.main()

