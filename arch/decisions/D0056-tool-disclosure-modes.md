---
title: Let the User Select How the MCP Server Discloses Its Tools
id: D0056
uuid: 953877d1-8e99-49a1-8730-ef5c05bb87b0
addresses:
  - R0002
short_title: Tool Disclosure Modes
description: >-
  `serve --mode tools|search|code` lists every tool of the tier, offers fastmcp's tool search, or
  offers fastmcp's experimental code mode; the default is `tools`.
tags: []
author: jkrenzer
date: '2026-12-02'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-12-02'
    description: Initial record.
data_hash: c1:sha256:8745a4c528ea4c2f08515ed939ad9065611cb6f34afc4313c8a6fa6a0cdc5b11
---

## Context

The maintainer decided on 2026-12-02 that "FastMCP code mode (tool search for progressive
disclosure) shall be selectable", with the details left to research. fastmcp offers two server-side
transforms for this: tool search (`search_tools` and `call_tool`, stable since fastmcp 3.1) and
`CodeMode` (`search`, `get_schema` and `execute`, which runs model-written Python in the
`pydantic-monty` sandbox; experimental, under `fastmcp.experimental`). In a prototype, tools hidden
by a tier filter applied before the transform were neither found nor callable in either mode.
pydantic-ai has no counterpart of code mode. The maintainer accepted the recommended design on
2026-12-02.

## Decision

- `serve --mode tools|search|code` selects how tools are disclosed; the configuration key
  `config/protonotary/serve/mode` and the environment variable `PROTONOTARY_SERVE_MODE` set it as
  well; the default `tools` lists every tool of the tier.
- `search` adds fastmcp's stable search transform: the client lists `search_tools` and `call_tool`.
- `code` adds fastmcp's experimental `CodeMode`; `--help` and the documentation call it
  experimental.
- `--mode code` together with `--allow-exec` is refused as a usage error, exit 1, until the sandbox
  has been reviewed (maintainer, 2026-12-02).
- One `execute` makes at most 50 tool calls, fastmcp's default (maintainer, 2026-12-02).
- The tier filter and `--tools` are applied before the transform, and the operation layer's tier
  check stays, so a tool outside the tier is neither found nor callable in any mode.
- `code` needs its own extra, `[mcp-code]`, which adds fastmcp's `code-mode` extra and the
  `pydantic-monty` sandbox (`>=1.1,<2`); without it `serve --mode code` exits 1 at start, naming the
  extra.
- The pydantic-ai toolset offers no modes.

## Alternatives Considered

- Code mode inside the `[mcp]` extra: not proposed, because every MCP user would install the
  sandbox.
- Deferred tool loading on the pydantic-ai toolset as a search mode: not proposed for 0.1.0a2.

## Consequences

- In `search` and `code` a tool outside the tier looks absent ("Unknown tool") instead of being
  refused with `not_permitted`.
- fastmcp's experimental API may move between minor releases; the tool contract test runs once per
  mode.
- Model-written code can chain several tool calls in one `execute`.

## References and Links

- **Specification**:
  - [S0013: MCP Server and Agent Tools](../specifications/S0013-mcp-server-and-agent-tools.md)
- **Related decisions**:
  - [D0011: Runtime Dependencies](D0011-runtime-dependencies.md)
  - [D0054: Authority Tiers](D0054-authority-tiers.md)
- **fastmcp**:
  - [Code mode](https://gofastmcp.com/servers/transforms/code-mode)
  - [Tool search](https://gofastmcp.com/servers/transforms/tool-search)

## Notes

Implemented for 0.1.0a2 (S0013); the pydantic-ai toolset, also built for 0.1.0a2, offers no modes.
