---
title: Digest the Validated Configuration in Protonotary, Not in the Loader
id: D0020
uuid: 28fdf3cf-c7a6-4991-b7fe-15578c2cef31
addresses:
  - R0008
  - R0011
  - R0012
  - R0021
short_title: Config Digest by Protonotary
description: >-
  Configuration loaders return data only; protonotary digests the validated configuration with
  defaults filled and without layout keys.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:c261306e1d7be9abd9d219f86389d2b4d958857d66a1f329223c976bdae2fd53
---

## Context

If every loader returned a digest of its own configuration, loaders could disagree on the canonical
form, and an omitted default would digest differently from a written one.

## Decision

- `ConfigLoader.load()` returns the raw mapping and its origin, no digest.
- Protonotary digests the validated configuration with defaults filled.
- Layout keys, `include`, `loaders`, `kinds.<kind>.data`, `snapshot`, `lock` and `state`, are
  excluded from the digest.
- The `linter` setting is a report-only key, excluded from the digest as well, because linting
  writes nothing into documents or the lock.
- The `serve` settings (`serve/max_tier`, `serve/allow_exec`, `serve/mode`) are excluded as well,
  because they decide what an agent may call, not what is written (maintainer, 2026-12-02).

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- Moving configuration between loaders changes no digest.

## References and Links

- **Related records**:
  - [S0002: Project Data Tree](../specifications/S0002-project-data-tree.md)
  - [S0013: MCP Server and Agent Tools](../specifications/S0013-mcp-server-and-agent-tools.md)

## Notes

The `serve` key is implemented for 0.1.0a2 as a report-only key next to `linter`: outside the
digest, but floats are refused there as in every other setting (maintainer, 2026-12-03, accepted as
built).
