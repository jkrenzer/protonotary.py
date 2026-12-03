---
title: Use a Fixed Exit-Code Table With One Meaning per Code
id: D0010
uuid: ce67bad8-9447-4820-863a-e77bdef5df68
addresses:
  - R0020
short_title: Fixed Exit Codes
description: Protonotary returns one of eight exit codes with fixed meanings from every command.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:ab3c22e33d7c453940a247bfd80dfc82bfac6eedaf7fbbdbfc78e1e94b5aba1a
---

## Context

A script has to tell a misconfiguration from a finding, so every kind of result gets its own code
instead of a habit of returning 1.

## Decision

- Codes 0 to 7 mean success, configuration error, invalid input, drift, degradations, lint findings,
  internal error and write blocked.
- Exit code 2 is for record data errors, including one-sided links that `doctor` finds and record
  data defined twice across files.
- Code 7, write blocked, means that nothing was written and the write can be retried or settled with
  `recover` (D0046). `recover` itself exits 0 after a successful roll-back and reports what it
  restored, and 1 when a roll-back fails or keeps a changed file; it never exits 7 after writing.
- A template that fails while rendering and an input file that is not valid UTF-8 are user errors
  and exit 1, not 6 (maintainer, 2026-11-28); so does a `module:Class` reference whose module fails
  to import. Code 6 stays for protonotary's own faults.

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- Hooks and CI can react to drift, degradation and lint findings separately.

## References and Links

- **Specification**:
  - [S0005: Exit Codes](../specifications/S0005-exit-codes.md)

## Notes

Command-line misuse exits 1, as a configuration error (D0029).
