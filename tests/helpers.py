from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
TEMPLATE = ROOT / "assets" / "PROJECT_MEMORY.template.md"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from pm_common import read_text  # noqa: E402


def run_script(name: str, *arguments: object) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["PYTHONUTF8"] = "1"
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(SCRIPTS / name), *(str(item) for item in arguments)],
        text=True,
        capture_output=True,
        encoding="utf-8",
        env=environment,
        check=False,
    )


def initialize(root: Path, name: str = "Test Project") -> Path:
    result = run_script("init_project_memory.py", root, "--project-name", name)
    if result.returncode != 0:
        raise AssertionError(f"initialization failed\nstdout={result.stdout}\nstderr={result.stderr}")
    return root / "PROJECT_MEMORY.md"


def sha256(path: Path) -> str:
    return hashlib.sha256(read_text(path).encode("utf-8")).hexdigest()


def record_block(
    record_id: str,
    record_type: str,
    operation_id: str,
    *,
    status: str = "recorded",
    session_id: str = "SES-20260904-A7F2",
    scope: str = "SCOPE-RESEARCH",
    version: str = "-",
) -> str:
    return f"""<!-- PM:RECORD:BEGIN -->
### {record_id} — Test record

| Field | Value |
|---|---|
| record_id | `{record_id}` |
| record_type | `{record_type}` |
| status | `{status}` |
| created_at | `2026-09-04T10:00:00+08:00` |
| updated_at | `2026-09-04T10:00:00+08:00` |
| session_id | `{session_id}` |
| scope_ids | `{scope}` |
| version_ids | `{version}` |
| operation_id | `{operation_id}` |
| tags | `test` |
| affected_paths | `research/example.txt` |
| relations | `-` |
| evidence | `-` |
| confidence | `verified` |

#### Summary

Test summary.

#### Details

Test details.
<!-- PM:RECORD:END -->"""


INDEX_MARKERS = {
    "DEC": "<!-- PM:INDEX:DECISIONS -->",
    "EXP": "<!-- PM:INDEX:EXPERIMENTS -->",
    "VER": "<!-- PM:INDEX:VERSIONS -->",
    "TASK": "<!-- PM:INDEX:TASKS -->",
    "ISSUE": "<!-- PM:INDEX:ISSUES -->",
    "ART": "<!-- PM:INDEX:ARTIFACTS -->",
    "SES": "<!-- PM:INDEX:SESSIONS -->",
}


def add_record(text: str, block: str, record_id: str, record_type: str) -> str:
    text = text.replace("<!-- PM:EVENTS:INSERT -->", block + "\n\n<!-- PM:EVENTS:INSERT -->")
    marker = INDEX_MARKERS.get(record_type)
    if marker:
        columns = {
            "DEC": f"| {record_id} | SCOPE-RESEARCH | Test | accepted | - | - | 2026-09-04T10:00:00+08:00 |",
            "EXP": f"| {record_id} | SCOPE-RESEARCH | Test | completed | promote | - | - | 2026-09-04T10:00:00+08:00 |",
            "VER": f"| {record_id} | SCOPE-RESEARCH | Test | research | - | stable | - | - | 2026-09-04T10:00:00+08:00 |",
            "TASK": f"| {record_id} | SCOPE-RESEARCH | Test | completed | normal | - | {record_id} | 2026-09-04T10:00:00+08:00 |",
            "ISSUE": f"| {record_id} | SCOPE-RESEARCH | Test | resolved | low | - | - | 2026-09-04T10:00:00+08:00 |",
            "ART": f"| {record_id} | SCOPE-RESEARCH | research/example.txt | report | - | - | validated | 2026-09-04T10:00:00+08:00 |",
            "SES": f"| {record_id} | SCOPE-RESEARCH | Test | closed | 2026-09-04T10:00:00+08:00 | 2026-09-04T10:00:00+08:00 | Done |",
        }[record_type]
        text = text.replace(marker, columns + "\n" + marker)
    return text
