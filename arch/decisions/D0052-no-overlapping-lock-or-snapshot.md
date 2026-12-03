---
title: Refuse Lock and Snapshot Paths That Overlap Files Protonotary Reads or Writes
id: D0052
uuid: 74aa8550-d6a9-4b8c-b4d6-451c4f8f4fdd
addresses:
  - R0025
short_title: No Overlapping Lock or Snapshot
description: >-
  A lock or snapshot path that equals a file protonotary reads while loading, a document path or the
  other of the two is refused with exit 1 before anything is written.
tags: []
author: jkrenzer
date: '2026-11-28'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-28'
    description: Initial record.
data_hash: c1:sha256:8fab845a49763ff6b65b189bf688833e2b7c279b77eb611388596c81a0ff8c4c
---

## Context

The layout keys `lock` and `snapshot` can name any path inside the project. In the 0.1.0a1 readiness
review, `--set snapshot=protonotary.yaml` overwrote the data file and `--set lock=<document>`
overwrote a document, both with exit 0, and a snapshot equal to the lock broke every later write. On
2026-11-28 the maintainer treated this as a blocker and chose to refuse such paths. On 2026-11-30
the maintainer widened the guard to "every file the load reads".

## Decision

- A lock or snapshot path that equals any file protonotary reads while loading the project, a
  document path, planned or recorded in the lock, or the other of the two is refused with exit 1
  (maintainer, 2026-11-30: "Every file the load reads").
- The check runs before anything is written, for paths from the configuration and from `--set`
  alike.
- The files the load reads are the main data file and its includes, every kind's `data` file, also
  one that does not exist yet, the files configuration loaders read, local provider manifests,
  templates, Python sources named by settings such as `path/to/file.py:Class`, and the root markers
  present in the project root (`pyproject.toml`, `protonotary.yaml`, and `.git` when it is a file),
  which find the project (maintainer, 2026-11-30); the documents are those the records plan and
  those listed in the lock.
- Paths are compared resolved and case-folded, so a layout that collides only on a case-insensitive
  file system is refused as well (approved with the 0.1.0a1 fix round on 2026-11-28).
- `build --check` refuses such a layout too, and `doctor` reports it as a problem.

## Alternatives Considered

- Let the later write win: rejected, because it loses data without a message.

## Consequences

- A project whose lock or snapshot names such a path has to move it before the next write.

## References and Links

- **Related records**:
  - [R0025: Recoverable Writes](../requirements/R0025-recoverable-writes.md)
  - [S0002: Project Data Tree](../specifications/S0002-project-data-tree.md)
  - [D0028: Data Snapshot Export](D0028-data-snapshot-export.md)
  - [D0051: Paths Stay in Scope](D0051-paths-stay-in-scope.md)

## Notes

None.
