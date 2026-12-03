---
title: Merge Consumer, Provider and Built-In Configuration
id: D0042
uuid: f69d4198-8003-4f8a-aa43-280ccecf0853
addresses:
  - R0012
  - R0015
short_title: Configuration Merge Rules
description: >-
  `kinds` merges field by field and other nested values replace each other whole; root-model and
  bootstrap rules settle which source and model apply.
tags: []
author: jkrenzer
date: '2026-11-04'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-04'
    description: Initial record.
data_hash: c1:sha256:0fc23369d598941953042cf03fd0f81466db123f412be49bdabf0af3349bb35c
---

## Context

D0030 fixes the priority of configuration sources, which the maintainer confirmed. How values of
different sources combine, and which keys a source may set at all, were settled while coding and are
in the user documentation, but in no record.

## Decision

- `kinds` merges field by field; other nested values replace each other whole.
- A consumer default for a kind no provider registers exits 1, and an explicit `None` wins over a
  lower source.
- Kinds a supplied root model declares are validated by it; undeclared kinds go through the
  generated path.
- Model overrides are refused only for kinds the root model declares.
- The bootstrap keys `providers`, `include`, `loaders` and `data_model` are read only from the main
  data file, and `--set` cannot reach them.

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- A consumer can change one field of a kind without restating the others.

## References and Links

- **Related decisions**:
  - [D0030: Root Models by Inheritance](D0030-root-models-by-inheritance.md)
  - [D0034: Config Loaders and Overrides](D0034-config-loaders-and-overrides.md)
- **Specification**:
  - [S0002: Project Data Tree](../specifications/S0002-project-data-tree.md)

## Notes

None.
