---
title: Apply Every Write as a Journalled Transaction With Backups
id: D0046
uuid: a338a26f-8842-4808-8770-f21370576b8b
addresses:
  - R0025
short_title: Journalled Write Transactions
description: >-
  Every `apply` is a journalled, all-or-nothing transaction with atomic file writes and backups;
  `recover` rolls an interrupted one back, and a blocked write exits 7.
tags: []
author: jkrenzer
date: '2026-11-25'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-25'
    description: Initial record.
data_hash: c1:sha256:1487ca1a7bfebe02e8898c0e1aa6fe5496a263b67502224ad1a6806f2102c042
---

## Context

D0023 routes every write through `apply`, but `apply` wrote files in place: an interrupted build
could leave a mix of old and new files, and a hand-edited document was overwritten without a copy.

## Decision

- A state tree, `.protonotary/` at the project root by default and configurable, holds proposals,
  transactions and the write lock; it ignores itself in git and is never read as data or digested.
- Each `apply` is a transaction: it journals its change set and progress, backs up every file it
  replaces or deletes, and writes each file atomically through a temporary file and a rename.
- A transaction is all or nothing by rollback: on failure the backups are restored.
- The lock file is written last in a transaction.
- The backups of the last three transactions are kept.
- One transaction at a time holds a write lock; a held lock refuses at once, without waiting.
- `recover` settles an interrupted transaction by rolling it back only; a rebuild redoes the work.
- A blocked write exits with the new code 7, write blocked; this amends D0010.
- Files and journal lines are always flushed to disk in 0.1.0a1; the cost is measured.
- Data write-back goes through the same path (S0002).

## Alternatives Considered

- `recover` rolling forward from staged bytes, or both directions: not chosen.
- Deleting backups at commit, or keeping them until discarded: not chosen.
- The state tree under `tmp/` or beside the lock file: not chosen.
- Blocked writes mapped onto codes 1 and 3: not chosen, because a script can retry 7 and must fix 1,
  and 3 means drift.
- Waiting for the write lock with a timeout by default: not chosen.
- Flushing only journal lines, or a setting: not chosen for 0.1.0a1.

## Consequences

- An interrupted build is settled by `recover` and redone by `build`.
- A hand-edited document that `build` overwrote stays recoverable from the backups.
- Git is not the undo mechanism; protonotary makes no git calls.

## References and Links

- **Specification**:
  - [S0012: Write Pipeline](../specifications/S0012-write-pipeline.md)
- **Related decisions**:
  - [D0023: One Write Path](D0023-one-write-path.md)
  - [D0047: Operation Effect Classes](D0047-operation-effect-classes.md)
  - [D0010: Fixed Exit Codes](D0010-fixed-exit-codes.md)

## Notes

The state tree, journal, backups, atomic writes, rollback, write lock, `recover` and exit code 7 are
implemented (0.1.0a1); proposals and data write-back are implemented for 0.1.0a2.
