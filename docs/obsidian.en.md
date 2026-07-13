# Obsidian integration status

## Short answer

Shehunshu is intended to connect to Obsidian, but the current public release does not yet ship a turnkey connector. v0.1 defines profile slots, a writer-only boundary, and two-layer state. The official writer that performs vault updates, validation, rollback, and receipts is planned for v0.2.

Without Obsidian, all four routes still write complete artifacts to an ordinary directory. Connecting a vault will not weaken evidence preservation, immutable raw inputs, or privacy boundaries.

[中文](obsidian.md)

## Intended flow

```mermaid
flowchart LR
    A["Source and local evidence"] --> B["Distilled output"]
    B --> C["Versioned adapter request"]
    C --> D["Explicitly configured asset_writer"]
    D --> E["Obsidian vault"]
    E --> F["validator"]
    F --> G["Backflow receipt and lifecycle"]
```

The writer is the only component allowed to create or update knowledge cards. The skill does not guess a vault layout, assemble dashboards directly, or advance long-lived state without validator success.

## What v0.1 provides

The local profile reserves three fields:

- `common_brain_root`: the knowledge-base root or a disabled marker;
- `asset_writer`: the external command responsible for card creation and updates;
- `common_brain_validator`: the structural validation command run after a write.

These fields are currently a configuration contract. The public package does not yet execute `asset_writer` or the validator, and it does not include an Obsidian plugin. Filling in the fields is not the same as completing the integration.

## Why not write Markdown directly

Vault folders, frontmatter, indexes, and dashboards vary between users. A generic skill that guesses those rules will eventually create duplicate cards, broken links, and half-written state. The writer-only boundary keeps local distillation separate from knowledge-base mutation and lets third parties implement their own writers.

## Next step

v0.2 will ship an official writer CLI, dry-run mode, idempotent upserts, validation, atomic writes, rollback, and a public fixture vault. See the [project roadmap](../ROADMAP.en.md) for completion criteria.
