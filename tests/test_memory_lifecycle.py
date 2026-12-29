"""Exercise the parent/child workflow through the public CLI."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "memory.py"
LESSON = "lessons/dataset/split"


def summary(archive, text, *, expect=0, lesson_expect=0):
    return {"archive": archive, "expect": expect, "lessons": [
        {"topic": "dataset/split", "text": text, "confidence": "verified",
         "expect": lesson_expect},
    ]}


class MemoryLifecycleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name).resolve()
        self.cli(self.parent, "init", "--parent")
        self.child = self.new_child("extract")

    def new_child(self, name):
        root = self.parent / name
        root.mkdir()
        self.cli(root, "init", "--child")
        return root

    def cli(self, root, *args, payload=None, codes=(0,)):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SCRIPT), "--root", str(root),
             *map(str, args)],
            input=json.dumps(payload, ensure_ascii=False) if payload is not None else None,
            capture_output=True, encoding="utf-8", timeout=30,
        )
        self.assertIn(result.returncode, codes, result.stdout + result.stderr)
        if args[0] == "start" and not result.returncode:
            self.assertLessEqual(len(result.stdout), 3000)
        data = json.loads(result.stdout)
        return data if len(codes) == 1 else result.returncode

    def close(self, child, payload, codes=(0,)):
        return self.cli(child, "close", "--stdin", payload=payload, codes=codes)

    def test_start_and_explicit_parent_query_filter_without_copying(self):
        for key, text in [("project", "训练平台"), ("standards/device", "GPU"),
                          ("thread/private", "材料过程"), ("fact/log", "材料日志")]:
            self.cli(self.parent, "put", key, "--text", text, "--expect", 0)
        old = self.new_child("previous")
        self.cli(old, "start")
        archive = self.cli(old, "status")["archive_key"]
        payload = summary("材料识别已验收", "材料样本按来源分组")
        payload["lessons"].append({"topic": "runtime/cpu", "text": "预热后测延时",
                                   "confidence": "verified", "expect": 0})
        self.close(old, payload)

        state = self.cli(self.child, "status")
        self.assertEqual((state["role"], state["phase"]), ("child", "ready"))
        db = self.parent / ".project-memory.sqlite3"
        before = db.read_bytes()
        first = self.cli(self.child, "start", "材料")
        self.assertEqual(first["status"], "started")
        self.assertEqual(first["omitted"], 0)
        self.assertEqual({r["key"] for r in first["items"]},
                         {"project", "standards/device", archive, LESSON})
        other = self.cli(self.child, "parent", "预热")
        self.assertEqual({r["key"] for r in other["items"]},
                         {"project", "standards/device", "lessons/runtime/cpu"})
        exact = self.cli(self.child, "parent", "--key", LESSON)
        self.assertEqual(exact["text"], "材料样本按来源分组")
        self.assertTrue(exact["sources"])
        self.assertEqual(db.read_bytes(), before)
        self.assertEqual(self.cli(self.child, "search", "材料", "--history")["items"], [])
        db.write_bytes(b"unavailable")
        self.assertEqual(self.cli(self.child, "start", "材料")["items"], [])
        self.assertEqual(self.cli(self.child, "status")["phase"], "active")

    def test_close_is_idempotent_and_reopen_updates_the_same_archive(self):
        self.cli(self.child, "start")
        key = self.cli(self.child, "status")["archive_key"]
        self.assertTrue(key.startswith("projects/"))
        self.cli(self.child, "put", "thread/private", "--text", "临时日志", "--expect", 0)
        first = summary("表格提取基线", "按同源文件分组")
        self.assertEqual(self.close(self.child, first)["status"], "closed")
        self.assertEqual(self.cli(self.child, "status")["phase"], "closed")
        closed = self.cli(self.parent, "read")
        notes = {r["key"]: r for r in closed["items"]}
        self.assertEqual(set(notes), {key, LESSON})
        self.assertEqual(notes[key]["text"], first["archive"])
        self.assertEqual(notes[LESSON]["text"], first["lessons"][0]["text"])
        self.close(self.child, first)
        second = summary("提取模型完成复核", "同源文件和裁块一并分组",
                         expect=notes[key]["revision"], lesson_expect=notes[LESSON]["revision"])
        self.close(self.child, second, codes=(2, 3))
        self.assertEqual(self.cli(self.parent, "read"), closed)
        self.cli(self.child, "reopen")
        self.assertEqual(self.cli(self.child, "status")["phase"], "active")
        self.assertEqual(self.cli(self.child, "start")["items"], [])
        self.close(self.child, second)
        updated = self.cli(self.parent, "read")["items"]
        self.assertEqual({r["key"]: r["text"] for r in updated},
                         {key: second["archive"], LESSON: second["lessons"][0]["text"]})

    def test_invalid_or_stale_lesson_does_not_partially_close(self):
        self.cli(self.child, "start")
        before = self.cli(self.parent, "read")
        self.close(self.child, summary(" ", "invalid summary"), codes=(2,))
        payload = summary("可复用结果", "已有经验")
        payload["lessons"].append({"topic": "eval/metrics", "text": "按来源报告",
                                   "confidence": "verified", "expect": 999})
        self.close(self.child, payload, codes=(3,))
        self.assertEqual(self.cli(self.parent, "read"), before)
        self.assertEqual(self.cli(self.child, "status")["phase"], "active")

    def test_siblings_compete_then_reconcile_one_lesson(self):
        children = [self.child, self.new_child("classify")]
        data = [summary("提取模型", "按原图隔离"), summary("分类模型", "按证件隔离")]
        for child in children:
            self.cli(child, "start")
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(self.close, child, payload, (0, 3))
                    for child, payload in zip(children, data)]
            codes = [job.result() for job in jobs]
        self.assertEqual(sorted(codes), [0, 3])
        winner, loser = codes.index(0), codes.index(3)
        states = [self.cli(child, "status") for child in children]
        self.assertEqual(states[winner]["phase"], "closed")
        self.assertEqual(states[loser]["phase"], "active")
        saved = self.cli(self.parent, "read")["items"]
        self.assertEqual({r["key"] for r in saved}, {states[winner]["archive_key"], LESSON})
        existing = self.cli(children[loser], "parent", "--key", LESSON)
        self.assertEqual(existing["text"], data[winner]["lessons"][0]["text"])
        merged = summary(data[loser]["archive"], "按证件及原图隔离",
                         lesson_expect=existing["revision"])
        self.close(children[loser], merged)
        final = self.cli(children[loser], "parent", "--key", LESSON)
        self.assertEqual(final["text"], "按证件及原图隔离")
        self.assertEqual(len(final["sources"]), 2)
        self.assertEqual(final["confidence"], "verified")
        self.assertEqual(sum(s["current"] for s in final["sources"]), 1)
        saved = self.cli(self.parent, "read")["items"]
        self.assertEqual({r["key"] for r in saved}, {s["archive_key"] for s in states} | {LESSON})

    def test_only_identical_verified_lessons_count_as_multi_project(self):
        self.cli(self.child, "start")
        self.close(self.child, summary("提取", "同源分组"))
        other = self.new_child("classify")
        self.cli(other, "start")
        wrong = summary("分类", "同源分组")
        wrong["lessons"][0]["topic"] = "dataset/duplicate"
        self.close(other, wrong, codes=(3,))
        rev = self.cli(other, "parent", "--key", LESSON)["revision"]
        self.close(other, summary("分类", "同源分组", lesson_expect=rev))
        result = self.cli(other, "parent", "--key", LESSON)
        self.assertEqual(result["confidence"], "multi-project")
        self.assertEqual(len(result["sources"]), 2)
        self.assertGreater(result["revision"], rev)

    def test_no_lesson_required_and_budget_never_marks_failed_start_as_active(self):
        self.cli(self.child, "start", "--budget", 20, codes=(2,))
        self.assertEqual(self.cli(self.child, "status")["phase"], "ready")
        self.cli(self.child, "start")
        self.close(self.child, {"expect": 0, "archive": "仅保留项目背景与结果"})
        self.assertEqual(len(self.cli(self.parent, "read")["items"]), 1)


if __name__ == "__main__":
    unittest.main()
