---
title: Report Build Results on stdout and Degradations on stderr
id: D0049
addresses:
  - R0002
short_title: Build Output Streams
description: >-
  Proposed: `build` prints each document's status and the lock line to stdout and its degradations
  to stderr.
tags: []
author: jkrenzer
date: '2026-11-26'
state: proposed
version: 0.1.0
revisions:
  - version: 0.1.0
    date: '2026-11-26'
    description: Initial record.
data_hash: c1:sha256:9b27c756aac0381bde6fe462a77069a4c5864da71344cbfb10dfc235e3dfd830
---

## Context

D0048 keeps stdout for a command's results. `build` lists one line per document with its status and
a line for the lock; degradations are warnings about the build. Whether degradations belong on
stderr is open (maintainer's question 3, 2026-11-26).

## Decision

- Proposed: `build` prints one line per document, `status<TAB>path`, then `updated<TAB>path`
  (`stale<TAB>path` under `--check`) when the lock changes, to stdout.
- Proposed: warnings about untracked files and degradations go to stderr.

## Alternatives Considered

- Degradations as part of the stdout report: not proposed, because a caller processing the document
  list would have to filter them out.

## Consequences

- A script can process the status lines without filtering out warnings.
- `--strict` still reports degradations through exit code 4 (S0005).

## References and Links

- **Related decision**:
  - [D0048: Stdout for Results Only](D0048-stdout-for-results-only.md)

## Notes

None.
