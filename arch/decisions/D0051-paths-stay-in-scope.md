---
title: Paths Stay in Scope
id: D0051
addresses:
  - R0003
  - R0025
short_title: Paths Stay in Scope
description: >-
  Every path chancellor takes from data, configuration, the lock, a journal, command-line arguments
  or a provider manifest is resolved and must lie inside its allowed root; a symlink that resolves
  outside is refused, and an escape exits 1.
tags: []
author: jkrenzer
date: '2026-11-27'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-27'
    description: Initial record.
data_hash: c1:sha256:2cd2334363feaf9ab2b034e8930fb7a3ef9049fec76aec21395127cc36da427a
---

## Context

Chancellor reads and writes files named by data, configuration, the lock, journals, command-line
arguments and provider manifests. Any of them can contain `..`, an absolute path or a symlink that
leads out of the place it belongs. On 2026-11-27 the maintainer asked: "If not already done so,
check all the path's (e.g. using pathlib's capabilities) to make sure they do not escape scope". The
audit found some call sites that confined only a folder, or only checked text.

## Decision

- Every path from data, configuration, the lock, a journal, command-line arguments or a provider
  manifest is resolved (symlinks and `..` included) and must lie inside its allowed root.
- The allowed root is the project root for documents, data files, the lock, the snapshot and linter
  paths; the state tree for the journal, backups and temporary files; a local provider's template
  folder for its templates.
- A symlink that resolves outside its root is refused.
- A path that escapes exits 1 with a message naming the setting or file.
- One helper does the check for every call site, so that no site checks by text.

## Alternatives Considered

- Check only the folder part of a path, or the path as text: rejected, because a file symlink or a
  later path component can still lead out.

## Consequences

- A project that deliberately links a data file or document from outside its root has to move or
  copy it inside.
- Paths read from the user's own command line to name an input (`INPUT`, `--data`) are not scoped;
  they define what the user asked for.

## References and Links

- **Related records**:
  - [R0003: Paths Resolve Against the Consuming Project and Never Into Another Repository](../requirements/R0003-project-relative-paths.md)
  - [S0002: Project Data Tree](../specifications/S0002-project-data-tree.md)
  - [S0012: Write Pipeline](../specifications/S0012-write-pipeline.md)
  - [S0001: Provider Manifest](../specifications/S0001-provider-manifest.md)

## Notes

None.
