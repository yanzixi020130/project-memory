# Optional personal Codex rule for continuous project-memory checks

Add the following rule to the user's personal, global `AGENTS.md` only when the
user wants durable-memory evaluation on every turn. Do not add it to individual
projects and do not install it silently.

```markdown
When the current working directory or one of its ancestors contains exactly one
`PROJECT_MEMORY.md`, treat it as the sole durable memory for the total project.
Before every final response, determine whether the turn produced a durable
decision, verified result, state change, failure lesson, artifact, version
change, blocker, or handoff update. If so, follow the installed
`$project-memory` Skill to update and validate that file before replying. If
not, do not write. Never create a project-memory file inside a component or
nested Git repository. Report whether project memory was updated.
```

