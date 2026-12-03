# MCP server

`protonotary serve` starts the MCP server `protonotary-records`, built on
[FastMCP](https://gofastmcp.com/), so that an AI agent can read and maintain records alongside you.
The agent's authority is tiered: by default it proposes changes, which you review and apply; writing
the project directly and running external programs, such as a shell linter, need authority you
grant. An agent written with pydantic-ai can use the same tools without the server, through
{doc}`pydantic-ai`.

## Installing

The server comes with the `[mcp]` extra:

```bash
pip install "protonotary[mcp]"
```

Without it, `protonotary serve` exits 1 and names the extra; the other commands never need it. The
experimental `code` mode needs the `[mcp-code]` extra as well (see {ref}`disclosure-modes`).

## Starting the server

```bash
protonotary serve [--tier read|propose|apply|admin] [--allow-exec] [--tools NAME,...] [--mode tools|search|code]
```

The server speaks MCP over stdio only: stdout is the protocol channel, and logs and warnings go to
stderr. It runs until the client closes the connection. The global options apply as for every
command: `--data`, `--root`, `--root-discovery` and `--set` say which project the server serves.
`--json-output` and `--json-input` are refused (exit 1).

Every tool call loads the project again: data, configuration and lock. A change you make to the data
or the configuration while the server runs applies to the next call. If the project does not load
when the server starts, it still starts, with a warning; calls that need the project fail until it
loads, and the `doctor` tool says why.

## Registering the server with a client

An MCP client starts the server itself. In a project's `.mcp.json` (Claude Code, and clients that
read the same format):

```json
{
  "mcpServers": {
    "protonotary-records": {
      "command": "protonotary",
      "args": ["serve", "--tier", "propose"]
    }
  }
}
```

The client's configuration is where you normally set the tier: it belongs to you, not to the
repository you open. Clients that cannot pass arguments can set the environment variables
`PROTONOTARY_SERVE_TIER` and `PROTONOTARY_SERVE_MODE` instead. When protonotary is installed in a
project's virtual environment rather than on the `PATH`, start it through that environment, for
example `"command": "poetry", "args": ["run", "protonotary", "serve"]`.

(authority-tiers)=

## Authority tiers

Four tiers, each admitting what the one before it does:

- `read`: the agent reads the project, with the read tools below.
- `propose`, the default: it also stages proposals in the state tree, with `propose_build`,
  `propose_record` and `propose_delete_record`.
- `apply`: it also writes the project, with `apply_proposal`, `build` and `recover`.
- `admin`: it also removes what cannot be restored, with `discard_proposal`.

How the tier is chosen and enforced:

- The tier comes from `--tier`, else from `PROTONOTARY_SERVE_TIER`, else it is `propose`.
- A tool above the tier is not offered: the client never sees it. If a call reaches protonotary
  anyway, it is refused with the error `not_permitted`, which names the `serve` option that would
  allow it.
- `--allow-exec` lets tools run a configured linter that executes a program (`builtin.shell`,
  `builtin.python`), in any tier. Without it, the render tools return their document with `lint.ran`
  false and `skipped_reason` "execution not allowed", and `lint_record_markdown` is refused with
  `not_permitted`.
- `--tools NAME,...` offers only the named tools, within the tier. An unknown name is a usage error
  (exit 1); a name above the tier is not offered, with a note on stderr.
- The project's configuration can only lower what you grant, never raise it, so opening an untrusted
  repository grants its agent no more authority: `config/protonotary/serve/max_tier` lowers the tier
  to at most the given one, and `serve/allow_exec: false` turns `--allow-exec` off. Both apply again
  on every call.
- `recover --break-lock` has no tool: breaking a write lock whose process may still run needs a
  human.

Tiers do not gate project code. Loading the project imports its local providers, model overrides,
loaders and data model in every tier (see {ref}`project-code-runs`): serving a project trusts its
code as much as running protonotary on it.

(disclosure-modes)=

## Disclosure modes

`--mode`, else `PROTONOTARY_SERVE_MODE`, else `config/protonotary/serve/mode`, selects how the tools
are disclosed to the client:

- `tools` (default): every tool of the tier is listed.
- `search`: the client lists only `search_tools` and `call_tool`; the agent searches the tools and
  calls them by name. This saves context when a client would otherwise load every tool's schema.
- `code`, experimental: the client lists `search`, `get_schema` and `execute`; `execute` runs Python
  the agent writes in a sandbox, where it can call the tools, at most 50 calls per `execute`. It
  needs the `[mcp-code]` extra (`pip install "protonotary[mcp-code]"`), and it cannot be combined
  with `--allow-exec` until the sandbox has been reviewed; both are usage errors at start (exit 1).

The tier and `--tools` apply before the mode: a tool outside them is neither listed, nor found by a
search, nor callable from `call_tool` or `execute`. In `search` and `code`, such a tool looks absent
("Unknown tool") rather than refused with `not_permitted`.

## Tools

Arguments carry the names of the command line's arguments ({doc}`cli`).

- Read tools, in every tier:
  - `list_record_kinds()`: every registered kind, provider kinds included, with the name to pass as
    `kind`, its aliases, its provider and `render_tool`, the tool that renders it.
  - `get_record_schema(kind)`: the JSON Schema of a kind or alias, with field descriptions.
  - `render_decision(record)`, `render_requirement(record)`, `render_specification(record)`:
    validate and render one record of a built-in kind; the input schema of `record` is the kind's
    model, so the field descriptions are in the tool's schema.
  - `render_decision_core(record)`, `render_requirement_core(record)`,
    `render_specification_core(record)`: render a core document; its `records` index is generated
    from the project's records and must not be given.
  - `render_record(kind, record)`: render a record of any registered kind, provider kinds included.
  - `lint_record_markdown(markdown, path=None)`: lint Markdown text with the configured linter, in a
    temporary copy beside `path` (relative to the project root), or in the state tree without it.
  - `list_records(kind=None)`: the project's records and core documents, with kind, part, ID,
    `uuid`, title and document path.
  - `get_record(id)`: one record by ID (bare or absolute) or `uuid`, with its document rendered as a
    build would write it.
  - `check_project(strict=False)`: what a build would change, as `build --check`.
  - `doctor()`: as `protonotary doctor`; it works when the project does not load.
  - `explain(id)`: the digest parts of a record's documents that moved since the lock.
  - `list_proposals()`, `show_proposal(id)`: the pending proposals; one proposal with a unified diff
    per file.
- Staging tools, from tier `propose`: `propose_build()`, `propose_record(kind, record)` and
  `propose_delete_record(id)`, as `propose`, `propose KIND INPUT` and `propose --delete ID`.
- Writing tools, from tier `apply`: `apply_proposal(id=None, check=False)`,
  `build(check=False, strict=False)` and `recover(check=False)`, as `apply`, `build` and `recover`.
- From tier `admin`: `discard_proposal(id, check=False)`, as `proposals --discard`.

The render tools render in memory and write nothing; they run the configured linter only when
execution is allowed, and report "no linter set" when none is configured. Tool annotations follow
each tool's effect: read tools are read-only and idempotent, `discard_proposal` is destructive.
Clients treat annotations as hints only; the tiers are what protects the project.

## Results and errors

Every tool returns its result as structured content, the same result model as the `result` of the
command line's JSON envelope ({ref}`structured-mode`; `protonotary schema output` prints the schema
of every result). A finding such as drift (`check_project`) or lint problems is a result, not an
error; the exit code it ends with and the messages the command line prints on stderr travel in the
result's `_meta.protonotary`, as `{exit, name, messages}`.

A failing call returns an MCP error result (`isError` true) whose structured content is the error
object of the envelope, `{exit, name, message, details}`. `name` is the exit code's name in lower
case, such as `input` (exit 2) for invalid record data or `blocked` (exit 7) for a held write lock
or an interrupted write, or `not_permitted` (exit 1) for a call outside the server's authority.

## Instructions for agents

The server sends instructions with its handshake. They ask the agent to find records with the read
tools, to check a draft with a render tool, to propose instead of writing files, to review a
proposal with `show_proposal`, and to keep `addresses` and `addressed_by` reciprocal.
