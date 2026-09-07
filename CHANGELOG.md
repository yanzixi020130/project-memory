# Changelog

All notable changes to this project are documented here.

The project follows Semantic Versioning for the Skill. `PROJECT_MEMORY.md` has
an independent schema version and is migrated only by explicit request.

## [Unreleased]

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

