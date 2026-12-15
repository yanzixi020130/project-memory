#!/usr/bin/env python3
"""Small shared project memory. Python standard library only."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sqlite3
import sys


DATABASE = ".project-memory.sqlite3"
RULE = """<!-- project-memory -->
For substantive work, use $project-memory at the project root. Start with a
brief, then read changes. Save only new decisions, reusable results or a
necessary handoff. Skip routine progress and unchanged state.
<!-- /project-memory -->
"""
LATEST = "SELECT MAX(revision) FROM changes GROUP BY key"
MATCH = "(instr(lower(text),lower(?))>0 OR instr(lower(key),lower(?))>0)"


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def root_for(start: Path, create: bool) -> Path:
    start = start.resolve()
    if not start.is_dir():
        raise ValueError("Project root must be an existing directory.")
    owners = [p for p in (start, *start.parents) if (p / DATABASE).exists()]
    if len(owners) > 1:
        raise ValueError("Multiple ancestor memories found; resolve project ownership first.")
    if owners:
        return owners[0]
    if create:
        return start
    raise ValueError("Memory not initialized. Run init with an explicit --root.")


def initialize(db, root):
    db.execute("BEGIN IMMEDIATE")
    db.execute("""CREATE TABLE IF NOT EXISTS changes (
        revision INTEGER PRIMARY KEY AUTOINCREMENT,
        key TEXT NOT NULL, text TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS by_key ON changes(key, revision)")
    db.execute("PRAGMA user_version = 1")
    # Serialize repeated initializations; append only our short rule.
    rules = root / "AGENTS.override.md"
    if not rules.exists():
        rules = root / "AGENTS.md"
    if rules.is_symlink():
        raise ValueError("Refusing to edit linked project instructions.")
    previous = rules.read_text(encoding="utf-8-sig") if rules.exists() else ""
    if "<!-- project-memory -->" not in previous:
        with rules.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(("\n\n" if previous else "") + RULE)
    db.commit()
    return {"status": "ready", "root": str(root)}


def current(db, key):
    row = db.execute("SELECT * FROM changes WHERE key=? ORDER BY revision DESC LIMIT 1",
                     (key,)).fetchone()
    return dict(row) if row else {"revision": 0, "key": key, "text": "", "deleted": 1}


def write_note(db, key, text, expected, deleted):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,79}", key):
        raise ValueError("Key must be 1-80 ASCII letters, digits, dots, underscores, slashes or hyphens.")
    if expected < 0:
        raise ValueError("--expect must be a nonnegative revision.")
    if key.startswith("thread/"):
        text = text.strip()
    if not deleted and (not text.strip() or len(text) > 1000):
        raise ValueError("Keep each note nonempty and at most 1000 characters; link to detailed files.")
    db.execute("BEGIN IMMEDIATE")
    old = current(db, key)
    previous = old["text"].strip() if key.startswith("thread/") else old["text"]
    if previous == text and old["deleted"] == deleted:
        return {"status": "unchanged", "key": key, "revision": old["revision"]}, 0
    if old["revision"] != expected:
        return {"status": "conflict", "current": old}, 3
    cursor = db.execute("INSERT INTO changes(key,text,deleted) VALUES(?,?,?)",
                        (key, text, int(deleted)))
    db.commit()
    return {"status": "saved", "key": key, "revision": cursor.lastrowid}, 0


def snapshot(db, budget):
    if budget < 1500:
        raise ValueError("--budget must be at least 1500 characters.")
    db.execute("BEGIN")
    return db.execute("SELECT COALESCE(MAX(revision),0) FROM changes").fetchone()[0]


def brief(db, query, budget):
    """One selective snapshot. Its cursor tracks future changes, never pagination."""
    if query is not None and not query.strip():
        raise ValueError("Use a nonempty topic or omit it.")
    latest = snapshot(db, budget)
    # Leave note bodies in SQLite until selected. Filter after resolving superseded keys.
    condition = f"AND (key='project' OR {MATCH})" if query else ""
    rows = db.execute(
        f"SELECT key,revision FROM changes WHERE revision IN ({LATEST}) AND deleted=0 "
        f"{condition} ORDER BY revision DESC", (query, query) if query else ())
    # Reserve space for different kinds of evidence before filling by recency.
    first = {}
    rest = []
    threads = 0
    count = 0
    for key, rev in rows:
        count += 1
        group = key.split("/", 1)[0] if "/" in key else ""
        if group == "thread":
            threads += 1
            if threads > 2:
                continue
        if key == "project":
            first["project"] = rev
        elif group in ("thread", "decision", "fact") and group not in first:
            first[group] = rev
        else:
            rest.append(rev)
    result = {"through": latest, "omitted": count, "items": []}
    remaining = budget - len(compact(result)) - 1  # trailing newline
    project = [first.pop("project")] if "project" in first else []
    for rev in project + sorted(first.values(), reverse=True) + rest:
        item = dict(db.execute("SELECT * FROM changes WHERE revision=?", (rev,)).fetchone())
        size = len(compact(item)) + bool(result["items"])
        if size > remaining:
            if not result["items"]:
                raise ValueError("First note exceeds output budget; increase --budget.")
            break
        result["items"].append(item)
        result["omitted"] -= 1
        remaining -= size
    # A stale handoff should never appear ahead of a newer decision or result.
    result["items"].sort(key=lambda x: (x["key"] != "project", -x["revision"]))
    return result


def read_changes(db, since, budget):
    latest = snapshot(db, budget)
    if not 0 <= since <= latest:
        raise ValueError("Invalid cursor; use read --since 0 after restoring or changing projects.")
    result = {"through": since, "more": False, "items": []}
    if since == latest:
        return result
    if since:
        # Scan just the tail and check the existing (key, revision) index for supersession.
        rows = db.execute(
            "SELECT c.* FROM changes c WHERE c.revision>? AND NOT EXISTS "
            "(SELECT 1 FROM changes n WHERE n.key=c.key AND n.revision>c.revision) "
            "ORDER BY c.revision", (since,))
    else:
        rows = db.execute(
            f"SELECT * FROM changes WHERE revision IN ({LATEST}) AND deleted=0 ORDER BY revision")
    remaining = budget - len(compact(dict(result, through=latest))) - 1
    for row in rows:
        item = dict(row)
        size = len(compact(item)) + bool(result["items"])
        if size > remaining:
            if not result["items"]:
                raise ValueError("First note exceeds output budget; increase --budget.")
            result["more"] = True
            return result
        result["items"].append(item)
        result["through"] = item["revision"]
        remaining -= size
    result.update(through=latest, more=False)
    return result


def search(db, query, history, limit):
    if not query.strip() or not 1 <= limit <= 10:
        raise ValueError("Use a nonempty query and --limit between 1 and 10.")
    # instr gives literal substring search, including Chinese and SQL wildcard characters.
    condition = "" if history else f"revision IN ({LATEST}) AND deleted=0 AND "
    rows = db.execute(
        f"SELECT * FROM changes WHERE {condition}{MATCH} "
        "ORDER BY revision DESC LIMIT ?", (query, query, limit))
    items = []
    for row in rows:
        item = dict(row)
        item["text"] = item["text"][:240]
        items.append(item)
    return {"items": items, "history": history}


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Project root; otherwise discover from cwd.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Initialize at --root and append a short project rule.")
    summary = commands.add_parser("brief", help="One bounded handoff, optionally focused on a topic.")
    summary.add_argument("topic", nargs="?", help="Literal substring of a current key or note.")
    summary.add_argument("--budget", type=int, default=2000, help="Total JSON characters, including newline.")
    read = commands.add_parser("read", help="Current notes or changed notes; no historical bodies.")
    read.add_argument("--since", type=int, default=0, help="Last READ through cursor, not a write revision.")
    read.add_argument("--budget", type=int, default=4000, help="Maximum JSON output characters, not tokens.")
    get = commands.add_parser("get", help="Read one key; missing keys have revision 0.")
    get.add_argument("key")
    get.add_argument("--revision", type=int, help="Read this exact historical revision of the key.")
    put = commands.add_parser("put", help="Save one short note using its expected revision.")
    put.add_argument("key")
    source = put.add_mutually_exclusive_group(required=True)
    source.add_argument("--text")
    source.add_argument("--stdin", action="store_true", help="Read UTF-8 text from standard input.")
    source.add_argument("--file", type=Path, help="Read a UTF-8 note file.")
    put.add_argument("--expect", type=int, required=True, help="Key revision from read/get; 0 for a new key.")
    forget = commands.add_parser("forget", help="Archive a key; history remains searchable.")
    forget.add_argument("key")
    forget.add_argument("--expect", type=int, required=True)
    find = commands.add_parser("search", help="Find short current or historical excerpts.")
    find.add_argument("query")
    find.add_argument("--history", action="store_true")
    find.add_argument("--limit", type=int, default=5)
    return parser.parse_args()


def main():
    args = arguments()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdin.reconfigure(encoding="utf-8")
    db = None
    try:
        create = args.command == "init"
        if create and args.root is None:
            raise ValueError("init requires an explicit --root.")
        root = root_for(args.root or Path.cwd(), create)
        path = root / DATABASE
        if path.is_symlink():
            raise ValueError("Refusing a linked memory database.")
        db = sqlite3.connect(path.as_uri() + ("?mode=rwc" if create else "?mode=rw"),
                             uri=True, timeout=10)
        db.row_factory = sqlite3.Row
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version != 1 and not (create and version == 0):
            raise ValueError("Unsupported memory format; no automatic conversion is performed.")
        code = 0
        if create:
            result = initialize(db, root)
        elif args.command == "brief":
            result = brief(db, args.topic, args.budget)
        elif args.command == "read":
            result = read_changes(db, args.since, args.budget)
        elif args.command == "get":
            if args.revision is None:
                result = current(db, args.key)
            else:
                row = db.execute("SELECT * FROM changes WHERE key=? AND revision=?",
                                 (args.key, args.revision)).fetchone()
                if row is None:
                    raise ValueError("No such key/revision.")
                result = dict(row)
        elif args.command == "search":
            result = search(db, args.query, args.history, args.limit)
        else:
            deleted = args.command == "forget"
            text = "" if deleted else (
                args.file.read_text(encoding="utf-8-sig") if args.file else
                sys.stdin.read() if args.stdin else args.text)
            result, code = write_note(db, args.key, text, args.expect, deleted)
        print(compact(result))
        return code
    except (ValueError, OSError, sqlite3.Error) as error:
        print(compact({"error": str(error)}))
        return 2
    finally:
        if db is not None:
            db.close()


if __name__ == "__main__":
    raise SystemExit(main())
