# pydantic-ai toolset

An agent built with [pydantic-ai](https://ai.pydantic.dev/) can use protonotary's agent tools
directly, in the same process, without the MCP server. `protonotary.agents.toolset()` returns a
pydantic-ai `FunctionToolset` with the tools of {doc}`mcp-server`: the same names, arguments,
descriptions and results, gated by the same authority tiers.

## Installing

The toolset comes with the `[pydantic-ai]` extra:

```bash
pip install "protonotary[pydantic-ai]"
```

It needs pydantic-ai 2 (`pydantic-ai-slim>=2,<3`); the model providers you use come with their own
pydantic-ai extras. Without the extra, `toolset()` raises a `ConfigError` that names it; importing
`protonotary.agents` never needs it.

## Using the toolset

```python
from pydantic_ai import Agent

from protonotary.agents import toolset

records = toolset("path/to/project", tier="propose")
agent = Agent("anthropic:<model>", toolsets=[records])  # any model pydantic-ai supports
result = agent.run_sync("Draft a decision record for the new cache and propose it.")
print(result.output)
```

`toolset()` takes these arguments:

- `root`: the project root, as `--root` does; without it, the project is found from the working
  directory. `data` names the data file, as `--data` does.
- `tier`: `read`, `propose` (the default), `apply` or `admin`, as `serve --tier`
  ({ref}`authority-tiers`). The environment variable `PROTONOTARY_SERVE_TIER` does not apply: the
  program that builds the agent decides.
- `allow_exec`: lets the tools run a configured linter that executes a program, as
  `serve --allow-exec`; off by default.
- `tools`: offers only the named tools, within the tier, as `serve --tools`; a list of names or one
  comma-separated string.

The tiers work as on the MCP server: a tool above the tier is not in the toolset, every call checks
the tier and the execution switch again, and the project's configuration can only lower what you
grant (`config/protonotary/serve/max_tier`, `serve/allow_exec`). Such a lowering is logged as a
warning on the `protonotary.agents` logger. An unknown tier or tool name raises `ConfigError`.

The toolset carries the server's instructions for the agent, and every call loads the project again,
as on the server. If the project does not load when you build the toolset, you still get it, with a
warning in the log: calls that need the project fail until it loads, and the `doctor` tool says why.

The toolset offers no disclosure modes ({ref}`disclosure-modes`); pydantic-ai's own toolset
wrappers, such as `.filtered()`, `.prefixed()` or `.approval_required()`, apply as for any toolset.
To ask a human before a tool writes the project, wrap the toolset with `.approval_required()`.

## Results and errors

A successful call returns the tool's result model, the same as the MCP server's structured content.
The tool return part's `metadata["protonotary"]` holds `{exit, name, messages}`: a finding such as
drift (`check_project`) or lint problems is a result, not an error, and its exit code travels there.

A call that protonotary refuses is a pydantic-ai tool failure (`ToolFailed`): the agent sees the
error object `{exit, name, message, details}` as JSON, for example with `name` `input` for invalid
record data or `not_permitted` for a call outside the granted authority, and the run goes on.
Invalid arguments are such a failure as well, with `name` `config`. An unexpected exception, a
defect in protonotary, ends the run as it would for any tool.

The staging, writing and destructive tools are sequential: when a model asks for several tool calls
at once, pydantic-ai runs these alone, so two calls do not compete for the project's write lock. A
staging tool records its proposals with the source `pydantic-ai:<tool>`.

## Through the MCP server instead

pydantic-ai can also use the MCP server, in-process or as a subprocess, through its `MCPToolset`.
That needs the `[mcp]` extra and offers the disclosure modes, but each call passes through an MCP
session. The native toolset is the shorter path for an agent written in Python.
