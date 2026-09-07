"""Shared helpers for the project-memory command-line tools."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


SCHEMA_VERSION = "1.0.0"
MEMORY_FILENAME = "PROJECT_MEMORY.md"
VCS_INTERNAL_DIRS = frozenset({".git", ".hg", ".svn"})

REQUIRED_FRONTMATTER = (
    "schema_version",
    "document_revision",
    "project_id",
    "project_name",
    "canonical_root",
    "created_at",
    "updated_at",
    "last_validated_at",
    "last_compacted_at",
    "last_modified_by_session",
)

REQUIRED_SECTIONS = (
    "Project Identity",
    "Project Invariants",
    "Current State",
    "Component and Scope Registry",
    "Repository Registry",
    "Version Registry",
    "Current Work and Roadmap",
    "Open Problems, Risks, and Blockers",
    "Do-Not-Repeat Registry",
    "Decision Index",
    "Experiment Index",
    "Artifact Index",
    "Session Index",
    "Event Ledger",
    "Memory Maintenance History",
)

REQUIRED_MARKERS = (
    "PM:INDEX:SCOPES",
    "PM:INDEX:REPOSITORIES",
    "PM:INDEX:VERSIONS",
    "PM:INDEX:TASKS",
    "PM:INDEX:ISSUES",
    "PM:INDEX:DO-NOT-REPEAT",
    "PM:INDEX:DECISIONS",
    "PM:INDEX:EXPERIMENTS",
    "PM:INDEX:ARTIFACTS",
    "PM:INDEX:SESSIONS",
    "PM:EVENTS:INSERT",
    "PM:INDEX:MAINTENANCE",
)

RECORD_FIELDS = (
    "record_id",
    "record_type",
    "status",
    "created_at",
    "updated_at",
    "session_id",
    "scope_ids",
    "version_ids",
    "operation_id",
    "tags",
    "affected_paths",
    "relations",
    "evidence",
    "confidence",
)

RECORD_TYPES = {"DEC", "EXP", "VER", "TASK", "ISSUE", "ART", "SES", "EVT"}
STATUSES_BY_TYPE = {
    "DEC": {"proposed", "accepted", "superseded", "reversed"},
    "EXP": {"pre_registered", "running", "completed", "blocked"},
    "VER": {"planned", "candidate", "stable", "production", "superseded", "retired"},
    "TASK": {"planned", "ready", "active", "blocked", "completed", "cancelled"},
    "ISSUE": {"open", "investigating", "mitigated", "resolved", "accepted"},
    "ART": {"expected", "created", "validated", "superseded", "missing"},
    "SES": {"active", "blocked", "closed", "interrupted", "recovered"},
    "EVT": {"recorded", "superseded", "corrected"},
}
INDEX_SECTION_BY_TYPE = {
    "DEC": "Decision Index",
    "EXP": "Experiment Index",
    "VER": "Version Registry",
    "TASK": "Current Work and Roadmap",
    "ISSUE": "Open Problems, Risks, and Blockers",
    "ART": "Artifact Index",
    "SES": "Session Index",
}

FRONTMATTER_RE = re.compile(r"\A---\r?\n(?P<body>.*?)\r?\n---\r?\n", re.DOTALL)
RECORD_RE = re.compile(
    r"<!-- PM:RECORD:BEGIN -->\s*(?P<body>.*?)\s*<!-- PM:RECORD:END -->",
    re.DOTALL,
)
HEADING_RE = re.compile(
    r"^###\s+(?P<id>(?:DEC|EXP|VER|TASK|ISSUE|ART|SES|EVT)-\d{8}-(?:\d{3}|[A-Z0-9]{4}))\s+—\s+(?P<title>.+)$",
    re.MULTILINE,
)
TABLE_ROW_RE = re.compile(r"^\|\s*([^|]+?)\s*\|\s*(.*?)\s*\|\s*$")
RECORD_ID_RE = re.compile(r"\b(?:DEC|EXP|VER|TASK|ISSUE|ART|SES|EVT)-\d{8}-(?:\d{3}|[A-Z0-9]{4})\b")


@dataclass(frozen=True)
class Record:
    record_id: str
    record_type: str
    title: str
    metadata: dict[str, str]
    block: str


@dataclass
class ValidationResult:
    errors: list[str]
    warnings: list[str]
    metadata: dict[str, Any]
    records: list[Record]

    @property
    def ok(self) -> bool:
        return not self.errors

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": self.errors,
            "warnings": self.warnings,
            "metadata": self.metadata,
            "record_count": len(self.records),
        }


@dataclass
class MemoryScanResult:
    paths: list[Path]
    skipped_directory_links: list[Path]
    errors: list[str]


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def parse_scalar(raw: str) -> Any:
    value = raw.strip()
    if value == "null":
        return None
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    if value.startswith('"') and value.endswith('"'):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value[1:-1]
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, Any], tuple[int, int] | None]:
    match = FRONTMATTER_RE.search(text)
    if not match:
        return {}, None
    metadata: dict[str, Any] = {}
    for line in match.group("body").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            continue
        key, raw = line.split(":", 1)
        metadata[key.strip()] = parse_scalar(raw)
    return metadata, match.span()


def replace_frontmatter_values(text: str, updates: dict[str, Any]) -> str:
    match = FRONTMATTER_RE.search(text)
    if not match:
        raise ValueError("missing YAML frontmatter")
    lines = match.group("body").splitlines()
    seen: set[str] = set()
    rendered: list[str] = []
    for line in lines:
        if ":" not in line:
            rendered.append(line)
            continue
        key = line.split(":", 1)[0].strip()
        if key not in updates:
            rendered.append(line)
            continue
        value = updates[key]
        if value is None:
            encoded = "null"
        elif isinstance(value, bool):
            encoded = "true" if value else "false"
        elif isinstance(value, int):
            encoded = str(value)
        else:
            encoded = json.dumps(str(value), ensure_ascii=False)
        rendered.append(f"{key}: {encoded}")
        seen.add(key)
    missing = set(updates) - seen
    if missing:
        raise ValueError(f"frontmatter keys not found: {', '.join(sorted(missing))}")
    new_frontmatter = "---\n" + "\n".join(rendered) + "\n---\n"
    return text[: match.start()] + new_frontmatter + text[match.end() :]


def strip_code(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == "`" and value[-1] == "`":
        return value[1:-1]
    return value


def parse_record(block: str) -> tuple[Record | None, list[str]]:
    errors: list[str] = []
    heading = HEADING_RE.search(block)
    if not heading:
        return None, ["record block has no valid level-three ID heading"]
    metadata: dict[str, str] = {}
    for line in block.splitlines():
        row = TABLE_ROW_RE.match(line)
        if not row:
            continue
        key = strip_code(row.group(1)).strip()
        if key in {"Field", "---"}:
            continue
        metadata[key] = strip_code(row.group(2)).strip()
    for field in RECORD_FIELDS:
        if field not in metadata:
            errors.append(f"{heading.group('id')}: missing metadata field {field}")
    record_id = metadata.get("record_id", heading.group("id"))
    record_type = metadata.get("record_type", record_id.split("-", 1)[0])
    if record_id != heading.group("id"):
        errors.append(f"{heading.group('id')}: heading and record_id disagree")
    if record_type not in RECORD_TYPES:
        errors.append(f"{record_id}: unsupported record_type {record_type}")
    if not record_id.startswith(record_type + "-"):
        errors.append(f"{record_id}: ID prefix and record_type disagree")
    if "#### Summary" not in block:
        errors.append(f"{record_id}: missing Summary subsection")
    if "#### Details" not in block:
        errors.append(f"{record_id}: missing Details subsection")
    status = metadata.get("status", "")
    if record_type in STATUSES_BY_TYPE and status not in STATUSES_BY_TYPE[record_type]:
        errors.append(f"{record_id}: unsupported status {status!r} for {record_type}")
    operation_id = metadata.get("operation_id", "")
    if not operation_id or operation_id == "-":
        errors.append(f"{record_id}: operation_id must identify the logical write")
    session_id = metadata.get("session_id", "")
    if not re.fullmatch(r"SES-\d{8}-[A-Z0-9]{4}", session_id):
        errors.append(f"{record_id}: session_id is invalid")
    return Record(record_id, record_type, heading.group("title").strip(), metadata, block), errors


def parse_records(text: str) -> tuple[list[Record], list[str]]:
    errors: list[str] = []
    begin_count = text.count("<!-- PM:RECORD:BEGIN -->")
    end_count = text.count("<!-- PM:RECORD:END -->")
    if begin_count != end_count:
        errors.append(f"record marker count mismatch: {begin_count} begin, {end_count} end")
    records: list[Record] = []
    for match in RECORD_RE.finditer(text):
        block = "<!-- PM:RECORD:BEGIN -->\n" + match.group("body").strip() + "\n<!-- PM:RECORD:END -->"
        record, record_errors = parse_record(block)
        errors.extend(record_errors)
        if record:
            records.append(record)
    return records, errors


def get_section(text: str, heading: str) -> str:
    pattern = re.compile(
        rf"^##\s+{re.escape(heading)}\s*$\r?\n(?P<body>.*?)(?=^##\s+|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(text)
    return match.group(0).strip() if match else ""


def validate_document(text: str, *, template: bool = False) -> ValidationResult:
    errors: list[str] = []
    warnings: list[str] = []
    metadata, _ = parse_frontmatter(text)
    for key in REQUIRED_FRONTMATTER:
        if key not in metadata:
            errors.append(f"missing frontmatter key: {key}")

    if template:
        required_placeholders = (
            "{{SCHEMA_VERSION}}",
            "{{DOCUMENT_REVISION}}",
            "{{PROJECT_ID}}",
            "{{PROJECT_NAME_YAML}}",
            "{{PROJECT_NAME_DISPLAY}}",
            "{{CANONICAL_ROOT}}",
            "{{CANONICAL_ROOT_DISPLAY}}",
            "{{CREATED_AT}}",
            "{{UPDATED_AT}}",
        )
        for token in required_placeholders:
            if token not in text:
                errors.append(f"missing template placeholder: {token}")
    else:
        if metadata.get("schema_version") != SCHEMA_VERSION:
            errors.append(
                f"unsupported schema_version: {metadata.get('schema_version')!r}; expected {SCHEMA_VERSION}"
            )
        revision = metadata.get("document_revision")
        if not isinstance(revision, int) or revision < 1:
            errors.append("document_revision must be a positive integer")
        project_id = metadata.get("project_id")
        if not isinstance(project_id, str) or not re.fullmatch(r"PRJ-[A-Z0-9]{12}", project_id):
            errors.append("project_id must match PRJ- followed by 12 uppercase letters or digits")
        project_name = metadata.get("project_name")
        if not isinstance(project_name, str) or not project_name.strip():
            errors.append("project_name must be a non-empty string")
        canonical_root = metadata.get("canonical_root")
        if not isinstance(canonical_root, str) or not Path(canonical_root).is_absolute():
            errors.append("canonical_root must be an absolute path")
        for key in ("created_at", "updated_at"):
            value = metadata.get(key)
            if not isinstance(value, str) or not is_iso_datetime(value):
                errors.append(f"{key} must be a timezone-aware ISO-8601 timestamp")
        created = metadata.get("created_at")
        updated = metadata.get("updated_at")
        if isinstance(created, str) and isinstance(updated, str) and is_iso_datetime(created) and is_iso_datetime(updated):
            if datetime.fromisoformat(updated.replace("Z", "+00:00")) < datetime.fromisoformat(
                created.replace("Z", "+00:00")
            ):
                errors.append("updated_at precedes created_at")

    for heading in REQUIRED_SECTIONS:
        count = len(re.findall(rf"^##\s+{re.escape(heading)}\s*$", text, re.MULTILINE))
        if count != 1:
            errors.append(f"required section {heading!r} occurs {count} times")
    for marker in REQUIRED_MARKERS:
        count = text.count(f"<!-- {marker} -->")
        if count != 1:
            errors.append(f"required marker {marker!r} occurs {count} times")

    records, record_errors = parse_records(text)
    errors.extend(record_errors)
    ids = [record.record_id for record in records]
    operations = [record.metadata.get("operation_id", "") for record in records]
    for duplicate in duplicates(ids):
        errors.append(f"duplicate record_id: {duplicate}")
    for duplicate in duplicates([value for value in operations if value and value != "-"]):
        errors.append(f"duplicate operation_id: {duplicate}")

    for record in records:
        for key in ("created_at", "updated_at"):
            value = record.metadata.get(key, "")
            if value and value != "-" and not is_iso_datetime(value):
                errors.append(f"{record.record_id}: {key} is not timezone-aware ISO-8601")
        index_heading = INDEX_SECTION_BY_TYPE.get(record.record_type)
        if index_heading and record.record_id not in get_section(text, index_heading):
            errors.append(f"{record.record_id}: missing from {index_heading}")

    if records and not RECORD_ID_RE.search(get_section(text, "Current State")):
        warnings.append("Current State contains no durable record ID")
    if len(text) > 500_000:
        warnings.append("document exceeds 500,000 characters; use filtered context extraction")
    return ValidationResult(errors, warnings, metadata, records)


def duplicates(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: set[str] = set()
    for value in values:
        if value in seen:
            result.add(value)
        seen.add(value)
    return sorted(result)


def is_iso_datetime(value: str) -> bool:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def find_memories(start: Path) -> list[Path]:
    current = start.resolve()
    if current.is_file():
        current = current.parent
    found: list[Path] = []
    for directory in (current, *current.parents):
        candidate = directory / MEMORY_FILENAME
        if candidate.is_file():
            found.append(candidate)
    return found


def path_is_within(root: Path, candidate: Path) -> bool:
    resolved_root = root.resolve()
    resolved_candidate = candidate.resolve(strict=False)
    try:
        resolved_candidate.relative_to(resolved_root)
    except ValueError:
        return False
    return True


def resolve_project_path(root: Path, raw_path: str) -> tuple[Path | None, str | None]:
    value = strip_code(raw_path).strip()
    if not value or value == "-":
        return None, "path is missing"
    relative = Path(value)
    if relative.is_absolute():
        return None, f"absolute path is not allowed: {value}"
    candidate = (root.resolve() / relative).resolve(strict=False)
    if not path_is_within(root, candidate):
        return None, f"path escapes total project root: {value}"
    return candidate, None


def is_directory_link(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junction = getattr(path, "is_junction", None)
    return bool(is_junction and is_junction())


def scan_project_memories(root: Path) -> MemoryScanResult:
    """Find memory files under root without following directory links."""
    resolved_root = root.resolve()
    paths: list[Path] = []
    skipped: list[Path] = []
    errors: list[str] = []
    stack = [resolved_root]
    while stack:
        directory = stack.pop()
        try:
            entries = list(os.scandir(directory))
        except OSError as error:
            errors.append(f"cannot scan {directory}: {error}")
            continue
        for entry in entries:
            path = Path(entry.path)
            if entry.name == MEMORY_FILENAME:
                try:
                    if entry.is_file(follow_symlinks=False) or entry.is_symlink():
                        paths.append(path.absolute())
                except OSError as error:
                    errors.append(f"cannot inspect {path}: {error}")
                continue
            if entry.name in VCS_INTERNAL_DIRS:
                continue
            try:
                if is_directory_link(path):
                    skipped.append(path.absolute())
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if not path_is_within(resolved_root, path):
                        errors.append(f"directory escaped total project root: {path}")
                        continue
                    stack.append(path)
            except OSError as error:
                errors.append(f"cannot inspect {path}: {error}")
    return MemoryScanResult(sorted(paths, key=lambda item: str(item).casefold()), skipped, errors)


def parse_markdown_table(section: str, required_header: str) -> list[dict[str, str]]:
    lines = section.splitlines()
    for index, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        headers = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if required_header not in headers or index + 1 >= len(lines):
            continue
        separator = [cell.strip() for cell in lines[index + 1].strip().strip("|").split("|")]
        if len(separator) != len(headers) or not all(
            re.fullmatch(r":?-{3,}:?", cell) for cell in separator
        ):
            continue
        rows: list[dict[str, str]] = []
        for row_line in lines[index + 2 :]:
            if not row_line.lstrip().startswith("|"):
                break
            values = [strip_code(cell.strip()) for cell in row_line.strip().strip("|").split("|")]
            if len(values) != len(headers):
                continue
            rows.append(dict(zip(headers, values)))
        return rows
    return []


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="\n",
        delete=False,
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    temporary = Path(handle.name)
    try:
        with handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


class ProjectLock:
    def __init__(self, identity: str, timeout: float = 10.0, stale_after: float = 120.0):
        digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]
        directory = Path(tempfile.gettempdir()) / "project-memory-locks"
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / f"{digest}.lock"
        self.timeout = timeout
        self.stale_after = stale_after
        self.acquired = False

    def __enter__(self) -> "ProjectLock":
        deadline = time.monotonic() + self.timeout
        payload = json.dumps({"pid": os.getpid(), "created_at": time.time()})
        while True:
            try:
                descriptor = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                    handle.write(payload)
                self.acquired = True
                return self
            except FileExistsError:
                try:
                    age = time.time() - self.path.stat().st_mtime
                    if age > self.stale_after:
                        self.path.unlink()
                        continue
                except FileNotFoundError:
                    continue
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"timed out waiting for project-memory lock: {self.path}")
                time.sleep(0.05)

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if self.acquired:
            try:
                self.path.unlink()
            except FileNotFoundError:
                pass


def print_json(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))
