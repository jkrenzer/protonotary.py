---
title: Serve Command Line, JSON Mode and Agent Tools From One Operation Layer
id: D0055
uuid: 7ed0ad98-c11e-4886-a656-599fa6b890ba
addresses:
  - R0002
short_title: One Result Structure
description: >-
  Every operation is one function that returns a result model; the command line, the JSON mode, the
  MCP server and the pydantic-ai toolset only print, serialise or return that result and translate
  its errors.
tags: []
author: jkrenzer
date: '2026-12-02'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-12-02'
    description: Initial record.
data_hash: c1:sha256:aa355b19d8252b07d44830aad1cc59290b2b94536a85a117f7cd597b78f93d87
---

## Context

0.1.0a2 brings four ways to call an operation: the command line, its structured mode (D0048), the
MCP server and a pydantic-ai toolset. Built separately, they would drift apart in names, fields and
errors. The agent tools of protonotary's predecessor returned `lint_findings`, a list shaped after
pymarkdown, while protonotary's linters report text (D0008). The maintainer chose on 2026-12-02 one
core serving both agent surfaces and accepted the recommended result structure.

## Decision

- Each operation is a plain function over the loaded project that returns a pydantic result model;
  it never prints and never exits, and it raises protonotary's errors, which carry an exit code.
- The command line, `--json-output`, the MCP server and the pydantic-ai toolset are front ends over
  the same functions; a front end only formats results and translates errors into its framework's
  error result.
- The result models are public in `protonotary.results` and provisional until 0.1.0.
- The same result is printed as text by the command line, is the `result` of the JSON envelope and
  is the structured content of an MCP tool result.
- A lint result is `{ran, linter, problems, returncode, output, skipped_reason}`; it replaces
  `lint_findings`, because linters report text, not structured findings.
- An error is `{exit, name, message, details}`, the same object in the JSON envelope and in an MCP
  error result; `name` is the name of the exit code in lower case.
- `protonotary schema output` prints the JSON Schema of the envelope and of every result.
- The MCP server, on fastmcp, is the default agent surface; behind the `[pydantic-ai]` extra the
  same functions are registered on a pydantic-ai `FunctionToolset`. pydantic-ai users may instead
  consume the server in-process through `MCPToolset`.

## Alternatives Considered

- Keeping `lint_findings` as a list with one text entry, or parsing findings per linter: not chosen.
- fastmcp only, with `MCPToolset` documented as the pydantic-ai route: not chosen by the maintainer.
- The pydantic-ai toolset deferred to 0.1.0a3: not chosen by the maintainer.
- The envelope documented in prose only: not chosen, because agents and scripts validate against a
  schema.

## Consequences

- A script and an agent get the same fields for the same call.
- A contract test compares tool names, input schemas and tier filtering of both agent surfaces.
- Two fast-moving libraries are pinned to their major version (D0011).

## References and Links

- **Specifications**:
  - [S0013: MCP Server and Agent Tools](../specifications/S0013-mcp-server-and-agent-tools.md)
  - [S0014: Structured CLI Mode](../specifications/S0014-structured-cli-mode.md)
- **Related decisions**:
  - [D0008: Formatter and Linter by Type](D0008-formatter-and-linter-by-type.md)
  - [D0011: Runtime Dependencies](D0011-runtime-dependencies.md)
  - [D0048: Stdout for Results Only](D0048-stdout-for-results-only.md)
  - [D0054: Authority Tiers](D0054-authority-tiers.md)

## Notes

The operation layer, the result models in `protonotary.results`, the JSON envelope, `schema output`,
the MCP server and the pydantic-ai toolset are implemented for 0.1.0a2 (S0013, S0014). The server
and the toolset share the operation layer's error object and call outcome (maintainer, 2026-12-03,
accepted as built).
