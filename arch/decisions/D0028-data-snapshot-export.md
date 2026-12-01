---
title: Export a Snapshot of the Validated Data on Request
id: D0028
addresses:
  - R0010
short_title: Data Snapshot Export
description: >-
  On request, protonotary writes the validated data tree as JSON to a configured path; the snapshot
  is output, never input.
tags: []
author: jkrenzer
date: '2026-10-30'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-30'
    description: Initial record.
data_hash: c1:sha256:4578d0f2b98f2f51f3a234ac9306287d92ffcea458817ae5215d4a56c1ddef39
---

## Context

Other tools may want the validated data with every default filled rather than the raw YAML, for
example to index records or to check them in CI.

## Decision

- `config/protonotary/snapshot` names a path; when it is set, `build` writes the validated data tree
  there as JSON.
- The snapshot is opt-in and is excluded from every document's inputs.

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- Writing a snapshot never causes a rebuild.

## References and Links

None.

## Notes

None.
