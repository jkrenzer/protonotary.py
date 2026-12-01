---
title: Keep the Runtime Dependencies Small and Free of PyYAML
id: D0011
addresses:
  - R0018
  - R0021
short_title: Runtime Dependencies
description: >-
  mdformat and `rfc8785` are required, pymarkdownlnt and application-properties are dropped, and
  YAML is read and written with ruamel.yaml only.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:1bc9b0732bc37a2055f750849b02aac8398b0d6c42c183cadc2d6f591e84023b
---

## Context

Once the linter is the consumer's own command, chancellor no longer needs pymarkdown. mdformat
shapes the bytes chancellor writes and must stay.

## Decision

- Runtime dependencies include mdformat, mdformat-gfm, `rfc8785` and pydantic-settings.
- pymarkdownlnt and application-properties leave the runtime dependencies; pymarkdownlnt stays a dev
  dependency.
- YAML is read and written with ruamel.yaml only; chancellor's code never imports PyYAML, even where
  an optional extra pulls it in, and a test checks that.
- `packaging` is a runtime dependency, for the built-in `pep440` version scheme.
- No optional `git` extra ships for now; the maintainer chose on 2026-11-28: "Drop the git extra for
  now".
- The MCP server is built on fastmcp (maintainer, 2026-11-28: "For our mcp we should use fastmcp
  then"); its dependency arrives with the server, planned for 0.1.0a2, and until then no MCP package
  is a runtime dependency.

## Alternatives Considered

- The `pydantic-settings[yaml]` extra: rejected, because it brings PyYAML.

## Consequences

- Chancellor needs its own pydantic-settings source on ruamel.yaml.
- If mdformat ever moves to an extra, the default formatter becomes `builtin.none`.

## References and Links

None.

## Notes

None.
