#!/usr/bin/env python3
"""Small shared project memory. Python standard library only."""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys


if __package__:
    from . import memory_scope as scope
else:
    import memory_scope as scope


LATEST = "SELECT MAX(revision) FROM changes GROUP BY key"
MATCH = "(instr(lower(text),lower(?))>0 OR instr(lower(key),lower(?))>0)"


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def current(db, key, schema="main"):
    row = db.execute(f"SELECT * FROM {schema}.changes WHERE key=? ORDER BY revision DESC LIMIT 1",
                     (key,)).fetchone()
    return dict(row) if row else {"revision": 0, "key": key, "text": "", "deleted": 1}


def write_note(db, key, text, expected, deleted, schema="main", source_changed=False):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,79}", key):
        raise ValueError("Key must be 1-80 ASCII letters, digits, dots, underscores, slashes or hyphens.")
    if expected < 0:
        raise ValueError("--expect must be a nonnegative revision.")
    if key.startswith("thread/"):
        text = text.strip()
    if not deleted and (not text.strip() or len(text) > 1000):
        raise ValueError("Keep each note nonempty and at most 1000 characters; link to detailed files.")
    old = current(db, key, schema)
    previous = old["text"].strip() if key.startswith("thread/") else old["text"]
    if previous == text and old["deleted"] == deleted and not source_changed:
        return {"status": "unchanged", "key": key, "revision": old["revision"]}, 0
    if old["revision"] != expected:
        return {"status": "conflict", "current": old}, 3
    cursor = db.execute(f"INSERT INTO {schema}.changes(key,text,deleted) VALUES(?,?,?)",
                        (key, text, int(deleted)))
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


def body_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def source_info(db, item, full=False):
    """Keep provenance out of the body and only expand it on exact lookup."""
    if not item["key"].startswith("lessons/") or item.get("deleted"):
        return
    # A previous project cannot verify a later, substantively different conclusion.
    params = body_hash(item["text"]), item["key"]
    grades = dict(db.execute("""SELECT confidence,COUNT(*) FROM sources
        WHERE body_hash=? AND key=? GROUP BY confidence""", params))
    if full:
        item["sources"] = [dict(r) for r in db.execute("""SELECT archive,confidence,
            body_hash=? AS current FROM sources WHERE key=? ORDER BY archive""", params)]
    item["confidence"] = ("multi-project" if grades.get("verified", 0) >= 2 else
                          "verified" if "verified" in grades else
                          "confirmed" if "confirmed" in grades else "provisional")


def knowledge(db, topics, budget, starting):
    """Rank only public, current knowledge. No parent cursor enters the child's stream."""
    if budget < 1500 or len(topics) > 12 or any(not t.strip() for t in topics):
        raise ValueError("Use up to 12 nonempty topics and a budget of at least 1500.")
    terms = list(dict.fromkeys(t.strip().lower() for t in topics))
    score = " + ".join([MATCH] * len(terms)) or ("0" if starting else "1")
    rows = db.execute(f"""
        SELECT revision, ({score}) AS relevance FROM changes
        WHERE revision IN ({LATEST}) AND deleted=0 AND
            (key='project' OR key GLOB 'standards/*' OR
             (relevance>0 AND (key GLOB 'lessons/*' OR key GLOB 'projects/*')))
        ORDER BY key='project' DESC, key GLOB 'standards/*' DESC,
                 relevance DESC, key GLOB 'lessons/*' DESC, revision DESC
    """, [term for term in terms for _ in range(2)])
    result = {"status": "started" if starting else "reference", "items": [], "omitted": 0}
    # Only expand top-ranked rows. Do not fetch provenance for hundreds of omitted notes.
    remaining = budget - len(compact(result)) - 1
    for revision, _ in rows:
        item = dict(db.execute("SELECT key,text,revision FROM changes WHERE revision=?",
                               (revision,)).fetchone())
        source_info(db, item)
        size = len(compact(item)) + bool(result["items"])
        if size > remaining:
            if item["key"] == "project":
                raise ValueError("Parent project note exceeds budget. Increase --budget.")
            result["omitted"] = 1 + sum(1 for _ in rows)
            break
        result["items"].append(item)
        remaining -= size
    while len(compact(result)) + 1 > budget:
        result["items"].pop()
        result["omitted"] += 1
    return result


def validate_close(data):
    if not isinstance(data, dict) or set(data) - {"archive", "expect", "lessons"}:
        raise ValueError("Expected archive, expect and optional lessons.")
    lessons = data.get("lessons", [])
    if not isinstance(lessons, list):
        raise ValueError("lessons must be a list.")
    seen = set()
    for entry in lessons:
        if not isinstance(entry, dict) or set(entry) != {"topic", "text", "expect", "confidence"}:
            raise ValueError("Each lesson needs topic, text, expect and confidence.")
        topic = entry["topic"]
        if (not isinstance(topic, str) or len(topic) > 72 or
                not re.fullmatch(r"[a-z0-9][a-z0-9._-]*(?:/[a-z0-9][a-z0-9._-]*)*", topic)
                or topic in seen):
            raise ValueError("Use unique short lowercase topic names like dataset/grouping.")
        seen.add(topic)
        if entry["confidence"] not in ("verified", "confirmed", "provisional"):
            raise ValueError("Invalid confidence. Multi-project evidence is computed from sources.")
    for entry in [data, *lessons]:
        body = entry.get("archive" if entry is data else "text")
        if not isinstance(body, str) or not body.strip() or len(body) > 1000:
            raise ValueError("Each body must be a nonempty summary of at most 1000 characters.")
        if type(entry.get("expect")) is not int or entry["expect"] < 0:
            raise ValueError("Include a nonnegative expect revision for every note.")


def publish(db, root, info, data):
    """One rollback-journal transaction for the archive, sources, notes and child phase."""
    validate_close(data)
    digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    if info["phase"] == "closed" and info["last_close"] == digest:
        return {"status": "closed", "changed": []}, 0
    if info["phase"] != "active":
        raise ValueError("Start or explicitly reopen this project before closing.")
    p, marker = scope.parent_root(root, info["parent_uid"])
    db.execute("ATTACH DATABASE ? AS hub", (scope.database_uri(p, "rw"),))
    db.execute("BEGIN IMMEDIATE")
    for schema in ("main", "hub"):
        if db.execute(f"PRAGMA {schema}.journal_mode").fetchone()[0] not in ("delete", "truncate", "persist"):
            raise ValueError("Atomic close requires SQLite rollback journals on both databases.")
    parent = scope.project_info(db, p, marker, "hub")
    if parent["uid"] != info["parent_uid"]:
        raise ValueError("Child is bound to a different parent.")
    phase = db.execute("SELECT phase,last_close FROM main.scope").fetchone()
    if phase["phase"] == "closed" and phase["last_close"] == digest:
        return {"status": "closed", "changed": []}, 0
    if phase["phase"] != "active":
        raise ValueError("Concurrent project closure. Check status.")
    archive = info["archive_key"]
    writes = [(archive, data["archive"], data["expect"], None)]
    for lesson in data.get("lessons", []):
        writes.append(("lessons/" + lesson["topic"], lesson["text"], lesson["expect"], lesson["confidence"]))
    changed = []
    for key, text, expected, grade in writes:
        if grade:
            duplicate = db.execute("""SELECT key FROM hub.changes WHERE deleted=0
                AND revision IN (SELECT MAX(revision) FROM hub.changes GROUP BY key)
                AND key GLOB 'lessons/*' AND key!=? AND text=?""", (key, text)).fetchone()
            if duplicate:
                return {"status": "conflict", "current": current(db, duplicate["key"], "hub")}, 3
        source_changed = False
        if grade:
            source_changed = db.execute("""INSERT INTO hub.sources(key,archive,confidence,body_hash)
                VALUES(?,?,?,?) ON CONFLICT(key,archive) DO UPDATE SET
                confidence=excluded.confidence,body_hash=excluded.body_hash
                WHERE confidence!=excluded.confidence OR body_hash!=excluded.body_hash""",
                (key, archive, grade, body_hash(text))).rowcount > 0
        result, code = write_note(db, key, text, expected, False, "hub", source_changed)
        if code:
            return result, code
        if result["status"] == "saved":
            changed.append(key)
    db.execute("UPDATE main.scope SET phase='closed',last_close=?", (digest,))
    db.commit()
    return {"status": "closed", "changed": changed}, 0


def lifecycle(db, root, info, args):
    if args.command == "close":
        raw = args.file.read_text(encoding="utf-8-sig") if args.file else sys.stdin.read()
        return publish(db, root, info, json.loads(raw.lstrip("\ufeff")))
    if args.command == "reopen":
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("UPDATE scope SET phase='active' WHERE phase='closed'").rowcount:
            raise ValueError("Only closed projects can be reopened.")
        db.commit()
        return {"status": "reopened"}, 0
    starting = args.command == "start"
    if starting:
        db.execute("BEGIN IMMEDIATE")
        phase = db.execute("SELECT phase FROM scope").fetchone()[0]
        if phase != "ready":
            return {"status": phase, "items": [], "omitted": 0}, 0
    with closing(scope.read_parent(root, info["parent_uid"])) as parent:
        parent.execute("BEGIN")
        if not starting and args.key is not None:
            if args.topics:
                raise ValueError("Use either --key or topic words.")
            result = current(parent, args.key)
            source_info(parent, result, full=True)
            return result, 0
        result = knowledge(parent, args.topics, args.budget, starting)
    if starting:
        db.execute("UPDATE scope SET phase='active'")
        db.commit()
    return result, 0


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Project root; otherwise discover from cwd.")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="Initialize at --root. Defaults to classic shared memory.")
    role = init.add_mutually_exclusive_group()
    role.add_argument("--parent", dest="role", action="store_const", const="parent")
    role.add_argument("--child", dest="role", action="store_const", const="child")
    commands.add_parser("status", help="Show this project's local role, identity and phase.")
    for name in ("start", "parent"):
        lookup = commands.add_parser(name, help="First kickoff or one explicit read of the parent.")
        lookup.add_argument("topics", nargs="*", help="Short terms for ranking related knowledge.")
        lookup.add_argument("--budget", type=int, default=3000)
        if name == "parent":
            lookup.add_argument("--key", help="Get a specific parent key with its revision.")
    close = commands.add_parser("close", help="Publish a reviewed project archive and optional lessons.")
    payload = close.add_mutually_exclusive_group(required=True)
    payload.add_argument("--stdin", action="store_true")
    payload.add_argument("--file", type=Path)
    commands.add_parser("reopen", help="Resume a completed project locally without a new kickoff.")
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
        role = getattr(args, "role", None)
        root, marker = scope.locate(args.root or Path.cwd(), create, role)
        parent_uid = scope.check_new_root(root, role) if create and role and not marker else None
        writable = args.command in {"put", "forget", "start", "close", "reopen"}
        mode = "rwc" if create and not marker else "rw" if writable else "ro"
        db = sqlite3.connect(scope.database_uri(root, mode), uri=True, timeout=10)
        db.row_factory = sqlite3.Row
        info = (scope.initialize(db, root, role, marker, parent_uid) if create
                else scope.project_info(db, root, marker))
        code = 0
        if create or args.command == "status":
            info.pop("last_close", None)
            result = {"status": "ready", **info}
        elif args.command in {"start", "parent", "close", "reopen"}:
            if info["role"] != "child":
                raise ValueError("This operation requires an independent child project.")
            result, code = lifecycle(db, root, info, args)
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
            db.execute("BEGIN IMMEDIATE")
            result, code = write_note(db, args.key, text, args.expect, deleted)
            if not code:
                if info["role"] == "parent" and deleted and args.key.startswith("lessons/"):
                    db.execute("DELETE FROM sources WHERE key=?", (args.key,))
                db.commit()
        print(compact(result))
        return code
    except (ValueError, OSError, sqlite3.Error, RecursionError) as error:
        print(compact({"error": str(error)}))
        return 2
    finally:
        if db is not None:
            db.close()


if __name__ == "__main__":
    raise SystemExit(main())
