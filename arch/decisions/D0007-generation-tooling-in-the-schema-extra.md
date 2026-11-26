---
title: Ship Model Generation as a Plugin of the schema Extra With Hooks
id: D0007
addresses:
  - R0017
short_title: Generation Tooling in the schema Extra
description: >-
  Model generation is chancellor's own plugin module inside the `[schema]` extra, with its settings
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
data_hash: c1:sha256:c3459e10ab3353ad36c705f591a3e6022c7ed8f3408e0434100d189b1f9d5ed0
---

## Context

Every consumer generating models would otherwise repeat the same generator settings in its own CI
scripts, and drift between them changes fingerprints.

## Decision

- `chancellor model generate` lives in a plugin module inside the `[schema]` extra and owns the
  generator settings.
- Every setting is documented in one table with its upstream CLI flag; `disable_timestamp` comes
  first.
- Chancellor ships `.pre-commit-hooks.yaml` entries for generation and for the check forms of
  `build` and `lint`; they take staged files.

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- The `[schema]` extra pulls in datamodel-code-generator, and with it PyYAML transitively (D0011).

## References and Links

None.

## Notes

Not built yet.
