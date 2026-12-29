"""CLI isolation checks for opt-in parent and child projects."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "memory.py"
DATABASE = ".project-memory.sqlite3"

# Observe actual SQLite opens, including reads that return no matching notes.
TRACE = """
import runpy, sys
from pathlib import Path
def trace(event, args):
    if event == "sqlite3.connect":
        print("OPEN", args[0], file=sys.stderr)
sys.addaudithook(trace)
sys.argv = sys.argv[1:]
sys.path.insert(0, str(Path(sys.argv[0]).parent))
runpy.run_path(sys.argv[0], run_name="__main__")
"""


class MemoryScopeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name).resolve()
        self.child = self.parent / "model-a"
        self.child.mkdir()

    def cli(self, root, *args, code=0, cwd=None, local_only=False):
        cmd = [sys.executable, "-B", "-X", "utf8"]
        if local_only:
            cmd.extend(["-c", TRACE])
        cmd.append(str(SCRIPT))
        if root is not None:
            cmd.extend(["--root", str(root)])
        proc = subprocess.run([*cmd, *map(str, args)], cwd=cwd, capture_output=True,
                              text=True, encoding="utf-8", timeout=20)
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        if local_only:
            opened = [line for line in proc.stderr.splitlines() if line.startswith("OPEN ")]
            self.assertTrue(opened, proc.stderr)
            for line in opened:
                self.assertIn(f"model-a/{DATABASE}", line.replace("\\", "/"))
        return json.loads(proc.stdout)

    def setup_pair(self):
        self.cli(self.parent, "init", "--parent")
        self.cli(self.parent, "put", "project", "--text", "parent only", "--expect", 0)
        self.cli(self.child, "init", "--child")

    def test_child_requires_opt_in_and_legacy_components_still_share(self):
        self.cli(self.parent, "init")
        self.cli(self.child, "init", "--child", code=2)
        self.cli(self.child, "init")
        self.assertFalse((self.child / DATABASE).exists())
        self.cli(self.child, "put", "project", "--text", "shared", "--expect", 0)
        self.assertEqual(self.cli(self.parent, "get", "project")["text"], "shared")

    def test_unregistered_folder_cannot_implicitly_use_parent(self):
        self.cli(self.parent, "init", "--parent")
        self.cli(None, "brief", cwd=self.child, code=2)
        self.cli(self.child, "put", "project", "--text", "wrong", "--expect", 0, code=2)
        self.assertEqual(self.cli(self.parent, "get", "project")["revision"], 0)
        self.assertFalse((self.child / DATABASE).exists())

    def test_repeated_init_preserves_rules_and_does_not_open_parent(self):
        rules = self.child / "AGENTS.override.md"
        rules.write_text("Keep local constraints.\n", encoding="utf-8")
        self.setup_pair()
        before = rules.read_bytes()
        self.assertIn(b"Keep local constraints.", before)
        self.assertEqual(before.count(b"<!-- project-memory -->"), 1)
        self.cli(self.child, "init", local_only=True)
        self.cli(self.child, "init", "--child", local_only=True)
        self.assertEqual(rules.read_bytes(), before)
        self.assertFalse((self.child / "AGENTS.md").exists())

    def test_nested_work_and_sibling_use_independent_databases(self):
        self.setup_pair()
        sibling = self.parent / "model-b"
        sibling.mkdir()
        self.cli(sibling, "init", "--child")
        self.cli(sibling, "put", "project", "--text", "sibling only", "--expect", 0)
        deep = self.child / "data" / "labels"
        deep.mkdir(parents=True)
        self.cli(None, "put", "project", "--text", "child only", "--expect", 0,
                 cwd=deep, local_only=True)
        for command in [("brief",), ("read", "--since", 0), ("search", "only", "--history")]:
            rows = self.cli(deep, *command, local_only=True)["items"]
            self.assertEqual([row["text"] for row in rows if row["key"] == "project"],
                             ["child only"])
        parent_before = (self.parent / DATABASE).read_bytes()
        self.assertIn("parent only", str(self.cli(deep, "parent", "parent")))
        saved = self.cli(deep, "get", "project", local_only=True)
        self.assertEqual(saved["text"], "child only")
        self.cli(deep, "forget", "project", "--expect", saved["revision"], local_only=True)
        self.assertEqual(self.cli(sibling, "get", "project")["text"], "sibling only")
        self.assertEqual((self.parent / DATABASE).read_bytes(), parent_before)
        self.assertFalse((deep / DATABASE).exists())

    def test_missing_or_corrupt_child_fails_closed(self):
        self.setup_pair()
        parent_before = (self.parent / DATABASE).read_bytes()
        db = self.child / DATABASE
        db.rename(self.child / "backup")
        for data in (None, b"not a valid SQLite database"):
            if data is not None:
                db.write_bytes(data)
            self.cli(self.child, "brief", code=2)
            self.cli(self.child, "put", "fact/leak", "--text", "wrong", "--expect", 0, code=2)
            self.cli(self.child, "init", code=2)
            self.assertEqual(db.read_bytes() if db.exists() else None, data)
        self.assertEqual((self.parent / DATABASE).read_bytes(), parent_before)

    def test_invalid_parent_does_not_block_local_work(self):
        self.setup_pair()
        (self.parent / DATABASE).write_bytes(b"not a valid SQLite database")
        self.cli(self.child, "put", "project", "--text", "local", "--expect", 0, local_only=True)
        self.cli(self.child, "parent", code=2)
        self.assertEqual(self.cli(self.child, "get", "project", local_only=True)["text"], "local")

    def test_linked_data_cannot_redirect_writes(self):
        self.setup_pair()
        link = self.child / "data"
        if os.name == "nt":
            # A directory junction does not require Windows developer mode.
            import _winapi
            _winapi.CreateJunction(str(self.parent), str(link))
        else:
            link.symlink_to(self.parent, target_is_directory=True)
        try:
            self.cli(link, "put", "fact/leak", "--text", "wrong", "--expect", 0, code=2)
            self.assertTrue(self.cli(self.parent, "get", "fact/leak")["deleted"])
        finally:
            if os.name == "nt":
                link.rmdir()
            else:
                link.unlink()

    def test_hardlinked_instructions_are_untouched(self):
        self.cli(self.parent, "init", "--parent")
        shared = self.parent / "policy.md"
        shared.write_bytes(b"Policy")
        os.link(shared, self.child / "AGENTS.md")
        self.cli(self.child, "init", "--child", code=2)
        self.assertEqual(shared.read_bytes(), b"Policy")
        self.assertFalse((self.child / DATABASE).exists())

    def test_moved_child_cannot_publish_or_read_a_different_parent(self):
        self.setup_pair()
        with tempfile.TemporaryDirectory() as tmp:
            other = Path(tmp).resolve()
            self.cli(other, "init", "--parent")
            moved = self.child.rename(other / self.child.name)
            self.cli(moved, "start", code=2, local_only=True)
            self.cli(moved, "parent", code=2, local_only=True)
            self.assertEqual(self.cli(moved, "status")["phase"], "ready")


if __name__ == "__main__":
    unittest.main()
