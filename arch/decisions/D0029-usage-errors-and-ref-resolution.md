---
title: Usage Errors and Ref Resolution Taken While Coding
id: D0029
addresses:
  - R0020
  - R0024
short_title: Usage Errors and Ref Resolution
description: >-
  Command-line misuse exits 1, and a reference shaped like a registered kind's ID must resolve;
  external references are written so they cannot be mistaken for one.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:562982eff44d15e88145e1be6703c31dba643e30034d5dbb55770ee76c608063
---

## Context

The exit-code table does not say which code command-line misuse returns, nor how protonotary tells a
record ID from an external identifier.

## Decision

- Command-line misuse exits 1, as a configuration error.
- A ref shaped like an ID of a registered kind must resolve to a record, else the input is invalid,
  except historic absolute references (S0008); any other value is an external identifier.
- A dangling reference shaped like an ID fails with a hint to write an external reference as
  `<project>:<version>:<id>` or as a URL; a local absolute ID's first part parses as a version
  (S0008).
- A kind declared with `fields` may give an `id_pattern`: every record ID of the kind must match it
  as a whole, and a reference value of that shape that names no record is dangling (exit 2). Without
  it, a value naming an existing record of the kind is a reference to it and any other value stays
  external (maintainer, 2026-11-28).

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- A typo in an ID of a known kind fails the build instead of passing as external.
- A declarative kind without `id_pattern` cannot catch a typo in a reference to it.

## References and Links

None.

## Notes

None.
