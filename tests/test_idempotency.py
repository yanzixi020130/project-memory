from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from helpers import add_record, initialize, record_block, run_script, sha256

from pm_common import atomic_write, parse_frontmatter, read_text, validate_document


class IdempotencyTests(unittest.TestCase):
    def test_apply_once_then_reports_already_applied(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = initialize(root)
            original_hash = sha256(memory)
            candidate = root / "candidate.md"
            operation_id = "op-idempotent-001"
            block = record_block("EVT-20260904-001", "EVT", operation_id)
            atomic_write(
                candidate,
                add_record(read_text(memory), block, "EVT-20260904-001", "EVT"),
            )

            first = run_script(
                "apply_memory_update.py",
                memory,
                candidate,
                "--expected-sha256",
                original_hash,
                "--operation-id",
                operation_id,
                "--session-id",
                "SES-20260904-A7F2",
            )
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn("status: applied", first.stdout)
            applied = read_text(memory)
            metadata, _ = parse_frontmatter(applied)
            self.assertEqual(metadata["document_revision"], 2)
            self.assertTrue(validate_document(applied).ok)

            second = run_script(
                "apply_memory_update.py",
                memory,
                candidate,
                "--expected-sha256",
                original_hash,
                "--operation-id",
                operation_id,
                "--session-id",
                "SES-20260904-A7F2",
            )
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertIn("status: already_applied", second.stdout)
            self.assertEqual(read_text(memory), applied)


if __name__ == "__main__":
    unittest.main()

