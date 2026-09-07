# Architecture

## Contents

- One-file ownership model
- Three semantic layers
- Scope and repository boundaries
- Context retrieval levels
- Derived views and durable history

## One-file ownership model

Each total project owns exactly one `PROJECT_MEMORY.md` at its non-component
root. The total root can contain data, documents, and any number of components.
A component may be a development version, curated version, production version,
service, package, or other independently evolving area.

The total root is not assumed to be a Git repository. A component can contain
an independent Git repository. Git state is therefore always stored against a
`repository_id`, never as an unqualified project-wide branch or commit.

Example:

```text
total-project/
├── PROJECT_MEMORY.md
├── research/      # Git repository A
├── curated/       # Git repository B
├── production/    # Git repository C
└── data/
```

Initialization and audit traverse only the resolved total-root subtree. They do
not follow directory symbolic links or junctions, and may skip version-control
internals such as `.git`, `.hg`, and `.svn`; ordinary child project directories
must still be scanned. A descendant memory is a conflict to report, never a file
to delete, overwrite, or merge automatically.

## Three semantic layers

### Current view

Mutable synthesis of what is presently true: objective, stable baseline,
active work, blockers, next entry point, current scope versions, and evidence
record IDs. It must not contain an obsolete plan as the default route.

### Intent and plan

Mutable future-facing state: proposed work, dependencies, pre-registered
experiments, release plans, and acceptance gates. Planned work is not evidence
that work occurred.

### Event ledger

Durable facts about what occurred. Decisions, experiment outcomes, version
changes, significant task outcomes, issues, artifacts, and session handoffs are
records. Correct an error with a new record or explicit correction metadata;
do not silently change historical meaning.

## Scope and repository boundaries

- `scope_id` describes a project area.
- `repository_id` describes one Git repository inside a scope.
- A scope may have zero, one, or multiple repositories.
- A record may affect multiple scopes or repository states.
- Repository paths are stored relative to the total project root.
- A repository operation must run from the relevant repository, not from the
  total root unless the root is separately and explicitly registered.
- A local commit does not prove that a push occurred. Remote synchronization is
  recorded only after user report or verification.
- Repository and artifact paths must be relative, unique where required, and
  remain inside the total root after resolution.
- Historical snapshots retain their capture-time meaning after a repository
  advances. Only current-state references become stale when present state moves.

## Context retrieval levels

- L0: document metadata, current state, active work, blockers, do-not-repeat
  registry, relevant repository rows, and next entry point.
- L1: indexes filtered by scope, version, path, tag, status, or record type.
- L2: complete event records selected from L1 relationships and evidence needs.

Do not load the entire event ledger merely because it exists. Full reads are
appropriate for initialization repair, schema migration, compaction, or an
explicit complete audit.

## Derived views

Current State and all index tables are derived views over durable records plus
explicit current user direction. Keep them useful for fast takeover. Validation
detects broken structure and references; audit identifies semantic drift that
requires agent review.

