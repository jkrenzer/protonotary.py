---
title: Digest the Validated Configuration in Chancellor, Not in the Loader
id: D0020
addresses:
  - R0008
  - R0011
  - R0012
  - R0021
short_title: Config Digest by Chancellor
description: >-
  Configuration loaders return data only; chancellor digests the validated configuration with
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
data_hash: c1:sha256:00e3063b03e78b0bad4dc880aae7d62f9e847acc0b8505fd84ccb93379de1462
---

## Context

If every loader returned a digest of its own configuration, loaders could disagree on the canonical
form, and an omitted default would digest differently from a written one.

## Decision

- `ConfigLoader.load()` returns the raw mapping and its origin, no digest.
- Chancellor digests the validated configuration with defaults filled.
- Layout keys, `include`, `loaders`, `kinds.<kind>.data`, `snapshot`, `lock` and `state`, are
  excluded from the digest.
- The `linter` setting is a report-only key, excluded from the digest as well, because linting
  writes nothing into documents or the lock.

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- Moving configuration between loaders changes no digest.

## References and Links

None.

## Notes

None.
