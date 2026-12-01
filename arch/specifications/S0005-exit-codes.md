---
title: Exit Codes of Every Protonotary Command
id: S0005
addresses:
  - R0018
  - R0020
short_title: Exit Codes
description: The exit codes every protonotary command returns and what each means.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:7fb925c3adf15347a2234f31b1d99454bf512a28405f7f16b14a034f9b4b4f7e
---

## Context

Scripts, hooks and CI react to protonotary by its exit code.

## Subject

- The process exit code of the `protonotary` console script.
- Excluded: messages on stderr, which may change.

## Terms

- Drift: a document whose bytes or inputs differ from what the data and the lock say it should be.
- Degradation: a build input protonotary cannot fingerprint reliably.

## Specification

### Codes

- 0: success, including `recover` after a successful roll-back (S0012).
- 1: configuration error, including `builtin.none` under `lint`, command-line misuse (D0029), a
  template that fails while rendering, an input file that is not valid UTF-8 (data file, `render` or
  `lint` INPUT), a `module:Class` reference whose module fails to import (D0010), problems `doctor`
  finds outside the record data, such as untracked documents (D0035), and `recover` when a roll-back
  fails or keeps a changed file (S0012).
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

- `tests/test_cli.py` asserts codes 0 to 6; code 7 is asserted in `tests/test_write_pipeline.py`
  (`test_held_lock_blocks_build` and the other blocked-write tests).
- `protonotary --help` shows the table.

## References and Links

- **Governing decision**:
  - [D0010: Fixed Exit Codes](../decisions/D0010-fixed-exit-codes.md)
  - [D0029: Usage Errors and Ref Resolution](../decisions/D0029-usage-errors-and-ref-resolution.md)
  - [D0046: Journalled Write Transactions](../decisions/D0046-journalled-write-transactions.md)

## Notes

Code 7 is returned by the write pipeline (S0012) when a write is blocked.
