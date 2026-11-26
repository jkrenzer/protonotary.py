---
title: Guard Output With Chancellor's Own Golden Fixtures
id: D0022
addresses:
  - R0016
short_title: Own Golden Fixtures
description: >-
  Synthetic sample records and their committed renders guard chancellor's output between versions.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:c3c6a95ca3fd0e8592fc34cef0c3457b3d534955f07446200900ab4d5c61a4ef
---

## Context

Consuming projects rely on chancellor's version to know when their documents may change. Output that
changes without a version bump breaks that silently.

## Decision

- A synthetic sample project under `tests/fixtures/sample/` covers every built-in kind and template.
- Its renders are committed under `tests/golden/` and compared byte for byte.
- `poe golden` regenerates them deliberately.
- On pull requests, CI fails when a golden file differs from the base branch and the package version
  was not bumped.

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- A CI check against unbumped versions is still to be built.

## References and Links

None.

## Notes

None.
