---
schema_version: "{{SCHEMA_VERSION}}"
document_revision: {{DOCUMENT_REVISION}}
project_id: "{{PROJECT_ID}}"
project_name: "{{PROJECT_NAME_YAML}}"
canonical_root: "{{CANONICAL_ROOT}}"
created_at: "{{CREATED_AT}}"
updated_at: "{{UPDATED_AT}}"
last_validated_at: null
last_compacted_at: null
last_modified_by_session: null
---

# Project Memory: {{PROJECT_NAME_DISPLAY}}

This is the sole durable-memory entry point for the total project. Component
directories and nested Git repositories must not create their own project
memory files.

## Project Identity

- Project goal: To be defined.
- Total project root: `{{CANONICAL_ROOT_DISPLAY}}`
- Memory policy: Keep synthesized durable context, not raw chat transcripts.

## Project Invariants

- Maintain exactly one `PROJECT_MEMORY.md` at the total project root.
- Treat component directories and independent Git repositories as scopes of this project.
- Do not infer that the total project root is a Git repository.
- Preserve durable event history and supersede obsolete conclusions explicitly.

## Current State

### Current objective

Not established.

### Stable baseline

Not established.

### Active work

None.

### Current blockers and risks

None known.

### Next entry point

Register project scopes and begin the first session.

### Current-state evidence

No durable records yet.

## Component and Scope Registry

| Scope ID | Name | Relative path | Role | Status | Current version | Repository ID | Updated at |
|---|---|---|---|---|---|---|---|
<!-- PM:INDEX:SCOPES -->

## Repository Registry

The total project root may be outside Git. Each row describes one independent
repository contained by a registered scope.
`Worktree` is `clean` or `dirty`; verification reports staged, unstaged, and
untracked paths separately.

| Repository ID | Scope ID | Relative path | Role | Branch | HEAD commit | Remote URL | Worktree | Last verified at |
|---|---|---|---|---|---|---|---|---|
<!-- PM:INDEX:REPOSITORIES -->

## Version Registry

| Version ID | Scope ID | Name | Kind | Parent | Status | Repository state | Evidence | Updated at |
|---|---|---|---|---|---|---|---|---|
<!-- PM:INDEX:VERSIONS -->

## Current Work and Roadmap

| Task ID | Scope | Summary | Status | Priority | Depends on | Session | Updated at |
|---|---|---|---|---|---|---|---|
<!-- PM:INDEX:TASKS -->

## Open Problems, Risks, and Blockers

| Issue ID | Scope | Summary | Status | Severity | Blocks | Evidence | Updated at |
|---|---|---|---|---|---|---|---|
<!-- PM:INDEX:ISSUES -->

## Do-Not-Repeat Registry

| Entry | Scope | Prohibited repeat | Evidence | Reopen conditions | Status | Updated at |
|---|---|---|---|---|---|---|
<!-- PM:INDEX:DO-NOT-REPEAT -->

## Decision Index

| Decision ID | Scope | Summary | Status | Supersedes | Evidence | Updated at |
|---|---|---|---|---|---|---|
<!-- PM:INDEX:DECISIONS -->

## Experiment Index

| Experiment ID | Scope | Summary | Status | Verdict | Parent version | Report | Updated at |
|---|---|---|---|---|---|---|---|
<!-- PM:INDEX:EXPERIMENTS -->

## Artifact Index

`Evidence class` is `historical_snapshot` or `current_state`. Historical
snapshots retain their captured identity when a repository advances; current
state references are stale when their commit, hash, or optional fingerprint no
longer matches.

| Artifact ID | Scope | Repository ID | Relative path | Kind | Evidence class | Captured at | Captured commit | SHA-256 | Worktree fingerprint | Produced by | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|
<!-- PM:INDEX:ARTIFACTS -->

## Session Index

| Session ID | Scope | Objective | Status | Opened at | Updated at | Next entry point |
|---|---|---|---|---|---|---|
<!-- PM:INDEX:SESSIONS -->

## Event Ledger

Records are enclosed by stable markers. Use the exact metadata field names from
schema version 1.0.0 and keep record IDs unique.

<!-- PM:EVENTS:INSERT -->

## Memory Maintenance History

| Timestamp | Operation | From revision | To revision | Session | Result |
|---|---|---|---|---|---|
<!-- PM:INDEX:MAINTENANCE -->
