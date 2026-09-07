from __future__ import annotations

import re
import unittest
from pathlib import Path

from helpers import ROOT


class SkillStructureTests(unittest.TestCase):
    def test_required_repository_files_exist(self) -> None:
        required = (
            "SKILL.md",
            "agents/openai.yaml",
            "assets/PROJECT_MEMORY.template.md",
            "assets/global-agents-snippet.md",
            "scripts/verify_repository_state.py",
            "references/repository-verification.md",
            "README.md",
            "LICENSE",
            "CHANGELOG.md",
        )
        for relative in required:
            self.assertTrue((ROOT / relative).is_file(), relative)

    def test_legacy_names_are_absent(self) -> None:
        legacy = re.compile(
            "project" + "_memory_skill|project" + "-memory-skill", re.IGNORECASE
        )
        for path in ROOT.rglob("*"):
            if not path.is_file() or any(
                part in {".git", "__pycache__"} for part in path.parts
            ):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            self.assertIsNone(legacy.search(text), str(path.relative_to(ROOT)))
    def test_skill_frontmatter_and_name(self) -> None:
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        self.assertRegex(text, r"(?m)^name: project-memory$")
        self.assertRegex(text, r"(?m)^description: .{40,1024}$")
        self.assertNotRegex(text, r"(?m)^\s*\[TODO:")

    def test_openai_yaml_enables_implicit_invocation(self) -> None:
        text = (ROOT / "agents" / "openai.yaml").read_text(encoding="utf-8")
        self.assertIn('display_name: "Project Memory"', text)
        self.assertIn("$project-memory", text)
        self.assertIn("allow_implicit_invocation: true", text)
        description = re.search(r'short_description: "([^"]+)"', text)
        self.assertIsNotNone(description)
        self.assertGreaterEqual(len(description.group(1)), 25)
        self.assertLessEqual(len(description.group(1)), 64)


if __name__ == "__main__":
    unittest.main()
