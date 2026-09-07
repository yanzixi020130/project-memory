# Repository and artifact verification

## Repository registry

Register every Git repository independently. The total project root is not
implicitly a repository. Each row records:

- `Repository ID`: unique stable identifier;
- `Relative path`: path from the total project root;
- `Role`: repository purpose or version role;
- `Branch`: branch name or `DETACHED`;
- `HEAD commit`: full object ID;
- `Remote URL`: configured `origin` URL, or `-`;
- `Worktree`: `clean` or `dirty`;
- `Last verified at`: timezone-aware ISO-8601 time.

Repository IDs and resolved paths must be unique. Paths must be relative, must
not contain an escaping `..`, and must resolve inside the total project root.
The registered directory must equal Git's reported top level.

## Deterministic local verification

Run:

```text
python scripts/verify_repository_state.py /path/to/PROJECT_MEMORY.md
python scripts/verify_repository_state.py /path/to/PROJECT_MEMORY.md --json
```

The verifier enters each registered path and reads only local state: Git top
level, branch or detached HEAD, HEAD commit, staged paths, unstaged paths,
untracked paths, `origin` URL, and upstream. It also computes a deterministic
worktree fingerprint from HEAD and those path lists. Missing paths, non-Git
directories, Git top-level mismatches, duplicates, and path escapes are
reported explicitly.

This command never runs `fetch`, `pull`, `push`, or another state-changing Git
operation. Its report says `remote_verification: not_performed`. Any separate
remote check must be explicitly requested, read-only, and granted network
access. Without that check, record `未完成远程核验`; never infer remote state.

## Artifact evidence

Each important Artifact Index row records `Repository ID`, total-root-relative
path, evidence class, `Captured at`, `Captured commit`, SHA-256, and an optional
worktree fingerprint. Paths are resolved against the total project root and
must also remain inside the registered repository.

Evidence classes have different semantics:

- `historical_snapshot`: preserves what supported an experiment or decision at
  capture time. A later repository commit does not invalidate the snapshot when
  the recorded file hash still matches.
- `current_state`: points to what is current now, such as the stable build or
  current report. Commit, file hash, and any recorded fingerprint must still
  match.

Verification statuses are:

- `current`: all required path, commit, and hash checks match;
- `stale`: the referenced current state has changed;
- `missing`: a repository or evidence file is absent;
- `unverifiable`: required fields are absent or local checks cannot complete.

Verification only reports facts and suggestions. Never delete, merge, overwrite,
or silently rewrite historical evidence. To refresh a current-state reference,
append a new checkpoint and retain the old evidence.

## Meaningful checkpoints

When Codex performs a meaningful commit, push, release, or stable-version switch,
verify the affected repository and capture a checkpoint. When the user reports
such an action, inspect the local repository before recording it. Record remote
success only when it was actually verified; otherwise state `未完成远程核验`.
