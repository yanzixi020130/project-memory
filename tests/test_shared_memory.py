"""Behavior checks for independent chats sharing a small project memory."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "memory.py"


class SharedMemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def command(self, *args, root=None):
        return [sys.executable, "-X", "utf8", str(SCRIPT),
                "--root", str(root or self.root), *map(str, args)]

    def run_cli(self, *args, code=0, root=None):
        result = subprocess.run(self.command(*args, root=root),
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertTrue(result.stdout.strip(), result.stderr)
        return json.loads(result.stdout)

    def init(self):
        return self.run_cli("init")

    def put(self, key, text, expected=0):
        return self.run_cli("put", key, "--text", text, "--expect", expected)

    def test_new_chat_reads_saved_work_and_existing_chat_reads_only_changes(self):
        self.init()
        a = self.put("thread/a", "A: fixed login. Next: integration test.")
        first = self.run_cli("read")
        self.assertEqual(first["items"][0]["text"], "A: fixed login. Next: integration test.")
        b = self.put("thread/b", "B: added Chinese help; tests passed.")
        delta = self.run_cli("read", "--since", first["through"])
        self.assertEqual([x["key"] for x in delta["items"]], ["thread/b"])
        unchanged = self.run_cli("read", "--since", delta["through"])
        self.assertEqual(unchanged["items"], [])
        self.assertFalse(unchanged["more"])
        self.assertGreater(b["revision"], a["revision"])

    def test_stale_same_key_conflicts_but_other_chat_notes_survive(self):
        self.init()
        first = self.put("decision/storage", "SQLite")
        newer = self.put("decision/storage", "SQLite, local only", first["revision"])
        self.put("thread/b", "Working on tests.")
        conflict = self.run_cli("put", "decision/storage", "--text", "Remote DB",
                                "--expect", first["revision"], code=3)
        self.assertEqual(conflict["current"]["revision"], newer["revision"])
        rows = self.run_cli("read")["items"]
        self.assertEqual({r["key"] for r in rows}, {"decision/storage", "thread/b"})
        self.assertIn("SQLite, local only", [r["text"] for r in rows])

    def test_real_concurrent_writers_preserve_all_different_keys(self):
        self.init()
        processes = [
            subprocess.Popen(self.command("put", f"thread/{i}", "--text", f"work {i}",
                                          "--expect", 0),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, encoding="utf-8")
            for i in range(6)
        ]
        for process in processes:
            out, err = process.communicate(timeout=20)
            self.assertEqual(process.returncode, 0, out + err)
        rows = self.run_cli("read")["items"]
        self.assertEqual(len(rows), 6)
        self.assertEqual(len({r["revision"] for r in rows}), 6)

    def test_competing_writers_cannot_both_replace_the_same_revision(self):
        self.init()
        processes = [
            subprocess.Popen(self.command("put", "project", "--text", f"choice {i}",
                                          "--expect", 0),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, encoding="utf-8")
            for i in range(2)
        ]
        codes = []
        for process in processes:
            out, err = process.communicate(timeout=20)
            self.assertIn(process.returncode, (0, 3), out + err)
            codes.append(process.returncode)
        self.assertEqual(sorted(codes), [0, 3])
        self.assertEqual(len(self.run_cli("read")["items"]), 1)

    def test_other_chat_update_between_read_and_own_write_remains_visible(self):
        self.init()
        self.put("project", "Shared objective")
        cursor = self.run_cli("read")["through"]
        self.put("thread/b", "B discovered a blocker.")
        self.put("thread/a", "A finished a test.")
        delta = self.run_cli("read", "--since", cursor)
        self.assertEqual({r["key"] for r in delta["items"]}, {"thread/a", "thread/b"})

    def test_bounded_pages_do_not_lose_notes_or_deletions(self):
        self.init()
        for i in range(8):
            self.put(f"fact/{i}", "中文内容" * 180)
        cursor = 0
        seen = set()
        for _ in range(10):
            raw = subprocess.run(self.command("read", "--since", cursor, "--budget", 2000),
                                 capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(raw.returncode, 0, raw.stderr)
            self.assertLessEqual(len(raw.stdout), 2000)
            page = json.loads(raw.stdout)
            seen.update(r["key"] for r in page["items"])
            self.assertGreater(page["through"], cursor)
            cursor = page["through"]
            if not page["more"]:
                break
        self.assertEqual(len(seen), 8)
        revision = self.run_cli("get", "fact/0")["revision"]
        self.run_cli("forget", "fact/0", "--expect", revision)
        delta = self.run_cli("read", "--since", cursor)
        self.assertTrue(delta["items"][0]["deleted"])
        self.assertEqual(delta["items"][0]["key"], "fact/0")

    def test_init_reuses_ancestor_and_preserves_project_rules(self):
        rules = self.root / "AGENTS.md"
        rules.write_text("# Rules\nKeep these instructions.\n", encoding="utf-8")
        self.init()
        self.init()
        child = self.root / "component"
        child.mkdir()
        self.run_cli("init", root=child)
        text = rules.read_text(encoding="utf-8")
        self.assertIn("Keep these instructions.", text)
        self.assertEqual(text.count("<!-- project-memory -->"), 1)
        self.assertFalse((child / ".project-memory.sqlite3").exists())
        self.put("project", "Root project")
        self.assertEqual(self.run_cli("read", root=child)["items"][0]["text"], "Root project")

    def test_noop_writes_do_not_grow_revision_and_history_is_searchable(self):
        self.init()
        first = self.put("decision/cache", "Old choice: Redis.")
        retry = self.put("decision/cache", "Old choice: Redis.")
        self.assertEqual(first["revision"], retry["revision"])
        self.assertEqual(retry["status"], "unchanged")
        self.put("decision/cache", "New choice: no cache.", first["revision"])
        self.assertEqual(self.run_cli("search", "Redis")["items"], [])
        history = self.run_cli("search", "Redis", "--history")["items"]
        self.assertEqual(len(history), 1)
        self.assertIn("Redis", history[0]["text"])

    def test_invalid_or_missing_memory_never_silently_creates_one(self):
        self.run_cli("read", code=2)
        self.assertFalse((self.root / ".project-memory.sqlite3").exists())
        self.init()
        self.run_cli("put", "fact/huge", "--text", "x" * 1001, "--expect", 0, code=2)
        self.run_cli("read", "--since", 9999, code=2)
        self.assertEqual(self.run_cli("read")["items"], [])

    def test_brief_bounds_first_read_and_keeps_full_inventory(self):
        self.init()
        self.put("project", "Do not upload data.")
        self.put("decision/model", "Use CPU.")
        self.put("fact/report", "Report in results.md")
        for i in range(6):
            self.put(f"thread/{i}", "记录" * 155)
        summary = self.run_cli("brief")
        self.assertLessEqual(len(json.dumps(summary, ensure_ascii=False, separators=(",", ":"))) + 1, 2000)
        keys = [row["key"] for row in summary["items"]]
        self.assertEqual(keys, ["project", "thread/5", "thread/4", "fact/report", "decision/model"])
        self.assertEqual(summary["omitted"], 4)
        self.assertEqual(len(self.run_cli("read")["items"]), 9)
        self.assertEqual(self.run_cli("brief", "记录")["omitted"], 4)

    def test_topic_brief_finds_old_decisions_but_not_old_revisions_or_archives(self):
        self.init()
        self.put("project", "Local only")
        self.put("thread/stale", "临牌_50% 待检查")
        self.put("decision/plate", "临牌_50% 已完成")
        old = self.put("fact/old", "临牌_50% 旧")
        self.put("fact/old", "不同主题", old["revision"])
        gone = self.put("fact/gone", "临牌_50% 已过期")
        self.run_cli("forget", "fact/gone", "--expect", gone["revision"])
        self.put("thread/unrelated", "临牌_500")
        summary = self.run_cli("brief", "临牌_50%")
        self.assertEqual([r["key"] for r in summary["items"]],
                         ["project", "decision/plate", "thread/stale"])
        self.assertEqual(self.run_cli("brief", "PLATE")["items"][-1]["key"], "decision/plate")
        self.assertEqual(len(self.run_cli("brief", "missing")["items"]), 1)
        self.run_cli("brief", "  ", code=2)

    def test_brief_counts_escaped_json_and_skips_no_future_updates(self):
        self.init()
        self.assertEqual(self.run_cli("brief"), {"through": 0, "omitted": 0, "items": []})
        first = self.put("fact/first", "text" * 200)
        second = self.put("thread/other", '"中' * 330)
        brief = self.run_cli("brief", "--budget", 1500)
        self.assertEqual(brief["omitted"], 1)
        self.assertEqual(brief["items"][0]["text"], '"中' * 330)
        self.assertEqual(brief["through"], second["revision"])
        self.assertEqual(self.run_cli("read", "--since", brief["through"])["items"], [])
        update = self.put("fact/first", "new", first["revision"])
        self.put("fact/first", "latest", update["revision"])
        self.run_cli("forget", "thread/other", "--expect", second["revision"])
        delta = self.run_cli("read", "--since", brief["through"])["items"]
        self.assertEqual([(r["key"], r["text"], r["deleted"]) for r in delta],
                         [("fact/first", "latest", 0), ("thread/other", "", 1)])
        self.run_cli("brief", "--budget", 100, code=2)

    def test_repeated_handoff_with_outer_whitespace_does_not_grow_history(self):
        self.init()
        one = self.put("thread/chat", "Waiting for tests")
        retry = self.put("thread/chat", " Waiting for tests\n", one["revision"])
        self.assertEqual(retry["status"], "unchanged")
        self.assertEqual(self.run_cli("brief")["through"], one["revision"])

    def test_missing_brief_does_not_create_a_database_in_markdown_project(self):
        md = self.root / "PROJECT_MEMORY.md"
        md.write_text("Markdown only", encoding="utf-8")
        self.run_cli("brief", code=2)
        self.assertEqual(md.read_text(encoding="utf-8"), "Markdown only")
        self.assertFalse((self.root / ".project-memory.sqlite3").exists())


if __name__ == "__main__":
    unittest.main()
