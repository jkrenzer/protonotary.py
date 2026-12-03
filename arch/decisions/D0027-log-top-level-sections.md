---
title: Log Every Top-Level Section at INFO Level
id: D0027
uuid: f0398665-6974-4b0a-87f8-03fdcb438f55
addresses:
  - R0010
short_title: Log Top-Level Sections
description: >-
  Protonotary logs every top-level section of the data tree it encounters at INFO level, and the
  user documentation explains raising the log level to investigate the YAML.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:1a160c1d9dac2afa781b2b9cfaed13fae39fe55587d3c8ea64efc324d3522676
---

## Context

Other modules may keep their own sections in the shared data tree (R0010), so protonotary cannot
reject a section it does not know, and a misspelt kind section would be ignored silently.

## Decision

- Every top-level section encountered is logged at INFO level, for debugging.
- The user documentation tells users to raise the log level to look into problems with the YAML.

## Alternatives Considered

- An `unknown-section` degradation that fails `--strict`: not chosen.

## Consequences

- An unknown section is neither an error nor a degradation.

## References and Links

None.

## Notes

None.
