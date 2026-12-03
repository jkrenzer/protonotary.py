---
title: Guard Output With Protonotary's Own Golden Fixtures
id: D0022
uuid: 82a387a9-bb4a-4fbc-8ce9-9051c9f6de37
addresses:
  - R0016
short_title: Own Golden Fixtures
description: >-
  Synthetic sample records and their committed renders guard protonotary's output between versions.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:860b1c825370cde047fb3422f4c67821c9ea4450b635fc6760ef426fc99fd996
---

## Context

Consuming projects rely on protonotary's version to know when their documents may change. Output
that changes without a version bump breaks that silently.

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

The CI guard of the fourth decision is not built in 0.1.0a1, which has no earlier release to compare
with; the maintainer slotted it for 0.1.0a2 on 2026-11-28 and moved it to 0.1.0a3 on 2026-12-02.
