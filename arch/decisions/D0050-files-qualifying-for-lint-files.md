---
title: Select the Files of lint --files by Their Documents
id: D0050
uuid: 221416e2-e1ae-4389-ad7c-fa54219d01e7
addresses:
  - R0002
short_title: Files Qualifying for lint --files
description: >-
  `lint --files` accepts a path if it is the document of a record or of a lock entry, ignores lock
  entries outside the project root, and exits 1 for any other or missing path.
tags: []
author: jkrenzer
date: '2026-11-26'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-26'
    description: Initial record.
data_hash: c1:sha256:c8905a20072f6defcc65c357d1fcf3144539264491b0582de749902403c57570
---

## Context

`lint --files` (S0011) lints files on disk with the configured linter, which is project-wide; the
paths given decide what is linted. The maintainer confirmed the rule below on 2026-11-26.

## Decision

- A path qualifies if it is the document of a record or of a lock entry; documents that only the
  lock knows count.
- Lock entries that point outside the project root are ignored.
- Any other path, and a path that does not exist, makes the command exit 1 with a message.
- A document listed only in a lock that cannot be read in full (a damaged lock) is refused with exit
  1, and the message names the reason (the lock is damaged), instead of being linted on the strength
  of a best-effort reading. The maintainer chose to keep this on 2026-11-27.

## Alternatives Considered

- Select the files by file extension or by the kind of a folder: not proposed, because the lock and
  the records already say which files are documents.

## Consequences

- A file that is not a built document cannot be linted through protonotary.
- Orphaned documents that are still in the lock can be linted.

## References and Links

- **Related records**:
  - [S0011: Commands and Options](../specifications/S0011-commands-and-options.md)
  - [D0048: Stdout for Results Only](D0048-stdout-for-results-only.md)

## Notes

None.
