---
title: Gate Agent Tools by Authority Tier and a Separate Execution Switch
id: D0054
uuid: 9d5aabee-1fc8-461e-bd88-62fcdd9e2699
addresses:
  - R0002
  - R0018
short_title: Authority Tiers
description: >-
  The MCP server offers its tools by four authority tiers over the effect classes of D0047,
  `propose` by default; running a configured linter needs the separate switch `--allow-exec`, and a
  project file can only lower either.
tags: []
author: jkrenzer
date: '2026-12-02'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-12-02'
    description: Initial record.
data_hash: c1:sha256:2b1113d7b8e60c9337131c096b8716adff581a431098bdddf87f1a8e11c02116
---

## Context

D0047 classifies every operation by its effect and says that MCP authority tiers gate writes and
external processes; D0023 makes `propose` the default tier. R0002 lets the user decide which agent
tools an agent gets, and R0018 lets an agent run external programs only with the user's permission.
The maintainer accepted the recommended tier design for 0.1.0a2 on 2026-12-02.

## Decision

- Four tiers admit effect classes of D0047: `read` admits `read`; `propose` admits `read` and
  `stage`; `apply` admits `read`, `stage` and `write`; `admin` admits all four, `destructive`
  included.
- The default tier is `propose` (D0023).
- An operation that `executes`, by running the configured `builtin.shell` or `builtin.python`
  linter, is admitted only with the switch `--allow-exec`; the switch is orthogonal to the tier, and
  without it such a call is refused in every tier.
- `admin` admits discarding a proposal; `recover --break-lock` is never offered to an agent, because
  breaking a live lock needs a human.
- A tool above the tier is not registered, so the client never sees it; the shared operation layer
  checks tier and execution again on every call, for the MCP server and the pydantic-ai toolset
  alike, and refuses with the error `not_permitted`.
- `not_permitted` exists only in agent tool results, with exit value 1; the command line has no
  tiers, so there is no new exit code.
- An allow-list, `--tools NAME,...`, narrows the tools further within the tier.
- The tier comes from the `serve` option, else from the environment variable
  `PROTONOTARY_SERVE_TIER`; project configuration may only lower the tier and turn execution off,
  never raise either, because opening an untrusted repository must not grant its agent more
  authority.
- The server speaks stdio only in 0.1.0a2.

## Alternatives Considered

- An `execute` tier above `apply`, or execution only in `apply` and `admin`: not chosen, because a
  review agent may lint without being able to write.
- No destructive tool over MCP at all, or `apply` admitting destructive tools: not chosen.
- Tier set only by the option, or freely by project configuration: not chosen; a repository file
  must not raise authority.
- A new exit code 8 for a tier refusal: not chosen, because the command line never refuses by tier.
- Streamable HTTP on 127.0.0.1 in 0.1.0a2: not chosen, because an unauthenticated local port lets
  any local process use the tier.
- fastmcp's authorization checks as the tier mechanism: rejected, because they do not run over
  stdio.

## Consequences

- A review agent can lint documents in tier `read` with `--allow-exec` and still cannot change a
  file.
- Tiers do not gate project code (D0047): serving a project trusts its code as much as running
  protonotary on it.
- The user's client configuration, such as `.mcp.json`, is where the tier is normally set.

## References and Links

- **Specification**:
  - [S0013: MCP Server and Agent Tools](../specifications/S0013-mcp-server-and-agent-tools.md)
- **Related decisions**:
  - [D0008: Formatter and Linter by Type](D0008-formatter-and-linter-by-type.md)
  - [D0023: One Write Path](D0023-one-write-path.md)
  - [D0047: Operation Effect Classes](D0047-operation-effect-classes.md)
  - [D0055: One Result Structure](D0055-one-result-structure.md)

## Notes

Implemented for 0.1.0a2 in the MCP server and the pydantic-ai toolset (S0013). The toolset takes its
tier and execution switch from the calling program, not from the environment, and the project's
settings only lower them (maintainer, 2026-12-03, accepted as built).
