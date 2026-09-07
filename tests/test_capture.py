from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from helpers import add_record, initialize, record_block, run_script

from pm_common import atomic_write, read_text


class CaptureStructureTests(unittest.TestCase):
    def test_budgeted_extract_filters_scope(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            memory = initialize(Path(directory))
            text = read_text(memory)
            research = record_block(
                "EVT-20260904-001", "EVT", "op-research", scope="SCOPE-RESEARCH"
            )
            production = record_block(
                "EVT-20260904-002", "EVT", "op-production", scope="SCOPE-PRODUCTION"
            )
            text = add_record(text, research, "EVT-20260904-001", "EVT")
            text = add_record(text, production, "EVT-20260904-002", "EVT")
            atomic_write(memory, text)

            result = run_script(
                "extract_context.py", memory, "--scope", "SCOPE-RESEARCH", "--budget", 20000
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("EVT-20260904-001", result.stdout)
            self.assertNotIn("EVT-20260904-002", result.stdout)

    def test_session_record_updates_in_place(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            memory = initialize(Path(directory))
            text = read_text(memory)
            session_id = "SES-20260904-A7F2"
            session = record_block(
                session_id, "SES", "op-session-open", status="active", session_id=session_id
            )
            text = add_record(text, session, session_id, "SES")
            updated = text.replace("Test details.", "Checkpoint one; next step is validation.", 1)
            self.assertEqual(updated.count(f"### {session_id} —"), 1)


if __name__ == "__main__":
    unittest.main()

