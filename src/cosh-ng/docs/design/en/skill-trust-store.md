# Skill first-use trust store

Skills from untrusted locations (`Project`, `Custom`, `Extension`) require an
explicit first-use trust pin before their content is loaded. Pins live in
`skill-trusted.json` below the states directory and are bound to the skill
name, level, canonical source path, and content hash.

## Mutating a damaged store

`trust()` must read the existing store with the checked loader
(`load_state_checked`) before adding a pin. The lossy `load_state` helper logs
a warning and returns an empty state, which made `trust()` atomically overwrite
a corrupt, oversized, or unreadable `skill-trusted.json` and silently drop
every previously trusted skill.

With the checked loader, `trust()` returns an error naming the state file and
leaves the damaged store untouched on disk. A missing store still starts
empty. Read-only callers keep treating a damaged store as "nothing trusted",
so untrusted skills stay approval-gated instead of inheriting trust.

Regression coverage in `crates/cosh-core/src/skill/approval.rs`:
`corrupt_store_is_not_overwritten_by_trust`,
`oversized_store_is_not_overwritten_by_trust`, and (on Unix)
`dangling_symlink_store_is_not_overwritten_by_trust`.
