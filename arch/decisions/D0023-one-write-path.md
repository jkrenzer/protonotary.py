---
title: Write Every File Through One Propose-and-Apply Path
id: D0023
uuid: 3f43809e-79c8-444b-b408-cc0851d63e2f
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
data_hash: c1:sha256:15e9e261978af796b9c829b6a2e71980707af998c78b92c8fe44307ccf29857d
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
