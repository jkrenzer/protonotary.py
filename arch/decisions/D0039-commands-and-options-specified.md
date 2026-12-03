---
title: Cover Commands and Options by a Specification
id: D0039
uuid: 109524e3-4362-4792-86ff-725740baa4eb
addresses:
  - R0002
short_title: Commands and Options Specified
description: >-
  Protonotary's commands and options are covered by a specification; `build` writes by default, and
  every writing command has an option that shows what would happen without writing.
tags: []
author: jkrenzer
date: '2026-11-03'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-03'
    description: Initial record.
data_hash: c1:sha256:66fe4ac82cdbc1e005fbee5590b3225209c6c38d791e14ebf3fc426e7cb3b514
---

## Context

R0002 keeps the verbs available but fixes neither their options nor which of them write. While
coding, `build` changed from the earlier renderer's form, which compared by default and wrote only
with `--write`, to writing by default, and no record carried the change. D0026 records the new forms
of `hash` and `schema` only.

## Decision

- Commands and options are covered by a specification (S0011).
- The specification may state each command on its own or one rule over a set of commands, such as
  `plugin <plugin name> version`.
- `build` writes by default.
- Every writing command has an option that checks what would happen without writing; the option has
  one harmonized name across all commands (D0040).

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- A script that ran bare `build` to compare must add the check option.
- A new command or option is added to the specification with the code.

## References and Links

- **Specification**:
  - [S0011: Commands and Options](../specifications/S0011-commands-and-options.md)
- **Related decisions**:
  - [D0040: One Check Option Name](../decisions/D0040-one-check-option-name.md)
  - [D0026: CLI Changes While Coding](../decisions/D0026-cli-changes-while-coding.md)

## Notes

None.
