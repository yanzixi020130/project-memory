# Record types

Read this file before creating a durable event. Prefer a specific record type
over `EVT`.

## DEC — decision

Use for an accepted, proposed, superseded, or reversed choice that changes how
future work should proceed. Include the question, selected option, alternatives,
rationale, consequences, approval source, and reconsideration conditions.

Statuses: `proposed`, `accepted`, `superseded`, `reversed`.

## EXP — experiment

Use for a pre-registered or executed evaluation intended to produce evidence.
Include the parent version, difference audit, data contract, hypothesis, frozen
gates, actual execution, deviations, results, artifacts, root cause, verdict,
and route changes.

Statuses: `pre_registered`, `running`, `completed`, `blocked`.

Verdicts: `promote`, `shadow`, `reject`, `blocked`, `duplicate_blocked`.

## VER — version

Use when a named research, curated, release, production, or rollback version is
created, promoted, superseded, or retired. Include scope, parent, repository
states, artifacts, validation, release state, and rollback target.

Statuses: `planned`, `candidate`, `stable`, `production`, `superseded`, `retired`.

## TASK — task

Use for durable work that matters beyond the present reply. Include objective,
priority, dependencies, owning session, outcome evidence, and next tasks.

Statuses: `planned`, `ready`, `active`, `blocked`, `completed`, `cancelled`.

## ISSUE — issue, risk, or blocker

Use for a condition that affects future work. Include observed behavior, impact,
current diagnosis, evidence, mitigation, owners if known, and exit conditions.

Statuses: `open`, `investigating`, `mitigated`, `resolved`, `accepted`.

## ART — artifact

Use for an important report, model, manifest, dataset snapshot, release package,
or other durable output. Include repository ID, repository-relative path, kind,
producer record, captured time and commit, SHA-256, optional worktree fingerprint,
evidence class (`historical_snapshot` or `current_state`), validation state, and
consumers. Repository progress alone does not invalidate historical evidence;
current-state references are checked for staleness.

Statuses: `expected`, `created`, `validated`, `superseded`, `missing`.

## SES — session

Create one per Codex chat that takes over the project. Update it in place during
the chat. Include objective, scope, opened/updated/closed time, status, durable
record IDs, completed work, unfinished work, blockers, and next entry point.

Statuses: `active`, `blocked`, `closed`, `interrupted`, `recovered`.

## EVT — generic durable event

Use only when no specific type fits. Include what changed, why it matters, and
what future work must know. Frequent EVT use is a signal that the schema needs
a clearer type.

Statuses: `recorded`, `superseded`, `corrected`.

## Corrections and duplicates

- Correct a historical error with a new record related by `supersedes` or
  `relates_to`; explain the correction.
- For exact duplicate records, retain one canonical record and replace the
  duplicate body with a tombstone referencing it.
- Never convert a proposal into an accepted decision without evidence of user
  approval or executed project state.

