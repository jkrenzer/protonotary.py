---
title: 'Write Pipeline: State Tree, Journal, Apply and Recover'
id: S0012
uuid: 6a0cc591-5ab9-42d5-9eec-4ea74367d678
addresses:
  - R0025
short_title: Write Pipeline
description: >-
  How protonotary applies a change set to the project as a journalled transaction with backups, how
  it settles an interrupted one, and how writers take turns.
tags: []
author: jkrenzer
date: '2026-11-25'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-25'
    description: Initial record.
data_hash: c1:sha256:7a9bc9ff313e74ec950dcb15382d1f2f4c7594c4b5726bd8ecc52b180ba618b5
---

## Context

Every file protonotary writes into the project goes through `apply` (D0023): built documents, the
lock, the snapshot, later data write-back and generated models. D0046 makes each apply a recoverable
transaction.

## Subject

- The state tree, the journal, `apply`, `recover`, the write lock and their exit codes.
- Excluded: the MCP authority tiers and tools (S0013).

## Terms

- Change set: the ordered operations of one write, `write <path> <bytes>` or `delete <path>`, each
  with its base, the digest of the file when planned or `absent`.
- Proposal: a change set saved in the state tree with its staged bytes, under an ID.
- Transaction: one run of `apply` over a change set, with an ID `<UTC yyyymmddThhmmssZ>-<6 hex>`.
- Backup: the bytes a transaction replaces or deletes, saved before the change.
- Journal: a file of JSON lines per transaction recording its progress.
- Write lock: a file proving that one process is applying.

## Specification

### State tree

- The state tree is `.protonotary/` at the project root; `config/protonotary/state` moves it,
  confined to the root like `lock`; the key is a layout key.
- It holds `.gitignore` with `*`, `write.lock` while a transaction runs, `proposals/<id>/` with
  `change-set.json` and the staged files, and `tx/<id>/` with `journal.ndjson` and `backup/`.
- It is never scanned for data, never reported by `doctor` as untracked, never part of a digest, and
  refused as a kind folder, `lock` or `snapshot` path (exit 1).
- Every path of a change set, a journal line or a backup is resolved and confined (D0051): targets
  to the project root outside the state tree, journal and backup paths to the state tree; an escape
  exits 1 before the lock is taken.

### Journal

- One JSON object per line, UTF-8, LF; each line is flushed to disk before the step it announces or
  after the step it confirms.
- Fields: `v` (format version 1), `tx`, `seq`, `ts`, `event` (`begin`, `backup`, `done`, `commit`,
  `rollback`, `restored`, `end`), `op` (`write` or `delete`), `path`, `before` and `after` digests;
  `begin` also carries the whole change set and `command`, `pid`, `host` and `version`, and, when a
  proposal is applied, `proposal`, its ID; `recover` finishing a committed transaction also removes
  that proposal.
- A transaction without a journal or ending in `end` is closed; `begin` without `commit` is open;
  `commit` without `end` is committed; `rollback` without `end` is rolling back. Every state but
  closed is an incomplete journal.
- A journal whose last line is cut off is rewritten atomically without the fragment before anything
  is appended, so a complete line that is not JSON is always damage.

### Proposals

- `propose` without arguments stages exactly what `build` would write: documents, orphan deletes,
  lock and snapshot; `build` is `propose` and `apply` in one process, with the staged bytes kept in
  memory (D0023).
- `propose <kind> <INPUT>` validates one record, from a file or `-`, inserts or replaces it in the
  data (S0002, "Writing data"), plans a build on that data and stages the data file, the documents,
  the core index and the lock as one change set.
- `propose --delete <id>` stages removing the record from its data file and its documents as one
  change set; a record other records still refer to fails like a dangling reference, with exit 2,
  before anything is staged.
- `propose --delete` of a core document exits 1.
- With nothing to change, `propose` stages no proposal and exits 0.
- A proposal is `proposals/<id>/change-set.json` with the staged files below `proposals/<id>/files/`
  at their project paths; the JSON holds `v` (1), `id`, `created`, `source` (`cli`, `mcp:<tool>` or
  `pydantic-ai:<tool>`), `command`, `summary`, `version` and `operations`, each with `op`, `path`,
  `base`, `after` and `staged`. The ID has the transaction ID format.
- `change-set.json` is created exclusively and last, so it makes the proposal exist; a folder
  without it, left by a crash while staging, is never listed, and `proposals --discard <id>` removes
  it. An I/O failure while staging removes the folder and exits 6.
- `propose` takes no write lock, because a proposal folder is created atomically under its own ID;
  it refuses with exit 7 while a journal is incomplete.
- Proposals never expire; `proposals --discard <id>` removes one.
- A proposal is `ready` while every base holds and `stale` once one does not; a stale proposal is
  listed and refused by `apply` with exit 7, never merged.
- A `change-set.json` that does not parse, or a staged file whose digest is not its `after`, exits 1
  naming `proposals --discard`; a read failure exits 6.
- `apply` without an ID applies the only pending proposal; with none or several it exits 1 naming
  them.
- `build`, `build --check` and `apply` warn on stderr while proposals are pending and name those
  their change makes stale, or would make stale under `--check`.

### Apply

- Apply creates `write.lock` exclusively, by writing a temporary file and hard-linking it to the
  lock name, with pid, host, command, transaction ID and start time, and holds it for the
  transaction only. It removes only a lock holding its own bytes.
- It refuses with exit 7 while any journal is incomplete, and when any target's current digest
  differs from its base, before a byte is written.
- Right after taking each backup it checks the backup against the planned base; a mismatch rolls the
  transaction back and exits 7 naming the file. A new file's target must still be missing. A delete
  whose file changed since planning is put back and journalled `restored`.
- It journals `begin`, then applies documents and the snapshot, then deletes, then the lock file
  last.
- A change set with nothing to write opens no transaction and takes no lock: only an incomplete
  journal blocks it (exit 7, naming the lock holder if there is one); a held lock alone does not,
  and the command exits 0 having written nothing.
- Before each change it backs up the current file (hard link, else copy) and journals `backup`; a
  write goes to a temporary file in the target folder, is flushed and renamed onto the target, and
  the folder is flushed on POSIX; a delete renames the target into the backup; each is journalled
  `done`.
- A second kept backup of a file is named `<name>.<tx>.protonotary-backup` when the plain name holds
  other bytes.
- On success it journals `commit`, removes the proposal, keeps the backups of the last three
  transactions, and journals `end`.
- On failure it rolls back at once and exits 6; if the rollback fails too, the journal stays open
  and the message names `protonotary recover`.
- A failure after `commit` (pruning, `end`) is not rolled back: exit 6 naming `recover`, which
  finishes the clean-up. A non-I/O error inside a transaction rolls back, then exits 6 with the
  traceback; Ctrl-C does not roll back and leaves the journal for `recover`.
- Each file changes atomically; the change set is all or nothing by rollback, and a reader may
  briefly see a mix of old and new files.
- Every journal line, file, backup and folder is fsynced; there is no setting to turn it off.
- Files are written as UTF-8; documents, the lock and the snapshot with LF, so an existing
  document's newline style is not kept (D0053); a data file keeps its own newline style (S0002,
  "Writing data").
- On Windows a rename onto a file held open is retried a few times, then the transaction fails and
  rolls back.

### Recover

- `recover` settles every transaction with an incomplete journal.
- An open or rolling-back transaction is rolled back: each `done` in reverse order is restored when
  the target still has its `after` digest; a target changed since is kept, the backup is copied
  beside it as `<name>.protonotary-backup`, and `recover` exits 1 at the end, naming the kept files.
- A transaction whose journal has a damaged backup line restores what the readable lines name, keeps
  the files it cannot name (the beside copy where a sound backup exists), names every one of them,
  exits 1 (also with `--check`) and leaves the journal open; the message says to remove the
  transaction folder. Damage that hides nothing settles normally.
- A committed transaction only has its clean-up finished.
- After a successful roll-back `recover` reports what it restored and exits 0; when a roll-back
  fails, the journal stays open and `recover` exits 1.
- A roll-back that keeps a changed file (the target matches neither the planned base nor the planned
  result) leaves it, leaves the backup beside it as `<name>.protonotary-backup`, names both on
  stderr, journals `end` and makes `recover` exit 1; the journal is closed, so later writes are not
  blocked. A missing or damaged backup counts as a failed roll-back and keeps the journal open.
- A write lock with no open journal, or whose process is gone on this host, is removed; a lock from
  another host needs `recover --break-lock`. `--break-lock` always removes the lock, also one of a
  live process; without it `recover` exits 7 naming the pid and `--break-lock`. A lock younger than
  5 seconds that cannot be read counts as live.
- `recover` never rolls forward; `build` redoes the work.
- Roll-back covers every operation with a `backup` line, not only `done` ones, and decides by the
  target's digest: `before` leaves it, `after` puts the backup back, any other keeps it; so an
  operation cut off between its change and its `done` line is undone, and running it again is safe.
  `recover` loads the project like `build` does, so a project that does not load cannot be recovered
  until it does; `recover --check` exits 1, not 3, when a transaction cannot be planned.
- `recover --check` reports what recovery would do and exits 3 if it would do anything.
- While a journal is incomplete, reading commands warn, `doctor` reports a problem (exit 1), and
  writing commands and `build --check` refuse with exit 7.

### Writers and the server

- The write lock covers one transaction; a long-running server never holds it while idle.
- A held lock refuses a transaction with something to write at once with exit 7, or an error result
  naming the holder over MCP.
- The lock is a file created exclusively by hard link and checked by pid, not an operating-system
  advisory lock.
- The server loads data, configuration and lock again for each tool call.
- A proposal is applied only while its bases still hold, so a proposal older than a later build is
  refused, not merged.
- The pipeline's state lives on an object owned by the project or the server, never in module
  globals.

### Exit codes

- 0: `recover` rolled back every interrupted transaction and reported what it restored.
- 7: write blocked: the write lock is held, a journal is incomplete, or a base changed (S0005); a
  backup that differs from its planned base ends the transaction mid-way, rolled back, with 7 too.
- 6: an I/O failure during apply, rolled back or not; the message names `recover` when needed.
- 1: a path escapes its root (D0051) or the state tree path is misconfigured, an unknown proposal ID
  or an `apply` without one pending proposal, or `recover` kept a changed file, found damage it
  cannot name or failed to roll back. A damaged proposal and `propose --delete` of a core document
  exit 1 as well.
- 3: `recover --check`, `apply --check` or `proposals --discard --check` would change something.

### Data write-back

- A data-file change is a `write` operation with its base, in the same change set as the documents
  it re-renders.
- Target files and round-trip rules are those of S0002, "Writing data".
- A new record is inserted in ID order within its kind section, its fields in model order;
  `model_save` decides the values (D0045).
- `propose`, in every form, and a `build` without `--check` or `--strict` fill in a UUID4 for every
  item without `uuid`; the data file joins the change set (D0058).
- The fill-in writes only the `uuid` keys: `model_save` decides the values, and only the keys whose
  saved value differs between the record without and with its new `uuid` are written into the
  record's mapping; every other node stays as the file has it. A record whose data is no mapping,
  read through its own `model_load`, is written whole. A data file the YAML round trip cannot keep
  in its form gets a `data_reformatted` warning, as for `propose` (D0058).

### Test seams

- File access goes through a store interface with a real and an in-memory implementation; a wrapper
  fails the n-th operation.
- A failure at every step of a five-file change set leaves the old tree or the new one byte for byte
  after rollback; so does `recover` after a journal cut off after any line.

## Conformance

- Tests with the failing store over every step of a change set, and `recover` after a truncated
  journal.

## References and Links

- **Governing decisions**:
  - [D0023: One Write Path](../decisions/D0023-one-write-path.md)
  - [D0046: Journalled Write Transactions](../decisions/D0046-journalled-write-transactions.md)
  - [D0047: Operation Effect Classes](../decisions/D0047-operation-effect-classes.md)
  - [D0051: Paths Stay in Scope](../decisions/D0051-paths-stay-in-scope.md)
  - [D0058: Record UUID Details](../decisions/D0058-record-uuid-details.md)
- **Related specifications**:
  - [S0002: Project Data Tree](S0002-project-data-tree.md)
  - [S0005: Exit Codes](S0005-exit-codes.md)
  - [S0006: Lock File](S0006-lock-file.md)
  - [S0011: Commands and Options](S0011-commands-and-options.md)
  - [S0013: MCP Server and Agent Tools](S0013-mcp-server-and-agent-tools.md)

## Notes

The state tree, journal, backups, atomic writes, roll-back, write lock and `recover` are implemented
(0.1.0a1); proposals, `apply` from a proposal and data write-back are implemented for 0.1.0a2; the
server rules are implemented for 0.1.0a2 (S0013). Candidate for 0.1.0a3, not decided: the built-in
`model_save` writes derived values (`short_title`, `date`) back on a record's first write-back and a
JSON-mode date as a quoted string; derived fields could be marked so that values equal to their
derivation are dropped and dates are written unquoted.
