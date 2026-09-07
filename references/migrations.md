# Schema migrations

Skill versions and memory schema versions are independent. Installing a newer
Skill must not silently modify existing project memories.

## Compatibility behavior

- Same supported schema: operate normally.
- Older supported schema: read-only takeover is allowed when unambiguous;
  propose an explicit migration before writing fields the old schema lacks.
- Newer unknown schema: stop writes and request a compatible Skill.
- Malformed schema: validate, report exact errors, and repair only with user
  authorization when meaning could change.

## Migration workflow

1. Run `scripts/migrate_memory.py FILE --to VERSION --dry-run`.
2. Report planned transformations and validation consequences.
3. Obtain explicit approval for a meaning-changing or structural migration.
4. Acquire the project lock and verify the source SHA-256.
5. Save a temporary recovery copy outside the project tree.
6. Apply the deterministic migration.
7. Increment document revision and update the maintenance history.
8. Validate the entire result.
9. On failure, leave the original untouched or restore it from the recovery copy.

## Version policy

- Patch: clarification or validation fix with no document transformation.
- Minor: backward-compatible fields or sections.
- Major: incompatible structure or changed field meaning.

Version 0.2.0 supports schema 1.0.0 only. The migration command validates and
reports a no-op for 1.0.0 to 1.0.0; future releases add explicit transforms.

