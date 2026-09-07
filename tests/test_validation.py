from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from helpers import TEMPLATE, add_record, initialize, record_block

from pm_common import read_text, validate_document


class ValidationTests(unittest.TestCase):
    def test_template_is_valid(self) -> None:
        result = validate_document(read_text(TEMPLATE), template=True)
        self.assertTrue(result.ok, result.errors)

    def test_valid_record_is_indexed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            memory = initialize(Path(directory))
            text = read_text(memory)
            block = record_block("DEC-20260904-001", "DEC", "op-decision", status="accepted")
            text = add_record(text, block, "DEC-20260904-001", "DEC")
            result = validate_document(text)
            self.assertTrue(result.ok, result.errors)

    def test_missing_required_section_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            memory = initialize(Path(directory))
            text = read_text(memory).replace("## Current State", "## Missing State")
            result = validate_document(text)
            self.assertFalse(result.ok)
            self.assertTrue(any("Current State" in error for error in result.errors))

    def test_duplicate_operation_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            memory = initialize(Path(directory))
            text = read_text(memory)
            first = record_block("DEC-20260904-001", "DEC", "op-same", status="accepted")
            second = record_block("EVT-20260904-001", "EVT", "op-same")
            text = add_record(text, first, "DEC-20260904-001", "DEC")
            text = add_record(text, second, "EVT-20260904-001", "EVT")
            result = validate_document(text)
            self.assertFalse(result.ok)
            self.assertIn("duplicate operation_id: op-same", result.errors)

    def test_wrong_type_status_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            memory = initialize(Path(directory))
            text = read_text(memory)
            block = record_block("DEC-20260904-001", "DEC", "op-status", status="running")
            text = add_record(text, block, "DEC-20260904-001", "DEC")
            result = validate_document(text)
            self.assertFalse(result.ok)
            self.assertTrue(any("unsupported status" in error for error in result.errors))


if __name__ == "__main__":
    unittest.main()
