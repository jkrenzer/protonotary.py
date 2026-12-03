---
title: Export a Snapshot of the Validated Data on Request
id: D0028
uuid: c1af9c1c-fd6f-4276-a2ef-97a37cdede1d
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
data_hash: c1:sha256:864be8acb387f46d3fc1460fff1007c8f5b0bbfd8e20f195276d91c502b93984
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
