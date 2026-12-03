---
title: Keep the Runtime Dependencies Small and Free of PyYAML
id: D0011
uuid: 218290d0-ee62-4052-ad18-40154f13fc9d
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
data_hash: c1:sha256:731acef1a682cf5093ed4007172b52bb4883f8b6409fe6f85c559fd404323d56
---

## Context

Once the linter is the consumer's own command, protonotary no longer needs pymarkdown. mdformat
shapes the bytes protonotary writes and must stay.

## Decision

- Runtime dependencies include mdformat, mdformat-gfm, `rfc8785` and pydantic-settings.
- pymarkdownlnt and application-properties leave the runtime dependencies; pymarkdownlnt stays a dev
  dependency.
- YAML is read and written with ruamel.yaml only; protonotary's code never imports PyYAML, even
  where an optional extra pulls it in, and a test checks that.
- `packaging` is a runtime dependency, for the built-in `pep440` version scheme.
- No optional `git` extra ships for now; the maintainer chose on 2026-11-28: "Drop the git extra for
  now".
- The MCP server is built on fastmcp (maintainer, 2026-11-28: "For our mcp we should use fastmcp
  then"), which comes with the `[mcp]` extra, not as a runtime dependency (maintainer, 2026-12-02);
  `serve` imports it and exits 1 with an install hint without it.
- The pydantic-ai toolset comes with the `[pydantic-ai]` extra (maintainer, 2026-12-02); pydantic-ai
  is never imported at module level.
- Both extras are bounded by major version: `fastmcp>=4.2,<5` and `pydantic-ai-slim>=2,<3`.
- The runtime dependency on pydantic is `pydantic>=2.12,<3`, the floor both extras need (maintainer,
  2026-12-02).

## Alternatives Considered

- The `pydantic-settings[yaml]` extra: rejected, because it brings PyYAML.

## Consequences

- Protonotary needs its own pydantic-settings source on ruamel.yaml.
- If mdformat ever moves to an extra, the default formatter becomes `builtin.none`.
- An agent configuration such as `.mcp.json` installs `protonotary[mcp]`.
- CI's test matrix installs all extras, so the server's tests run; the wheel job tests the plain
  install (maintainer, 2026-12-03).

## References and Links

- **Related records**:
  - [D0055: One Result Structure](D0055-one-result-structure.md)
  - [S0013: MCP Server and Agent Tools](../specifications/S0013-mcp-server-and-agent-tools.md)

## Notes

The `[mcp]` and `[mcp-code]` extras and the raised pydantic floor are implemented for 0.1.0a2; the
`[pydantic-ai]` extra arrives with the pydantic-ai toolset, specified for 0.1.0a2 (S0013) and not
implemented yet.
