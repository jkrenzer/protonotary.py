---
title: Command-Line Changes Taken While Coding
id: D0026
uuid: 3ff16aac-47a6-45af-ad13-205a8c70121b
addresses:
  - R0002
short_title: CLI Changes While Coding
description: >-
  `hash [IDS]` and `schema data` replace the old forms `hash INPUT` and `schema architecture`,
  without aliases.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:116f87526259a02156cd28fd1301cf4897bc8f11f7dd9aa222856cd1a086e623
---

## Context

R0002 keeps the verbs available but does not fix their arguments. `hash` works on the project's
records, and the data-tree schema is named after the data tree.

## Decision

- `hash [IDS]` prints the data hash of records of the project, replacing `hash INPUT`.
- `schema data` prints the data-tree schema, replacing `schema architecture`.
- No aliases for the old forms.

## Alternatives Considered

- Keeping the old forms as aliases, rejected by the maintainer.

## Consequences

- Scripts that call the earlier forms must change.

## References and Links

- **Specification**:
  - [S0011: Commands and Options](../specifications/S0011-commands-and-options.md)
- **Related decision**:
  - [D0039: Commands and Options Specified](../decisions/D0039-commands-and-options-specified.md)

## Notes

None.
