# Shehunshu roadmap

This roadmap sets order and completion criteria, not dates. The core pipeline will remain independent of Obsidian, and model downloads will remain explicit.

[中文](ROADMAP.md)

## Shipped: v0.1 foundation

- Evidence-first distillation for video, articles, books, and document sets.
- Four routes: `knowledge`, `skill`, `both`, and `archive`.
- Immutable raw evidence, seven-file video packets, QA, SHA256, and locators.
- Separate local pipeline state and long-lived asset lifecycle.
- GPU-first transcription, explicit model downloads, privacy gates, and Windows CI.
- Profile slots and a writer-only boundary for Obsidian/Common Brain.

## Next: v0.2 Obsidian Bridge

This is the top priority. The goal is not unrestricted Markdown mutation; it is a testable, reversible official writer.

Planned deliverables:

- A versioned JSON request/response contract for adapters.
- A minimal canonical knowledge-card schema with `schema_version`, shared by the writer, validator, and idempotent update path.
- An official `asset_writer` CLI with `--dry-run`, scoped to an explicitly selected vault.
- Stable `asset_id` and `source_fingerprint` values. Repeated runs must be idempotent and must not create duplicate cards.
- Configurable frontmatter, attachment routing, index updates, and backlinks.
- Validation after every successful write. If the writer or validator fails, local artifacts remain and the Common Brain lifecycle must not advance.
- Atomic writes, rollback, structured logs, and a backflow receipt that excludes private source text.
- A public fixture vault for Windows, macOS, and Linux end-to-end tests. Tests must never access a real vault.

Done means the same source can run twice and update one asset, failures cannot leave half-written cards, and long-lived state changes only after validation succeeds.

## Later: v0.3 review and backflow

- Corrected-transcript diffs, terminology review queues, and broken-locator checks.
- Extended source/derived/related schemas and migration tooling.
- Conflict prompts, deduplication, rollback records, and human approval points.
- Large raw files remain referenced outside the vault; only publication-checked derivatives flow back.

## Later: v0.4 cross-project invocation

- Query and select distilled assets through project context.
- Produce an invocation receipt with the consuming project, concrete output, evidence path, and timestamp.
- Move `distilled` to `invoked` only when an asset actually changes a downstream output.
- Add backlinks, `last_invoked`, project allowlists, and reversible invocation records.

## Stable: v1.0

- Stable adapter and schema contracts with migration guarantees.
- Stabilize the v0.2 official writer as the reference writer, with a third-party writer SDK, compatibility matrix, and upgrade guarantees.
- Complete security boundaries, recovery guidance, performance benchmarks, and upgrade docs.

## Non-goals

- Personality, voice, or writing-style cloning.
- Silent model downloads or silent vault writes.
- Bypassing the writer to guess folders, assemble dashboards, or edit private indexes.
- Treating installation, tests, or releases as real invocation without an invocation receipt.
