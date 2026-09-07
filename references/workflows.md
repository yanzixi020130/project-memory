# Workflows

## Initialize a total project

1. Resolve the explicitly supplied total project root.
2. If an ancestor owns `PROJECT_MEMORY.md`, scan that owner's subtree and reuse
   it only when no descendant conflict exists.
3. Otherwise scan all descendants of the supplied root without following
   directory links; skip version-control internals only.
4. If any descendant memory or scan error exists, refuse and list every path.
5. Run `scripts/init_project_memory.py ROOT --project-name NAME`. Repeated root
   initialization reuses the valid root file without overwriting it.
6. Register known component scopes and independent child repositories.
7. Run validation and uniqueness audit.
8. Do not initialize Git, edit Git ignore files, delete conflicts, or create
   memories in children.

## Take over in a new chat

1. Locate the memory by walking ancestors from the working directory.
2. Validate structure and compare `canonical_root` to the discovered root.
3. Read L0 and retrieve task-relevant L1/L2 records.
4. Check active sessions. Do not assume an orphaned session completed work.
5. Search tasks, experiments, decisions, and do-not-repeat entries for overlap.
6. Create a unique `SES` record and add it to the Session Index.
7. Report the current baseline, active version states, blockers, relevant child
   repositories, intended work class, and material difference from prior work.

## Continue normal work

Classify work as `routine`, `experiment`, `schema_change`, or `release`.

- `routine`: inspect, implement, verify, and auto-capture durable deltas.
- `experiment`: use the experiment protocol.
- `schema_change`: use migration protocol and explicit user authorization.
- `release`: capture immutable version identity, acceptance evidence, remote
  state when verified, and rollback target.

Before editing a child repository, inspect that repository's own status and
preserve unrelated changes. Do not generalize one child repository's Git state
to the total project.

## Record user-performed Git operations

When the user says they pushed:

1. Identify the exact registered repository.
2. Record or verify remote, branch, and commit.
3. Decide whether the push is a milestone.
4. For a milestone, create the appropriate VER, ART, EXP, DEC, or EVT record.
5. For routine synchronization, update the repository registry and active
   session without creating an event solely for the push.
6. Never infer that sibling repositories were also pushed.

If exact branch or commit is unknown and it matters, ask or inspect locally.
Local inspection can show upstream divergence but does not prove a remote push
without a sufficiently fresh remote reference or user confirmation.
If no explicit read-only remote check was completed, record `未完成远程核验`.

## Close a chat

1. Reconcile candidate deltas from the entire session.
2. Ensure every durable record is indexed.
3. Update Current State and Current Work.
4. In the existing SES record, list completed work, records created/updated,
   unresolved work, blockers, repository state, and the next entry point.
5. Set session status to `closed` and add `closed_at` in Details.
6. Validate and report the changed IDs.

## Recover an unfinished session

If a new chat sees old `active` sessions:

- Treat their recorded evidence as valid but their unrecorded intentions as
  unfinished.
- Mark a clearly abandoned session `interrupted` only when supported by state.
- Link a recovery session with `relates_to`.
- Do not fabricate a final summary for work that cannot be verified.

## Audit and compact

Run `scripts/audit_memory.py` to find structural errors, duplicate IDs or
operations, broken references, stale active sessions, large-file thresholds,
and empty current-state evidence.
The audit also requires exactly one memory at the total root and reports any
descendant memory or inaccessible scan location. Run
`scripts/verify_repository_state.py` separately to compare every registered
repository and artifact with deterministic local state.

An agent-led audit then:

1. proposes repairs;
2. rebuilds indexes from records;
3. refreshes the current view;
4. marks obsolete records as superseded or archived;
5. replaces exact duplicates with linked tombstones;
6. validates and logs the maintenance operation.

Do not remove durable evidence solely to satisfy a size threshold. Use filtered
context extraction for large files.

