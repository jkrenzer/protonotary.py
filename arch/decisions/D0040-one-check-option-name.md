---
title: Name the Check Option of Every Writing Command --check
id: D0040
uuid: e4e4c091-954a-40a1-aa39-8499f0f81b46
addresses:
  - R0002
short_title: One Check Option Name
description: >-
  `--check` is the general preferred name of the option that shows what a writing command would do
  without writing, for current and future commands; there is no `--dry-run` and no `--write`.
tags: []
author: jkrenzer
date: '2026-11-03'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-03'
    description: Initial record.
data_hash: c1:sha256:3bba7a37bb94d98f2c16894afcdf242d7b35424bd33779a997afa7087c54f7ae
---

## Context

D0039 asks for one harmonized name for the option that checks what a writing command would do; the
maintainer named `--check` or `--dry-run`. `build --check` exists already, and exit code 3 reads
"`--check` found drift" (S0005).

## Decision

- `--check` is the general preferred option name for showing what a writing command would do, for
  current and future commands.
- `--check` writes nothing, lists what would change, and exits 3 if anything would.
- There is no `--dry-run` alias, and no `--write` option, since writing is the default.

## Alternatives Considered

- `--dry-run`: not chosen, because `--check` is in use and exit code 3 is tied to it.
- Both names, one as an alias: not chosen, because two spellings undo the harmonization.

## Consequences

- Exit code 3 keeps its meaning for every writing command, current or planned.
- Which commands take `--check` follows from their effect class (D0047).

## References and Links

- **Specification**:
  - [S0011: Commands and Options](../specifications/S0011-commands-and-options.md)
- **Governing decision**:
  - [D0039: Commands and Options Specified](../decisions/D0039-commands-and-options-specified.md)

## Notes

None.
