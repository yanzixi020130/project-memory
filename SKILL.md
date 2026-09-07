---
name: project-memory
description: Maintain one root-level PROJECT_MEMORY.md as durable context across Codex chats for a long-running project with multiple components, versions, or nested Git repositories. Use when initializing or taking over a project, recording durable decisions or experiments, updating project state after meaningful work, producing a handoff, auditing memory, or migrating its schema. Do not create per-subproject memory files or use this for ordinary transient conversation.
license: MIT
metadata:
  author: project-memory contributors
  version: "0.2.0"
  schema-version: "1.0.0"
---

# Project Memory

Maintain a single `PROJECT_MEMORY.md` at the total project root. Treat sibling development, curation, production, and other component directories as scopes of that one project, even when each directory is an independent Git repository.

## Non-negotiable invariants

- Require exactly one `PROJECT_MEMORY.md`: a regular file at the explicitly resolved total project root, with none in any descendant.
- Scan only that root and its descendants, do not follow directory links, and skip only version-control internals such as `.git`, `.hg`, and `.svn`.
- Do not assume the total project root is a Git repository.
- Attribute branch, commit, remote, and dirty state to the correct registered child repository.
- Preserve durable history. Update the current view, but supersede or archive historical records instead of silently rewriting their meaning.
- Do not record raw conversation transcripts. Store synthesized state, evidence, decisions, results, and handoff information.
- Before every final reply in an initialized project, classify whether the turn produced a durable delta. Write only when justified, validate the result, and report whether memory changed.
- Do not push, pull, commit, release, or change Git configuration merely to maintain memory.

## Locate the project memory

Starting at the working directory, inspect every ancestor through the filesystem root.

- If exactly one ancestor contains `PROJECT_MEMORY.md`, scan that owner's total-root scope and reuse it only when no descendant conflict exists.
- If none exists, initialize only when the user explicitly asks to initialize and identifies or clearly implies the total project root.
- If more than one ancestor contains the file, stop and ask which total project owns the work.
- Before initialization, scan every descendant of the selected total root. Refuse and list every conflicting memory or scan error; never delete, merge, or overwrite it.
- Never initialize inside a registered component repository when a higher total project root is intended. Repeated root initialization reuses the valid existing file.

Use `scripts/init_project_memory.py` for deterministic initialization and `scripts/validate_memory.py` before trusting an existing document. Read [architecture.md](references/architecture.md) and [schema.md](references/schema.md) when initializing or repairing structure.

## Select the operating mode

### Initialize

Create the sole project memory, assign a permanent `project_id`, register known scopes and child repositories, validate it, and explain how to start the first session. Do not infer Git ownership for the total root.

### Take over or continue

Read the L0 current view, then retrieve only the indexed L1/L2 records relevant to the requested scope, version, paths, tags, or task. Open a new `SES` record with a stable `session_id`. Report the current stable state, active work, blockers, do-not-repeat entries, relevant repositories, and the intended work class. Read [workflows.md](references/workflows.md).

### Work and auto-capture

Keep the same `session_id` throughout the chat. Before each final answer, classify the turn as `record`, `update_current_only`, `no_record`, or `needs_confirmation`. Follow [automatic-capture.md](references/automatic-capture.md). Update the existing session record rather than appending a new session record per reply.

### Experiment

Before implementation, search the experiment index and do-not-repeat registry, perform a difference audit, and pre-register frozen acceptance criteria. After evaluation, issue exactly one verdict: `promote`, `shadow`, `reject`, `blocked`, or `duplicate_blocked`. Read [experiment-protocol.md](references/experiment-protocol.md).

### Close or hand off

Finalize the active session: summarize completed work, link all durable records, preserve unfinished items and blockers, state the next entry point, update the current view, set the session to `closed`, and validate the document.

### Audit or compact

Run `scripts/audit_memory.py` to require exactly the root memory, then run `scripts/verify_repository_state.py` for deterministic local repository and artifact checks. Rebuild derived views and indexes when needed. Do not delete durable events merely to shorten the file. Exact duplicates may be replaced by a tombstone that names the retained record.

### Migrate

Read [migrations.md](references/migrations.md). Always run a dry run first. Never silently migrate a project merely because the installed Skill is newer.

## Durable-write protocol

For every write:

1. Re-read the current document revision and SHA-256.
2. Prepare a minimal update that preserves unrelated content.
3. Use a stable `operation_id` for the logical change.
4. Apply the update with compare-and-swap semantics; retry only after re-reading on conflict.
5. Increment `document_revision`, set `updated_at` and `last_modified_by_session`, and update affected indexes/current sections.
6. Validate the complete document.
7. In the user reply, state either `项目记忆：已更新 <IDs/sections>。` or `项目记忆：本轮未产生持久变化，无需更新。`

Use `scripts/apply_memory_update.py` when replacing a prepared full document so concurrent chats cannot silently overwrite one another.

## Record external Git activity accurately

A meaningful commit, push, release, or stable-version switch is a checkpoint candidate. After Codex performs it, or after the user reports it, inspect the exact registered repository before recording current state. Append a new checkpoint rather than rewriting historical evidence. Local inspection does not prove remote state; record `未完成远程核验` unless a separate explicit read-only remote check succeeds. Follow [repository-verification.md](references/repository-verification.md).

## Resource routing

- Read [architecture.md](references/architecture.md) for the one-file model, multi-repository boundaries, and context layers.
- Read [schema.md](references/schema.md) when creating, validating, repairing, or directly editing document structure.
- Read [record-types.md](references/record-types.md) before creating a durable record.
- Read [workflows.md](references/workflows.md) for initialization, takeover, normal work, closing, auditing, and Git-event handling.
- Read [repository-verification.md](references/repository-verification.md) when registering repositories, checking current Git state, or verifying artifact evidence.
- Read [automatic-capture.md](references/automatic-capture.md) when deciding whether and how to save a turn.
- Read [experiment-protocol.md](references/experiment-protocol.md) only for experiment-class work.
- Read [migrations.md](references/migrations.md) only for schema upgrades or compatibility problems.
