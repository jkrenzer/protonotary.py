---
title: Write Every File Through One Propose-and-Apply Path
id: D0023
addresses:
  - R0025
short_title: One Write Path
description: >-
  Nothing is written outside the state tree except by `apply`, and `output_path_for` is the only
  place output paths are built.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:704090ad1e5d85a03ac01cf61018df40304c3d8c0184f17993a3f2000e0d3a51
---

## Context

When commands write files on their own and tools build paths on their own, partial writes and
divergent path rules follow.

## Decision

- One write path; nothing is written outside the state tree except by `apply`.
- `output_path_for` is the only place an output path is constructed; paths are never parsed back
  into records.

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- The MCP server's authority tiers default to `propose`.
- `build` proposes and applies in one process, with the staged bytes kept in memory (S0012).

## References and Links

- **Related records**:
  - [D0046: Journalled Write Transactions](D0046-journalled-write-transactions.md)
  - [D0047: Operation Effect Classes](D0047-operation-effect-classes.md)
  - [S0012: Write Pipeline](../specifications/S0012-write-pipeline.md)

## Notes

The write pipeline is specified in S0012 and decided in D0046 and D0047.
