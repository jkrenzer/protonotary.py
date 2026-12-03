---
title: Find the Project Root by a Hierarchy That Prefers Protonotary's Own Data File
id: D0061
uuid: 2972872e-b881-43be-9336-8e9d21b709a6
addresses:
  - R0003
short_title: Root Discovery Hierarchy
description: >-
  The project root is found by a hierarchy: a location named directly wins; otherwise a preference
  decides, which by default is protonotary's own data file and can be changed in its configuration,
  the environment or on the command line.
tags: []
author: jkrenzer
date: '2026-12-03'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-12-03'
    description: Initial record.
data_hash: c1:sha256:1480121984b66bc117bd51ccd063f6b15eb1b03fb76bead0142bf7e6771b0e35
---

## Context

Until 0.1.0a1 the project root is the nearest folder above the data file holding `pyproject.toml` or
`.git` (S0002), while the data file is `--data`, `$PROTONOTARY_DATA` or the nearest
`protonotary.yaml` upwards. A sample project copied into a subfolder of a repository, with its own
`protonotary.yaml` but without `pyproject.toml` or `.git`, was therefore built with the enclosing
repository as its root: data and root came from different projects (found while dogfooding,
2026-12-03).

## Decision

- "Implement a hierarchy. Prefer our own config by default (except in there or in ENV or command
  line the preference is changed or we are pointed to a location directly)." (maintainer,
  2026-12-03)
- The project root is found by a hierarchy: a location named directly wins over every preference
  (maintainer, 2026-12-03).
- Otherwise a preference decides; by default it prefers protonotary's own data file over the
  repository markers `pyproject.toml` and `.git` (maintainer, 2026-12-03).
- The preference can be changed in protonotary's own configuration, in the environment and on the
  command line; a location can be named directly in the environment and on the command line
  (maintainer, 2026-12-03).
- The repository markers, the rule until 0.1.0a1, remain a preference that can be chosen.
- Protonotary's own installation still never takes part in finding the root (R0003).
- D0062 decides the names, the precedence and the remaining details.

## Alternatives Considered

- Keeping the repository markers as the only rule: not chosen, because data and root can then come
  from different projects.
- Refusing a data file whose folder is not the root: not chosen, because a project may keep its data
  file in a subfolder on purpose.

## Consequences

- A `protonotary.yaml` in a subfolder of a repository takes its own folder as the root by default; a
  project that relies on the repository's root must choose the repository preference or name the
  root directly.
- Protonotary's own `protonotary.yaml` lies at the repository root, so its root does not change.

## References and Links

- **Requirements**:
  - [R0003: Project-Relative Paths](../requirements/R0003-project-relative-paths.md)
- **Decisions**:
  - [D0051: Paths Stay in Scope](D0051-paths-stay-in-scope.md)
  - [D0062: Root Discovery Details](D0062-root-discovery-details.md)
- **Specifications**:
  - [S0002: Project Data Tree](../specifications/S0002-project-data-tree.md)
  - [S0011: Commands and Options](../specifications/S0011-commands-and-options.md)

## Notes

Planned for 0.1.0a2; not implemented yet.
