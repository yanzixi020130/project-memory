# PROJECT_MEMORY.md schema 1.0.0

## Contents

- Document metadata
- Required sections
- Record block syntax
- Common record metadata
- IDs, time, paths, and relations
- Revision rules

## Document metadata

The document starts with a flat YAML frontmatter block. Required keys:

```yaml
schema_version: "1.0.0"
document_revision: 1
project_id: "PRJ-..."
project_name: "..."
canonical_root: "..."
created_at: "ISO-8601 with timezone"
updated_at: "ISO-8601 with timezone"
last_validated_at: null
last_compacted_at: null
last_modified_by_session: null
```

`project_id` is permanent. `canonical_root` changes only through an explicit
project-move or schema-maintenance operation. `document_revision` increments
once per successful logical write transaction.

## Required sections

The following level-two headings occur exactly once:

```text
Project Identity
Project Invariants
Current State
Component and Scope Registry
Repository Registry
Version Registry
Current Work and Roadmap
Open Problems, Risks, and Blockers
Do-Not-Repeat Registry
Decision Index
Experiment Index
Artifact Index
Session Index
Event Ledger
Memory Maintenance History
```

Stable `PM:INDEX:*` comments mark insertion points. The event ledger contains
one `PM:EVENTS:INSERT` marker.

## Record block syntax

Every durable record uses this exact envelope:

```markdown
<!-- PM:RECORD:BEGIN -->
### DEC-20260904-001 — Select the stable baseline

| Field | Value |
|---|---|
| record_id | `DEC-20260904-001` |
| record_type | `DEC` |
| status | `accepted` |
| created_at | `2026-09-04T10:00:00+08:00` |
| updated_at | `2026-09-04T10:00:00+08:00` |
| session_id | `SES-20260904-A7F2` |
| scope_ids | `SCOPE-PRODUCTION` |
| version_ids | `VER-PROD-2.4.1` |
| operation_id | `op-...` |
| tags | `baseline, release` |
| affected_paths | `production/config.yaml` |
| relations | `supersedes: DEC-20260830-002` |
| evidence | `ART-20260904-001` |
| confidence | `verified` |

#### Summary

One synthesized sentence.

#### Details

Reasoning, alternatives, results, or other type-specific content.
<!-- PM:RECORD:END -->
```

The heading ID, `record_id`, and `record_type` prefix must agree. IDs and
`operation_id` values are unique. Use `-` for a non-applicable field; do not
omit required metadata rows.

## Common record metadata

Required for every record:

```text
record_id
record_type
status
created_at
updated_at
session_id
scope_ids
version_ids
operation_id
tags
affected_paths
relations
evidence
confidence
```

The record body contains `#### Summary` and `#### Details`. Type-specific
subheadings follow Details when needed.

## IDs

- Decisions: `DEC-YYYYMMDD-NNN`
- Experiments: `EXP-YYYYMMDD-NNN`
- Versions: `VER-YYYYMMDD-NNN`
- Tasks: `TASK-YYYYMMDD-NNN`
- Issues: `ISSUE-YYYYMMDD-NNN`
- Artifacts: `ART-YYYYMMDD-NNN`
- Sessions: `SES-YYYYMMDD-XXXX`
- Generic events: `EVT-YYYYMMDD-NNN`

Scope and repository registry IDs use stable descriptive uppercase identifiers,
for example `SCOPE-RESEARCH` and `REPO-PRODUCTION`.

## Time, paths, and repository state

- Use timezone-aware ISO-8601 timestamps.
- Store component, repository, code, config, and artifact paths relative to the
  total project root whenever possible.
- Store each Git state as repository ID + branch + full commit when available +
  clean/dirty/unknown state.
- Never infer a remote push from local reachability alone.

### Repository Registry fields

Each row uses: `Repository ID`, `Scope ID`, `Relative path`, `Role`, `Branch`,
`HEAD commit`, `Remote URL`, `Worktree`, and `Last verified at`. Repository IDs
and normalized paths are unique. A path must be relative and its resolved target
must stay inside `canonical_root`. `Worktree` is `clean` or `dirty`; verification
reports staged, unstaged, and untracked path lists separately.

### Artifact Index evidence fields

Each verifiable row uses: `Repository ID`, total-root-relative `Relative path`,
`Evidence class`, `Captured at`, `Captured commit`, `SHA-256`, and optional
`Worktree fingerprint`. Evidence class is `historical_snapshot` or
`current_state`. Verification status is exactly `current`, `stale`, `missing`, or
`unverifiable`; these verification results do not replace the artifact lifecycle
status stored in a durable ART record.

A historical snapshot keeps its capture-time meaning when the repository later
advances, provided its evidence still matches. A current-state reference becomes
`stale` when its commit, file hash, or recorded fingerprint changes. Refresh it
by appending a checkpoint; never silently revise historical evidence.

## Relations

Supported relation names:

```text
supersedes, depends_on, blocks, blocked_by, discovered_from, duplicates,
relates_to, produced, verified_by
```

## Revision rules

A logical update may change current state, one or more index rows, one or more
records, and the maintenance log. It increments the document revision once.
Compare the pre-write SHA-256 immediately before replacement. On mismatch,
re-read and merge; never overwrite silently.

