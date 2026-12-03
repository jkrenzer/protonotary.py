---
title: Classify Every Operation by Its Effect on the Project
id: D0047
uuid: c93d6061-1690-4c94-8b9c-eb6bf2e62e9f
addresses:
  - R0002
  - R0025
  - R0018
short_title: Operation Effect Classes
description: >-
  Each operation declares an effect class, `read`, `stage`, `write` or `destructive`, and whether it
  executes external processes; options and MCP exposure follow from it.
tags: []
author: jkrenzer
date: '2026-11-25'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-25'
    description: Initial record.
data_hash: c1:sha256:cdb3976c6fdec92d207f03a3c7a46713574f3c2c6b882f703a24d6f789266a5c
---

## Context

Which option a command takes, which MCP authority tier may call it, and whether it runs external
processes all follow from what it can do to the project. Stating this per command invites drift.

## Decision

- Each operation has an effect class: `read` writes nothing; `stage` writes into the state tree
  only; `write` changes project files, each change backed up; `destructive` removes what protonotary
  cannot restore.
- The flag `executes` marks an operation that runs an external process: `lint` with `builtin.shell`
  or `builtin.python`, and `render --lint`. `builtin.python` is gated like `builtin.shell`.
- The class is the most an operation can do, not what one call does.
- Every `write` or `destructive` operation takes `--check`; `propose` is `stage` and takes none.
- One descriptor table in code declares each operation's class, `executes`, stability, command line,
  agent tools and result model; the command line is written by hand, and a test checks it against
  the table.
- `serve` has a row of its own with effect `read`, because the row backs no tool and every tool the
  server offers is gated by its own row; it executes `never`, is provisional, and has no tools and
  no result model (maintainer, 2026-12-03, accepted as built).
- The command line offers `build`, `propose`, `apply`, `proposals` and `recover`.
- `propose` stages what `build` would write, one record given as input, or the deletion of a record;
  a record proposal holds the data file and the documents, core index and lock it changes, as one
  change set (maintainer, 2026-12-02).
- Proposals never expire; `proposals --discard` removes one, and `build` warns about pending
  proposals and names those it makes stale (maintainer, 2026-12-02).
- From 0.1.0a2, `build` also writes data files and `propose` also stages them when items lack `uuid`
  (D0058); the effect classes stay as they are.
- MCP authority tiers gate writes and external processes (D0054).
- Tiers do not gate project code: opening a project imports its Python code, such as local
  providers, model overrides and loaders, in every tier, and the documentation says so.

## Alternatives Considered

- `propose` as a writing command with its own `--check`: not chosen.
- Only `build` and `recover` on the command line, proposals through MCP only: not chosen.
- A command line generated from the descriptor table: not chosen for 0.1.0.
- Tiers that refuse project-local code outside an execution tier: not chosen.
- Record deletion deferred to 0.1.0a3: not chosen by the maintainer.
- A silent `build` while proposals are pending: not chosen by the maintainer.

## Consequences

- The `--check` rule of D0040 becomes a test over the descriptor table.
- Serving a project to an agent trusts the project's code as much as running protonotary on it.

## References and Links

- **Specifications**:
  - [S0011: Commands and Options](../specifications/S0011-commands-and-options.md)
  - [S0012: Write Pipeline](../specifications/S0012-write-pipeline.md)
  - [S0013: MCP Server and Agent Tools](../specifications/S0013-mcp-server-and-agent-tools.md)
- **Related decisions**:
  - [D0023: One Write Path](D0023-one-write-path.md)
  - [D0040: One Check Option Name](D0040-one-check-option-name.md)
  - [D0046: Journalled Write Transactions](D0046-journalled-write-transactions.md)
  - [D0054: Authority Tiers](D0054-authority-tiers.md)
  - [D0055: One Result Structure](D0055-one-result-structure.md)
  - [D0058: Record UUID Details](D0058-record-uuid-details.md)

## Notes

`recover` is implemented (0.1.0a1); the descriptor table, `propose`, `apply`, `proposals` and the
MCP tiers are implemented for 0.1.0a2 (S0011, S0012, S0013).
