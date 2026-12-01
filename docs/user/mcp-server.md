# MCP server

```{note}
Planned for `0.1.0a2`. This release, `0.1.0a1`, has no MCP server; use the command line.
```

Protonotary will provide an MCP server named `protonotary-records`, built on
[FastMCP](https://gofastmcp.com/), so that an AI agent can read and maintain records alongside you.
It will be started with `protonotary serve`. The agent's authority is tiered: by default it proposes
changes, which you apply; writing records directly and running external processes, such as the
linter, need higher tiers that you grant.

This page will cover starting the server, registering it with an MCP client, and the authority
tiers, once the server exists.
