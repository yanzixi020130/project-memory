"""Directory boundaries and opt-in parent/child project metadata."""
from __future__ import annotations

from contextlib import closing
from pathlib import Path
import re
import sqlite3
import stat
from uuid import uuid4


DATABASE = ".project-memory.sqlite3"
MARKER = "<!-- project-memory -->"
BOUNDARY = re.compile(r"<!-- project-memory:(parent|child) ([a-f0-9]{32}) -->")
RULES = {
    "standalone": """For substantive work, use $project-memory at the project root. Start with a
brief, then read changes. Save only new decisions, reusable results or a
necessary handoff. Skip routine progress and unchanged state.""",
    "parent": """Use $project-memory here for shared standards, project archives and reusable
lessons. Resolve the task's target before reading. For work in a child, use
only its root even when launched here. Never fall back to this database.
Keep mandatory safety and permission rules in project instructions.""",
    "child": """Use $project-memory at this independent child root, including for nested data.
At first project kickoff use start with relevant topics. On resume use only
the local brief and deltas. Never look up parent or sibling notes during work
unless asked. On explicit whole-project completion follow the skill's close
workflow to publish a concise archive and reusable lessons only.""",
}


def linked(path):
    """Windows junctions are not symlinks on Python 3.10."""
    try:
        attributes = getattr(path.lstat(), "st_file_attributes", 0)
    except FileNotFoundError:
        return False
    return path.is_symlink() or bool(attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def instructions(root):
    override = root / "AGENTS.override.md"
    return override if override.exists() or override.is_symlink() else root / "AGENTS.md"


def boundary(root):
    rules = instructions(root)
    if linked(rules) or (rules.exists() and not rules.is_file()):
        raise ValueError("Project instructions must be a regular file.")
    if not rules.is_file():
        return None
    text = rules.read_text(encoding="utf-8-sig")
    markers = BOUNDARY.findall(text)
    if len(markers) > 1 or (not markers and "<!-- project-memory:" in text):
        raise ValueError("Invalid project memory boundary. Check the managed instructions.")
    return markers[0] if markers else None


def database_uri(root, mode):
    path = root / DATABASE
    if linked(path) or (path.exists() and path.stat().st_nlink > 1):
        raise ValueError("Refusing a linked memory database.")
    return path.as_uri() + "?mode=" + mode


def locate(start, create=False, role=None):
    """Stop at a declared boundary even when its database has disappeared."""
    # Resolving a linked data directory first can silently redirect writes to a sibling.
    start = start.absolute()
    if any(linked(p) for p in (start, *start.parents)):
        raise ValueError("Linked path. Pass the owning project directory explicitly with --root.")
    start = start.resolve()
    if not start.is_dir():
        raise ValueError("Project root must be an existing directory.")
    owner = None
    for p in (start, *start.parents):
        path = p / DATABASE
        scope = boundary(p)
        if scope:
            if owner:
                raise ValueError("Undeclared nested database. Check project ownership.")
            if p != start and role == "child" and scope[0] == "parent":
                return start, None
            if p != start and (scope[0] == "parent" or role):
                raise ValueError("Use the exact parent root or register an independent child.")
            if role and scope[0] != role:
                raise ValueError("Cannot change the existing project role.")
            if not path.is_file():
                raise ValueError("Declared project database missing. Restore it before continuing.")
            return p, scope
        if path.exists() or linked(path):
            if owner or role:
                raise ValueError("Existing database without a matching boundary. No automatic conversion.")
            owner = p
    if role == "child":
        raise ValueError("Initialize a parent project first.")
    if owner or create:
        return owner or start, None
    raise ValueError("Memory not initialized. Run init with an explicit --root.")


def project_info(db, root, marker, schema="main"):
    version = db.execute(f"PRAGMA {schema}.user_version").fetchone()[0]
    if marker is None and version == 1:
        return {"root": str(root), "role": "standalone"}
    if version != 2 or not marker:
        raise ValueError("Memory format or project boundary mismatch. No automatic conversion.")
    row = db.execute(f"SELECT * FROM {schema}.scope WHERE singleton=1").fetchone()
    if not row or (row["role"], row["uid"]) != marker:
        raise ValueError("Project instructions do not match this database.")
    info = dict(row)
    del info["singleton"]
    info["root"] = str(root)
    if info["role"] == "child":
        info["archive_key"] = "projects/" + info["uid"]
    return info


def parent_root(root, expected_uid=None):
    for p in root.parents:
        marker = boundary(p)
        if marker and marker[0] == "parent":
            if expected_uid and marker[1] != expected_uid:
                raise ValueError("Child is bound to a different parent.")
            return p, marker
        if marker or (p / DATABASE).exists():
            break
    raise ValueError("No enclosing parent project found.")


def read_parent(root, expected_uid=None):
    p, marker = parent_root(root, expected_uid)
    db = sqlite3.connect(database_uri(p, "ro"), uri=True, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        project_info(db, p, marker)
        return db
    except Exception:
        db.close()
        raise


def check_new_root(root, role):
    rules = instructions(root)
    if rules.exists() and rules.stat().st_nlink > 1:
        raise ValueError("Refusing to edit hard-linked project instructions.")
    if rules.exists() and MARKER in rules.read_text(encoding="utf-8-sig"):
        raise ValueError("Existing project rules need review before changing ownership.")
    if (root / "PROJECT_MEMORY.md").exists():
        raise ValueError("Check the existing Markdown project's storage policy first.")
    if role == "child":
        with closing(read_parent(root)) as parent:
            return parent.execute("SELECT uid FROM scope").fetchone()[0]
    return None


def initialize(db, root, role, marker, parent_uid):
    if marker:
        return project_info(db, root, marker)
    db.execute("BEGIN IMMEDIATE")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version not in (0, 1) or (role and version):
        raise ValueError("Existing database cannot be converted implicitly.")
    rules = instructions(root)
    if linked(rules) or (rules.exists() and rules.stat().st_nlink > 1):
        raise ValueError("Refusing linked project instructions.")
    previous = rules.read_text(encoding="utf-8-sig") if rules.exists() else ""
    if role and MARKER in previous:
        raise ValueError("Existing project rules need review before changing ownership.")
    db.execute("""CREATE TABLE IF NOT EXISTS changes (
        revision INTEGER PRIMARY KEY AUTOINCREMENT,
        key TEXT NOT NULL, text TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS by_key ON changes(key, revision)")
    db.execute("PRAGMA user_version = 1")
    label = ""
    if role:
        marker = role, uuid4().hex
        db.execute("""CREATE TABLE scope (
            singleton INTEGER PRIMARY KEY CHECK(singleton=1), role TEXT NOT NULL,
            uid TEXT NOT NULL, parent_uid TEXT, phase TEXT NOT NULL, last_close TEXT)""")
        db.execute("INSERT INTO scope VALUES(1,?,?,?,?,NULL)",
                   (*marker, parent_uid, "ready" if role == "child" else "active"))
        if role == "parent":
            db.execute("""CREATE TABLE sources (
                key TEXT NOT NULL, archive TEXT NOT NULL, confidence TEXT NOT NULL,
                body_hash TEXT NOT NULL,
                PRIMARY KEY(key,archive))""")
        db.execute("PRAGMA user_version = 2")
        label = f"<!-- project-memory:{role} {marker[1]} -->\n"
    if MARKER not in previous:
        block = MARKER + "\n" + label + RULES[role or "standalone"] + "\n<!-- /project-memory -->\n"
        with rules.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(("\n\n" if previous else "") + block)
    db.commit()
    return project_info(db, root, marker)
