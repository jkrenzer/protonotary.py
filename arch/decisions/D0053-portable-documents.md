---
title: Keep Document Paths and Line Endings Portable Across Platforms
id: D0053
uuid: afd4aff5-0731-4ab9-b14c-d5829a7241d9
addresses:
  - R0003
short_title: Portable Documents
description: >-
  Document paths that some platform cannot hold are refused while planning, and a document that
  differs only in CRLF or LF line endings counts as unchanged.
tags: []
author: jkrenzer
date: '2026-11-28'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-28'
    description: Initial record.
data_hash: c1:sha256:8ae61e05b531d7c7ee99dde168d2df2e18d4946c67c04c4344d56377c6b04181
---

## Context

Document names come from record IDs and short titles, so data can produce a name that one platform
cannot create: too long, a Windows device name, a forbidden character or a path separator inside an
ID. A checkout with `core.autocrlf` turns the LF documents protonotary writes into CRLF and would
make every document look changed. The 0.1.0a1 readiness review found both; the fixes were approved
with the fix round on 2026-11-28.

## Decision

- A document path is refused with exit 1 while planning, also under `--check`, when a file name is
  not a single name (an ID holding `/` or `\`), is a name Windows refuses (the device names `CON`,
  `PRN`, `AUX`, `NUL`, `COM1` to `COM9` and `LPT1` to `LPT9`, also with an extension; the characters
  `<>:"|?*\` and control characters; a trailing space or dot), is longer than 255 UTF-8 bytes, or
  when the path relative to the project root is longer than 240 characters.
- The same rules apply on every platform and to the components of a kind's output folder.
- Documents compare after CRLF-to-LF normalisation: a document that differs from what the lock
  records only in its line endings is unchanged, is not reported as drift and is not rewritten; a
  real change rewrites it with LF.

## Alternatives Considered

- Refuse CRLF documents: rejected as the larger change; comparing normalised text is safe because
  the lock already digests normalised text.
- Check names only on the platform that runs: rejected, because a repository built on Linux must
  still check out on Windows.

## Consequences

- A record whose ID or short title yields such a name has to be renamed before it builds.
- A document kept in CRLF by a checkout keeps its line endings until its content changes.

## References and Links

- **Related records**:
  - [R0003: Project-Relative Paths](../requirements/R0003-project-relative-paths.md)
  - [S0002: Project Data Tree](../specifications/S0002-project-data-tree.md)
  - [S0006: Lock File](../specifications/S0006-lock-file.md)
  - [D0051: Paths Stay in Scope](D0051-paths-stay-in-scope.md)

## Notes

None.
