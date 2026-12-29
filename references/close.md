# Close an independent child

Run this workflow automatically on a clear user request for whole-project completion.
Keep the child as --root throughout. A training run ending is insufficient.

1. Check local `status` for the role, phase and stable `archive_key`. Use the local
   brief, relevant topics, README, final evaluation and delivery files. Verify the
   result, evidence and any remaining limits. Do not replay every log. For a retry
   of an already closed project check the existing archive and report it. Reopen
   only if the user actually resumes development or asks for a revision.
2. Write one concise archive in the project's language, usually 400–800 characters,
   shorter for a small project. Start with the project name. Include its purpose,
   method, decisive choices, data and evaluation scope, supported outcomes,
   limitations, reusable tools and relative report or artifact paths. Distinguish
   local tests from deployment and proposals from results. Exclude credentials,
   personal or sensitive data, logs, chat IDs, intermediate metrics and routine work.
3. Extract zero or more transferable lessons. Keep only guidance likely to change
   another project's decisions. Include task, conditions, evidence, action and
   limitations in about 100–250 characters. Include meaningful search terms.
   Candidate topics include environment, models, dataset, training, evaluation,
   deployment, failures, domain rules and reusable tools. Keep project-specific
   details in the archive. Never force a lesson.
4. From the child run `parent <related terms>` and check qualified results.
   Use `parent --key <archive_key>` and `parent --key lessons/<topic>` for exact
   revisions and evidence. Use the existing topic for equivalent evidence and
   reuse the exact text when the conclusion and scope match. Preserve other
   projects' findings. Separate genuinely different conditions into distinct keys.
   Reconcile contradictory evidence explicitly. Do not silently generalize one
   model score or turn a recommendation into a rule.
5. Submit one UTF-8 JSON object to `close --stdin` or `close --file <private-file>`.
   Do not commit the payload. Each `expect` is that parent key's current revision
   (0 for a never-used key). Topic names use short lowercase ASCII slugs without
   the lessons/ prefix. Choose verified for measured results, confirmed for user
   decisions, provisional only for high-value hypotheses with stated uncertainty.
   Two distinct verified sources for identical text earn multi-project status.
   Earlier sources for changed text remain traceable with current=0.

```json
{
  "expect": 0,
  "archive": "Project name, context, method, final result, limits, reusable assets and evidence paths.",
  "lessons": [
    {
      "topic": "dataset/source-groups",
      "expect": 0,
      "text": "Example only. Group related crops by original document before splitting. Check the manifest for cross-split groups.",
      "confidence": "verified"
    }
  ]
}
```

6. A conflict (exit 3) rolls back the batch. Inspect the returned key, re-read it,
   merge and retry the whole batch. A duplicate body under another key requires
   reusing that topic. Never overwrite newer work blindly. On an error keep the
   task open and report the blocker. Verify the archive and each updated lesson
   via `parent --key`, then check local `status`. Report the published result and
   any uncertainty. Preserve detailed evidence locally and retire only your own
   obsolete handoff. Closing publishes only submitted entries, never the child log.
