---
title: Ship Model Generation as a Plugin of the schema Extra With Hooks
id: D0007
addresses:
  - R0017
short_title: Generation Tooling in the schema Extra
description: >-
  Model generation is protonotary's own plugin module inside the `[schema]` extra, with its settings
  documented flag by flag and pre-commit hooks for it and the check commands.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:bec6f256d60c8e82d479ca5ce5d4a43c6ec93a6c7d62ca653a815d2b55023131
---

## Context

Every consumer generating models would otherwise repeat the same generator settings in its own CI
scripts, and drift between them changes fingerprints.

## Decision

- `protonotary model generate` lives in a plugin module inside the `[schema]` extra and owns the
  generator settings.
- Every setting is documented in one table with its upstream CLI flag; `disable_timestamp` comes
  first.
- Protonotary ships `.pre-commit-hooks.yaml` entries for generation and for the check forms of
  `build` and `lint`; they take staged files.

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- The `[schema]` extra pulls in datamodel-code-generator, and with it PyYAML transitively (D0011).

## References and Links

None.

## Notes

Not built yet.
