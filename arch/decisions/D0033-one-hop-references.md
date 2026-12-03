---
title: Expose Only One Hop of References to a Template
id: D0033
uuid: 7eb8745f-07be-43fb-a671-e0031299792c
addresses:
  - R0008
short_title: One-Hop References
description: >-
  A template sees a referenced record's declared context but not that record's own references;
  reaching further is an error.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:8cca835baf05d8d4c0c61d1571e5c9c2f45addd71ea89bd63ded9721ea10d3a3
---

## Context

Under D0032 a reference with `depends="data"` exposes the target's data. Whether the target's own
references are exposed in turn decides how far a change can flow.

## Decision

- A data flow reaches one hop; a target's own references are neither exposed nor digested.
- A template that reaches past one hop fails with a clear error.
- Chains of references are deferred; the documentation says so and the code marks where they tie in.

## Alternatives Considered

- Following references transitively, which rebuilds documents that cannot change (D0032).

## Consequences

- A template that needs a second hop must have its record reference that target directly.

## References and Links

None.

## Notes

None.
