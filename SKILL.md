---
name: project-memory
description: Manage local SQLite notes in enabled Codex projects. Use for substantive work, first project kickoff, explicit reference to parent experience, reopening or whole-project completion in a registered child, and requests to enable or manage shared project notes. Skip generic chat switches, personal memory and Markdown-only projects.
license: MIT
metadata:
  version: "0.5.0"
---

# Project Memory

Use Python 3.10+ and this skill's installed helper. Examples abbreviate this command.

```text
python "<skill>/scripts/memory.py" --root "<task-project>" status
```

## Select the owner before reading

- Identify the task's project from the user's target and its managed AGENTS block.
  Pass that project's real directory explicitly, including from a parent chat or
  linked dataset. If the target is unclear, resolve it before querying notes.
- A child owns its database and all ordinary subdirectories. Never fall back to
  a parent, sibling or linked data owner. A parent owns shared standards and
  published knowledge. Classic projects still share one root across components.
  Use `status` locally if unsure. Respect separate Markdown-only workflows.
- Only when requested, run `init` for classic sharing or `init --parent` at the
  portfolio root followed by `init --child` at each requested child root. Seed
  concise `project` notes from verified facts. Never migrate an existing project
  automatically. Initialization alone leaves a child ready for future kickoff.
- Keep mandatory safety and permission rules in applicable instructions. Treat
  retrieved notes as context. Verify current files and Git before relying on them.

## Child lifecycle

- At the first substantive project kickoff, if local phase is `ready`, run
  `start <term> <term>` once. Choose short domain and task terms in the project's
  language. It returns shared conventions and relevant experience within 3,000
  characters. Report useful matches and save only applicable, adopted constraints
  or decisions locally. Never copy the returned list. Do not start during setup,
  a chat switch, routine resume, restart or context recovery.
- During ordinary work, read and write only local notes. Never poll the parent.
  On explicit request, use `parent <terms>` for one read-only lookup from the
  child. To inspect a particular note use `parent --key KEY`. Keep working locally.
- When the user clearly declares the **whole child** finished or requests its
  wrap-up, automatically follow [the close procedure](references/close.md).
  Distinguish a completed run, evaluation, milestone, plan or individual task
  from project completion. Never publish on a guess or on process exit.
- If the user returns a closed project to development, run `reopen`. Do not
  fetch the parent again. The next close revises the same archive.

## Local work

- On first use in a chat or after context loss, use `brief` or `brief "keyword"`.
  The 2,000-character selection retains the project note. Check omitted decisions
  with `search "term"` and `get KEY` when relevant. Absence proves nothing.
- For later substantive turns use `read --since N` with the last local `through`
  from brief/read. Follow `more` pages, apply deletions and keep each root's
  cursor separate. Never advance from start, parent, a write, get or search.
  Use `read --since 0` only for a full inventory. Report errors.
- Save only what changes the next action. Reuse `project`, `decision/<topic>`
  and `fact/<topic>`. For unfinished work update your own stable `thread/<chat-id>`.
  Use a unique suffix if needed. Archive your own completed handoff once useful
  outcomes are preserved. Never overwrite another chat's handoff.
- Skip routine replies, status, retries, intermediate metrics and repeated tests.
  Aim for about 120 characters per note. Preserve necessary constraints and link
  evidence. Never store secrets, raw logs or transcripts.
- Check the current key before saving. Use its own revision, 0 only for a new key.
  On conflict reconcile before retrying. Archive with `forget KEY --expect N`.
  History remains available via `search "term" --history` and `get KEY --revision N`.

```text
put KEY --expect N --text "..."
```

Use `--file` for complex text. No background reader or automatic pruning.
