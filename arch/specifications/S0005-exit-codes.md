---
title: Exit Codes of Every Chancellor Command
id: S0005
addresses:
  - R0018
  - R0020
short_title: Exit Codes
description: The exit codes every chancellor command returns and what each means.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:1ce31914c981bb22b211f6120b82bde93c7c9429e722d000dde5b9b2a82d6ebb
---

## Context

Scripts, hooks and CI react to chancellor by its exit code.

## Subject

- The process exit code of the `chancellor` console script.
- Excluded: messages on stderr, which may change.

## Terms

- Drift: a document whose bytes or inputs differ from what the data and the lock say it should be.
- Degradation: a build input chancellor cannot fingerprint reliably.

## Specification

### Codes

- 0: success, including `recover` after a successful roll-back (S0012).
- 1: configuration error, including `builtin.none` under `lint`, command-line misuse (D0029) and
  problems `doctor` finds outside the record data, such as untracked documents (D0035), and
  `recover` when a roll-back fails or keeps a changed file (S0012).
- 2: record data invalid: duplicate IDs, also across files, dangling refs, one-sided links found by
  `doctor`, a record failing its model.
- 3: `--check` found drift.
- 4: `--strict` found degradations.
- 5: the linter reported problems.
- 6: internal error.
- 7: write blocked: nothing was written; another writer holds the write lock, a write was
  interrupted and awaits `recover`, or a file changed since the change was prepared (S0012).

### Documentation

- The table appears in the CLI help, and each command's help names the codes it can return.

## Conformance

- `tests/test_cli.py` asserts each code.
- `chancellor --help` shows the table.

## References and Links

- **Governing decision**:
  - [D0010: Fixed Exit Codes](../decisions/D0010-fixed-exit-codes.md)
  - [D0029: Usage Errors and Ref Resolution](../decisions/D0029-usage-errors-and-ref-resolution.md)
  - [D0046: Journalled Write Transactions](../decisions/D0046-journalled-write-transactions.md)

## Notes

Code 7 is returned by the write pipeline (S0012) when a write is blocked.
