# Automatic capture

## Purpose

At the end of every meaningful exchange in an initialized project, decide
whether future chats would make a materially worse decision without the new
information. Record only when the answer is yes.

## Lifecycle

### Turn start

1. Locate and validate the sole project memory.
2. Recover the active `session_id` from the chat context.
3. Read the current revision and only the context relevant to the request.

### After actions

Collect candidate deltas from user decisions, file changes, command results,
tests, evaluations, generated artifacts, repository states, and discovered
blockers. A tool call by itself is not a durable event.

### Before final reply

Classify the turn, write if required, validate, and only then report the result.

### Session close

Always finalize the session summary and next entry point. A session with no
durable project change can say so; do not invent an event to make the session
appear productive.

## Classification

### `record`

Use when the turn produced at least one durable event:

- an accepted decision or durable user constraint;
- a verified result or completed experiment;
- a meaningful code, data, configuration, architecture, or version change;
- a failure whose cause or evidence should prevent repetition;
- a new or resolved blocker or material risk;
- an important artifact or release state;
- a remote push establishing a milestone, baseline, release, or handoff;
- a scope or roadmap change;
- information required for another chat to continue correctly.

Create or update the appropriate typed record, current view, and indexes.

### `update_current_only`

Use when current operational state changed but a new durable event would be
noise, such as incremental task progress, an existing issue status, or the
active session checkpoint. Update the existing session and derived view.

### `no_record`

Use for greetings, transient questions, explanations that do not change the
project, unsuccessful file inspection with no conclusion, restatements, or
unapproved ideas. Do not touch the document revision.

### `needs_confirmation`

Use when treating information as durable would change project direction,
scope, metrics, truth, release state, or another user-controlled contract and
the user's intent is not established. Ask one concise question; do not write
the disputed state as accepted.

## Synthesis rules

- Store the current synthesized understanding, not chronological narration.
- Put evidence before interpretation when confidence matters.
- Distinguish observed facts, inferences, proposals, and accepted decisions.
- Reuse the active session record throughout the chat.
- Use one `operation_id` for one logical event even if the write is retried.
- Avoid creating both TASK and EVT records for the same outcome unless each has
  independent future value.
- A routine Git push is not automatically an event. A milestone push is.
- A meaningful commit, push, release, or stable-version switch is a checkpoint
  candidate. Verify the exact registered repository before recording it.
- When the user reports one of those actions, verify locally and preserve the
  prior evidence. If remote state was not explicitly checked, write
  `未完成远程核验`.

## Response contract

After a successful write:

```text
项目记忆：已更新 <record IDs and/or sections>。
```

When no write is justified:

```text
项目记忆：本轮未产生持久变化，无需更新。
```

If a write fails validation or conflicts:

```text
项目记忆：未更新；原因是 <concise conflict or validation failure>。
```

Do not claim an update before the validated replacement succeeds.

