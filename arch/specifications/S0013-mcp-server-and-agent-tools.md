---
title: 'MCP Server and Agent Tools: Tools, Tiers, Results and Errors'
id: S0013
uuid: 2ce89491-8255-4cb5-b8a4-783c854dd249
addresses:
  - R0002
  - R0018
short_title: MCP Server and Agent Tools
description: >-
  The `serve` command, the agent tools it offers per authority tier with their arguments, results
  and errors, and the pydantic-ai toolset built from the same operations.
tags: []
author: jkrenzer
date: '2026-12-02'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-12-02'
    description: Initial record.
data_hash: c1:sha256:b39b8263a59525df83cbde1224841e44b3eccc7e548d32eed2fac7e7f4a5f58b
---

## Context

R0002 keeps the nine agent tools under their names and arguments and asks for one tool that renders
any kind. D0054 gates the tools by authority tier and D0055 gives every surface one result
structure.

## Subject

- The MCP server started by `protonotary serve`, its tools, tiers, results and errors, and the
  pydantic-ai toolset.
- Excluded: the command line (S0011) and the structured CLI mode (S0014).

## Terms

- Operation: a function of protonotary's operation layer, the one implementation behind a command
  and its tools (D0055).
- Tier: the authority a server instance grants, `read`, `propose`, `apply` or `admin` (D0054).
- Descriptor table: the table in code that declares every operation's properties (D0047).

## Specification

### Descriptor table

- One row per operation with `name`; `effect` (`read`, `stage`, `write` or `destructive`);
  `executes` (`never`, or `linter` when the configured linter is `builtin.shell` or
  `builtin.python`); `stability` (`stable`, or `provisional` when it may change before 0.1.0);
  `cli`, the command line or none; `tools`, the MCP tool names it backs; and `result`, its result
  model.
- Tests check that every `write` or `destructive` command takes `--check` (D0040), that the
  hand-written command line matches the `cli` column, and that the tools served per tier match the
  `tools` column.

### Server

- `protonotary serve [--tier read|propose|apply|admin] [--allow-exec] [--tools NAME,...] [--mode tools|search|code]`
  starts an MCP server on fastmcp over stdio (D0011, D0054, D0056).
- fastmcp is imported only inside `serve`; without the `[mcp]` extra, `serve` exits 1 naming
  `protonotary[mcp]`.
- stdout is the protocol channel; logs go to stderr (D0048).
- Data, configuration and lock are loaded again for every call; the pipeline object belongs to the
  server, and there are no module globals (S0012).
- The server instructions tell an agent to propose instead of writing files, to review a change with
  `show_proposal`, and to keep `addresses` and `addressed_by` reciprocal.
- Tool annotations follow the descriptor: `readOnlyHint` and `idempotentHint` for `read`,
  `destructiveHint` for `destructive`; they are advisory only.
- The `serve` settings below `config/protonotary/serve` (`max_tier`, `allow_exec`, `mode`) stay out
  of the configuration digest, like `linter` (D0020).

### Tiers

- `read` offers the `read` tools; `propose` adds the `stage` tools; `apply` adds the `write` tools;
  `admin` adds `discard_proposal`. The default is `propose`.
- Without `--allow-exec` no call runs the configured `builtin.shell` or `builtin.python` linter, in
  any tier; `LintContext.allow_execution` follows `--allow-exec` on every MCP call and is always
  true on the command line.
- A tool outside the tier, or outside `--tools`, is not registered; a call that reaches the
  operation layer outside the tier or execution switch is refused with `not_permitted`, naming the
  `serve` option that would admit it.
- Without `--tier`, `PROTONOTARY_SERVE_TIER` sets the tier.
- `config/protonotary/serve/max_tier` lowers the tier to at most the given one, and
  `config/protonotary/serve/allow_exec: false` turns execution off; neither can raise what the
  option or the environment granted.
- `recover --break-lock` has no tool.

### Disclosure modes

- `--mode`, else `PROTONOTARY_SERVE_MODE`, else `config/protonotary/serve/mode` selects how tools
  are disclosed; the default `tools` lists every tool of the tier (D0056).
- `search` adds fastmcp's stable search transform: the client lists `search_tools` and `call_tool`.
- `code` adds fastmcp's experimental `CodeMode` (`search`, `get_schema`, `execute`); `--help` and
  the documentation call it experimental.
- `code` needs the `[mcp-code]` extra (fastmcp's `code-mode` extra and `pydantic-monty>=1.1,<2`);
  without it `serve --mode code` exits 1 at start, naming the extra.
- `--mode code` together with `--allow-exec`, from any source, exits 1 as a usage error until the
  sandbox has been reviewed.
- One `execute` makes at most 50 tool calls.
- The tier filter and `--tools` are applied before the transform, and the operation layer's tier
  check stays; a tool outside the tier is neither found nor callable in any mode, and looks absent
  ("Unknown tool") rather than refused with `not_permitted`.
- The pydantic-ai toolset offers no modes.

### Tools kept from the predecessor

Names and arguments kept (R0002); all `read`.

- `list_record_kinds()`: every registered kind, provider kinds included, each with `render_tool`,
  its legacy render tool for the six built-in kinds, else `render_record`.
- `get_record_schema(kind)`: the JSON Schema of a kind, as `schema <kind>`; `kind` accepts every
  kind name and alias of S0007 and provider kinds.
- `render_decision(record)`, `render_requirement(record)`, `render_specification(record)`: render
  one record as `render adr -`, `render arr -` and `render asr -` do; each tool's input schema is
  the kind model's JSON Schema.
- `render_decision_core(record)`, `render_requirement_core(record)`,
  `render_specification_core(record)`: render a core document; its `records` index is generated from
  the project's records, as `build` does, and giving it as input is an error (S0007).
- `lint_record_markdown(markdown, path=None)`: lints Markdown text with the configured linter; with
  `path`, the temporary copy is placed beside that path (D0008), without it in the state tree.

### Tools added in 0.1.0a2

- `render_record(kind, record)` (`read`): renders a record of any registered kind, provider kinds
  included; the six built-in render tools are this tool with `kind` fixed.
- `list_records`, `get_record`, `check_project` (as `build --check`), `doctor`, `explain`,
  `list_proposals`, `show_proposal` (`read`).
- `propose_build`, `propose_record`, `propose_delete_record` (`stage`), as `propose`,
  `propose <kind> <INPUT>` and `propose --delete <id>` (S0011).
- `apply_proposal`, `build`, `recover` without breaking the lock (`write`).
- `discard_proposal` (`destructive`).
- Their arguments carry the names of the command-line arguments (S0011).

### Linting in tools

- The render tools lint their result only when execution is admitted; otherwise they return the
  document with `lint.ran` false and `skipped_reason` "execution not allowed", and succeed.
- `lint_record_markdown` with a linter that executes and without `--allow-exec` returns the error
  `not_permitted`.

### Results

- Every tool returns its operation's result model as structured content (D0055).
- `RenderedRecord` (render tools, `render_record`, `get_record`): `kind`, `id`, `path` (from
  `output_path_for`, relative to the project root, POSIX; nothing is written), `markdown`,
  `data_hash`, `exists` (a file is at `path`), `differs` (its bytes differ from `markdown`) and
  `lint`.
- Every result that names a record carries its `uuid` next to `id`: `RenderedRecord` and the records
  of `get_record` and `list_records` (D0058).
- `lint`: `{ran, linter, problems, returncode, output, skipped_reason}`; `skipped_reason` is "no
  linter set" or "execution not allowed" when `ran` is false.
- `ProposalSummary`: `id`, `created`, `source` (`cli` or `mcp:<tool>`), `command`, `summary`,
  `stale`, and `operations`, each `{op, path, base, after}`; `list_proposals` returns a list of them
  as `proposals`, and `show_proposal` adds `diffs`, each `{path, diff}` with a unified diff, null
  for a file that is not UTF-8 text.
- `ProposeReport` (`propose_build`, `propose_record`, `propose_delete_record`): `proposal`, the
  `ProposalSummary` staged, or null when nothing changes and no proposal is staged.
- `BuildReport` (`build`, `check_project`, `apply_proposal`): `documents`, each `{status, path}`
  with the statuses of D0049, `lock` `{status, path}`, `degradations` and `transaction`, its ID or
  null.

### Errors

- A failing call returns an MCP error result (`isError` true) whose structured content is
  `{exit, name, message, details}`, the error object of S0014; `name` is the exit code's name in
  lower case, such as `blocked`.
- A tier or execution refusal is `not_permitted` with `exit` 1 (D0054).
- A held write lock is `blocked`, naming the holder (S0012).

### pydantic-ai toolset

- Behind the `[pydantic-ai]` extra, a factory returns a pydantic-ai `FunctionToolset` with the same
  tool names, arguments, descriptions and result models as the MCP server, filtered by the same
  `tier`, `allow_exec` and `tools` arguments.
- pydantic-ai is never imported at module level; without the extra the factory raises an error
  naming `protonotary[pydantic-ai]`.
- Errors of the operation layer become pydantic-ai tool failures; they do not abort the agent run.

## Conformance

- Tests with fastmcp's in-memory client per tier list the tools and assert that a call outside the
  tier or without `--allow-exec` is refused.
- A contract test compares the tool names, input schemas and tier filtering of the MCP server and
  the pydantic-ai toolset; it is skipped without the extra.
- The descriptor table tests of the first section.
- The tier tests and the tool contract test run once per mode; denied tools are absent from `search`
  and `get_schema` and fail in `execute`.

## References and Links

- **Governing decisions**:
  - [D0054: Authority Tiers](../decisions/D0054-authority-tiers.md)
  - [D0055: One Result Structure](../decisions/D0055-one-result-structure.md)
  - [D0047: Operation Effect Classes](../decisions/D0047-operation-effect-classes.md)
  - [D0011: Runtime Dependencies](../decisions/D0011-runtime-dependencies.md)
  - [D0008: Formatter and Linter by Type](../decisions/D0008-formatter-and-linter-by-type.md)
  - [D0056: Tool Disclosure Modes](../decisions/D0056-tool-disclosure-modes.md)
  - [D0020: Config Digest by Protonotary](../decisions/D0020-config-digest-by-protonotary.md)
  - [D0058: Record UUID Details](../decisions/D0058-record-uuid-details.md)
- **Related specifications**:
  - [S0005: Exit Codes](S0005-exit-codes.md)
  - [S0007: Built-in Record Kinds](S0007-built-in-record-kinds.md)
  - [S0011: Commands and Options](S0011-commands-and-options.md)
  - [S0012: Write Pipeline](S0012-write-pipeline.md)
  - [S0014: Structured CLI Mode](S0014-structured-cli-mode.md)

## Notes

The descriptor table and the `uuid` of `RenderedRecord` are implemented for 0.1.0a2; the server,
tiers, disclosure modes, tools and their results are specified for 0.1.0a2 and not implemented yet.
