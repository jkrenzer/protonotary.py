---
title: Scope the Data Tree by Facet and Rename Its Kind to project_records
id: D0012
uuid: e32385b3-54dd-415b-b6f7-5a90e160730c
addresses:
  - R0010
  - R0013
short_title: Facet-Scoped Data Tree
description: >-
  The data tree is scoped by facet with protonotary's keys under `_api/protonotary`,
  `config/protonotary` and `meta/protonotary`, its kind is `project_records`, and the old layout
  gets no shim.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:f5cdc669e7d7825322040b4d0c903c6ca2d157872b39d30a79e8d052ccb616e0
---

## Context

Other tools, such as field-marshall, read the same requirements protonotary renders. An unscoped
layout, or a data-tree kind named after architecture records only, would tie the shared data to
protonotary and to its first document type.

## Decision

- Top-level keys are `_api/<module>`, `config/<module>`, `meta/<module>` (D0036) and one section per
  record kind.
- `_api/protonotary.kind` is renamed to `project_records` now.
- Data in an unscoped layout gets no compatibility path; it is refused.
- The module key is a module-level default plus a mapping of per-facet overrides for config, API,
  meta and providers; no code compares against the literal module name.

## Alternatives Considered

- A compatibility shim for the unscoped layout: rejected, because no released data uses it.

## Consequences

- The unscoped layout is refused with a message naming the new shape.

## References and Links

- **Specification**:
  - [S0002: Project Data Tree](../specifications/S0002-project-data-tree.md)

## Notes

None.
