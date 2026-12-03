---
title: Exit Codes of Every Protonotary Command
id: S0005
uuid: 2063a5ff-c14d-4819-a0f4-672961e45d6c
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
data_hash: c1:sha256:d2ca310a2bc9176c13c8a415f6701cb4f675215a633f2a94a302129c92dd04e2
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
- 1: configuration error, including `builtin.none` under `lint`, command-line misuse (D0029) and an
  invalid `--json-input` request (S0014), a template that fails while rendering, an input file that
  is not valid UTF-8 (data file, `render` or `lint` INPUT), a `module:Class` reference whose module
  fails to import (D0010), a `builtin.python` linter that fails to import, returns something other
  than a `LintResult` or raises (D0008), an unknown proposal ID or an `apply` without one pending
  proposal (S0012), problems `doctor` finds outside the record data, such as untracked documents
  (D0035), and `recover` when a roll-back fails or keeps a changed file (S0012). A damaged proposal
  and `propose --delete` of a core document exit 1 too (S0012).
- 2: record data invalid: duplicate IDs, also across files, dangling refs, one-sided links found by
  `doctor`, a record failing its model.
- 3: `--check` found drift, or would change files (`apply --check`, `proposals --discard --check`,
  `recover --check`).
- 4: `--strict` found degradations.
- 5: the linter reported problems.
- 6: internal error.
- 7: write blocked: nothing was written; another writer holds the write lock, a write was
  interrupted and awaits `recover`, or a file changed since the change was prepared (S0012).

### Planned for 0.1.0a2

Specified for 0.1.0a2 and not implemented yet.

- 2 also covers record identity: a changed, removed or shared `uuid` (D0058), and an item without
  `uuid` under `build --check` or `build --strict` (D0060).
- 1 also covers a data file or provider manifest declaring a former `_api` version (D0059, D0060).
- 1 also covers root discovery: a named root (`--root`, `$PROTONOTARY_ROOT`) that is not an existing
  folder, an unknown `root_discovery` value, a data file outside a named root, and
  `--set root_discovery=...` (D0062).

### Documentation

- The table appears in the CLI help, and each command's help names the codes it can return.
- In the structured mode (S0014) and in agent tool results (S0013) a code appears as `exit` together
  with `name`, the code's name in lower case (`success`, `config`, `input`, `drift`, `degraded`,
  `lint`, `internal`, `blocked`); agent tool results also use `not_permitted` with `exit` 1 for a
  tier refusal, which is never a process exit code (D0054).

## Conformance

- `tests/test_cli.py` asserts codes 0 to 6; code 7 is asserted in `tests/test_write_pipeline.py`
  (`test_held_lock_blocks_build` and the other blocked-write tests).
- `protonotary --help` shows the table.

## References and Links

- **Governing decision**:
  - [D0010: Fixed Exit Codes](../decisions/D0010-fixed-exit-codes.md)
  - [D0029: Usage Errors and Ref Resolution](../decisions/D0029-usage-errors-and-ref-resolution.md)
  - [D0046: Journalled Write Transactions](../decisions/D0046-journalled-write-transactions.md)
- **Related specifications**:
  - [S0013: MCP Server and Agent Tools](S0013-mcp-server-and-agent-tools.md)
  - [S0014: Structured CLI Mode](S0014-structured-cli-mode.md)
- **Record identity and format versions**:
  - [D0058: Record UUID Details](../decisions/D0058-record-uuid-details.md)
  - [D0059: API Versions in Major Zero](../decisions/D0059-api-versions-in-major-zero.md)
  - [D0060: UUID and Version Refusals](../decisions/D0060-uuid-and-version-refusals.md)
- **Root discovery**:
  - [D0062: Root Discovery Details](../decisions/D0062-root-discovery-details.md)

## Notes

Code 7 is returned by the write pipeline (S0012) when a write is blocked. The codes added to 1 and 3
for proposals, the structured mode and `builtin.python` are specified for 0.1.0a2.
