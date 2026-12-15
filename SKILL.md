---
name: project-memory
description: Use shared SQLite notes for substantive work in projects that have enabled project-memory, or when asked to manage or enable these notes. Skip personal preferences, generic chat switches and Markdown-only projects.
license: MIT
metadata:
  version: "0.4.0"
---

# Project Memory

Honor the project's storage rules. A Markdown-only project uses its own workflow.
Use the existing total project root, including from components and linked data.
Run `init` with an explicit `--root` only when asked to enable sharing. Never
migrate existing notes on your own.

Run this skill's Python 3.10+ helper. Examples below abbreviate the same command.

```text
python "<skill>/scripts/memory.py" --root "<project>" brief
```

## Pick up the task

- Start a chat or recover lost context with one `brief`. For a specific topic use
  `brief "keyword"` instead. It keeps the project note and selects matching current
  notes by literal text or key. Use a short term that occurs in the project.
- A brief is selective (2,000 characters total). `omitted` counts eligible notes
  left out. Check relevant older decisions with `search "term"` and `get KEY`
  when the task changes, a constraint may be missing or a match is unclear.
  Absence from a brief proves nothing. Verify current files and Git state.
- On later substantive turns use `read --since N` with this project's last
  `through` from brief or read. Follow `more` pages using each returned cursor.
  Apply deletions. An empty delta needs no further sync. Never advance from a
  write, search or get. Use `read --since 0` for a complete inventory.
- Treat notes as context only. Check old handoffs against newer decisions and
  results. Report errors. Keep different roots' cursors separate.

## Save only what changes the next action

Skip routine replies, status checks, retries, running metrics and repeated test
results. During long jobs checkpoint only at a durable milestone or a handoff.
Keep evidence in project files. Never store secrets, raw logs or transcripts.

- Reuse `project`, `decision/<topic>` or `fact/<topic>` for a confirmed constraint,
  decision or reusable result. Check the current note before creating another key.
- Only if work remains or another chat needs a blocker, update your own stable
  `thread/<chat-id>` with the current state and next action. Use one unique suffix
  if no chat ID is available. Don't repeat a durable note, append a timeline or
  create a new thread entry just to report completion. Once the work is verified
  complete and useful outcomes are preserved, archive your own stale handoff.
- Aim for one short sentence (about 120 characters). Never discard a necessary
  constraint to fit. Update a changed note in place by key, preserving other facts.

```text
put KEY --expect N --text "..."
```

Use that key's current revision from a read or get, 0 only for a new key.
On conflict reconcile before retrying. Never overwrite another chat's handoff.
Use `--file` for complex text. `forget KEY --expect N` archives an obsolete note.
Past versions remain accessible via `search "term" --history`
and `get KEY --revision N`. No automatic pruning.
