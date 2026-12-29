# Changelog

All notable changes to this project are documented here.

The project follows Semantic Versioning for the Skill.

## [Unreleased]

## [0.5.0] - 2026-12-29

- Add explicit parent and child roots with independent local memory and fail-closed routing.
- Look up relevant standards, lessons and archives once at kickoff or on explicit request.
- Guide Codex through project wrap-up and publish only the curated summary and lessons.
- Track evidence by project, reconcile revisions atomically and reuse archives on reopening.
- Keep existing single-root databases and Markdown workflows unchanged.

## [0.4.0] - 2026-12-14

- Start enabled projects with a bounded, optionally topic-specific brief.
- Limit handoffs to useful unfinished work. Ignore outer whitespace on thread retries.
- Skip history scans on unchanged reads and use indexed checks for incremental reads.
- Preserve full reads, existing databases, historical revisions and per-key conflict checks.

## [0.3.0] - 2026-10-20

- Use concise shared SQLite notes as the default workflow.
- Read only changed notes, with bounded pages and explicit cursors.
- Save individual notes with transactions and per-key conflict checks.
- Retain history for explicit search; add a short project AGENTS rule on init.
- Stop loading legacy experiment, migration, and audit instructions by default.
- No automatic conversion or modification of existing PROJECT_MEMORY.md files.


## [0.2.0] - 2026-09-04

### Added

- Deterministic local verification for multiple registered Git repositories,
  including top-level identity, branch or detached HEAD, commit, worktree path
  sets, remote URL, upstream, and missing/non-Git states.
- Artifact verification with SHA-256, capture commits, optional worktree
  fingerprints, and distinct historical-snapshot/current-state semantics.
- Temporary-repository tests for repository drift, dirty states, path escapes,
  missing data, and stale artifact references.

### Changed

- Initialization now reuses a valid ancestor/root memory and refuses every
  descendant conflict found inside the total project boundary.
- Auditing now verifies that the total project has exactly one root memory while
  skipping version-control internals and not following directory links.
- Documentation now requires appended checkpoints and explicit disclosure when
  remote verification was not performed.
## [0.1.0] - 2026-09-04

### Added

- Initial `project-memory` Skill.
- Single root-level `PROJECT_MEMORY.md` schema version 1.0.0.
- Multi-scope and multi-repository project model.
- Session lifecycle and autonomous durable-delta classification.
- Decision, experiment, version, task, issue, artifact, session, and event records.
- Deterministic initialization, extraction, compare-and-swap update, validation,
  audit, and migration helpers.
- Test suite and GitHub Actions validation workflow.

