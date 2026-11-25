---
title: Keep and Report Documents Chancellor Cannot Vouch For
id: D0035
addresses:
  - R0014
short_title: Unvouched Documents Kept
description: >-
  Proposed: documents an unusable lock still names are reported as orphans and kept, and unknown
  files in a kind's output folder are warned about and kept; `doctor` flags them.
tags: []
author: jkrenzer
date: '2026-10-30'
state: proposed
version: 0.1.0
revisions:
  - version: 0.1.0
    date: '2026-10-30'
    description: Initial record.
data_hash: c1:sha256:7313f57df6419f9674fc55fa4611988dd3374d80b6595ed08058031370bcd333
---

## Context

An outdated lock is ignored and everything is rebuilt (R0009). A cold build knows nothing of the
documents the old lock tracked, so a renamed document stays behind and looks current.

## Decision

- The document paths of an unusable lock are read best effort; those still on disk are reported as
  orphans and never deleted, because their hashes cannot be trusted.
- A file in a kind's output folder named `<ID>…<suffix>`, with an ID matching the kind's pattern and
  unknown to the plan and every lock, is listed as untracked with a warning, kept, and not counted
  as drift.
- `doctor` reports untracked documents as problems and exits 1.

## Alternatives Considered

- Delete such files: rejected, because chancellor cannot tell whether someone edited them.

## Consequences

- A stale document after a lock-format change is visible instead of silent; removing it stays a
  person's decision.
- Documents of a kind whose data file is missing are kept by the rule of D0019, not by this record.

## References and Links

- **Related decision**:
  - [D0019: Per-Kind Data Files](D0019-per-kind-data-files.md)

## Notes

The maintainer confirmed that `doctor` exits 1 for untracked documents; the rest of the record is
still proposed.
