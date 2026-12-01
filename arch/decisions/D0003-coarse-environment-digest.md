---
title: Use One Coarse Digest for All of config/protonotary
id: D0003
addresses:
  - R0008
short_title: Coarse Environment Digest
description: >-
  One fingerprint covers the resolved provider set and one digest the whole of `config/protonotary`;
  any change in either rebuilds every document protonotary owns.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:c8c8e63fdb8ce4ea2edbc3ecfb4ef2845cb4ae0fe830dbf525a5de34ebf8278b
---

## Context

A finer digest would rebuild only documents affected by a configuration key, but which key affects
which file depends on templates and providers and cannot be known reliably.

## Decision

- The configuration part of every document's `input_hash` is one digest over the whole validated
  `config/protonotary`.
- The provider part is one fingerprint over the whole resolved provider set; any change in it, too,
  rebuilds every document protonotary owns.

## Alternatives Considered

- Per-document configuration slices: rejected, because a wrong slice yields a stale document, and a
  needless rebuild is cheaper than a stale one.

## Consequences

- Changing the wrap width or any kind setting rebuilds everything.
- `explain` can always name `config` or the provider set as the moved part.

## References and Links

None.

## Notes

None.
