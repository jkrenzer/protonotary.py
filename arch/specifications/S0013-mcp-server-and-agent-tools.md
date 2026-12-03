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
data_hash: c1:sha256:b3f450d679453fb148506655933b8c99a90606a51b3dfe3b6a0f4c1f64971ad8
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
  model or none.
- `serve` has a row of its own: effect `read`, because the row backs no tool and every tool the
  server offers is gated by its own row; executes `never`; `provisional`; no tools; no result,
  because `serve` speaks MCP (D0047; maintainer, 2026-12-03, accepted as built).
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
- A project that does not load at start does not stop the server: it starts with a warning on
  stderr, so that the `doctor` tool can report why; the tools are registered by the granted tier,
  every call fails until the project loads, and the configuration limits apply on every call once it
  does. The legacy render tools then advertise a plain-object `record` schema (maintainer,
  2026-12-03, accepted as built).
- The server instructions tell an agent to propose instead of writing files, to review a change with
  `show_proposal`, and to keep `addresses` and `addressed_by` reciprocal.
- Tool annotations follow the descriptor: `readOnlyHint` and `idempotentHint` for `read`;
  `readOnlyHint` false and `destructiveHint` false, stated explicitly because MCP assumes a tool
  that is not read-only to be destructive, for `stage` and `write`; `destructiveHint` true for
  `destructive`; no `openWorldHint`. They are advisory only (maintainer, 2026-12-03, accepted as
  built).
- The `serve` settings below `config/protonotary/serve` are `max_tier` (unset: no limit),
  `allow_exec` (default true, which grants nothing by itself) and `mode` (unset: the default); they
  stay out of the configuration digest, like `linter` (D0020), and refuse floats like every other
  setting. The environment variable `PROTONOTARY_SERVE__MAX_TIER` reaches the same key and, like it,
  can only lower the tier (maintainer, 2026-12-03, accepted as built).

### Tiers

- `read` offers the `read` tools; `propose` adds the `stage` tools; `apply` adds the `write` tools;
  `admin` adds `discard_proposal`. The default is `propose`.
- Without `--allow-exec` no call runs the configured `builtin.shell` or `builtin.python` linter, in
  any tier; `LintContext.allow_execution` follows `--allow-exec` on every MCP call and is always
  true on the command line.
- A tool outside the tier, or outside `--tools`, is not registered; a call that reaches the
  operation layer outside the tier or execution switch is refused with `not_permitted`, naming the
  `serve` option that would admit it.
- `--tools` with an unknown tool name exits 1; a known name above the tier is not offered, with a
  note on stderr, and is not an error (maintainer, 2026-12-03, accepted as built).
- Without `--tier`, `PROTONOTARY_SERVE_TIER` sets the tier.
- `config/protonotary/serve/max_tier` lowers the tier to at most the given one, and
  `config/protonotary/serve/allow_exec: false` turns execution off; neither can raise what the
  option or the environment granted.
- A tier lowered, or `--allow-exec` turned off, by the configuration is named in a note on stderr at
  start.
- `recover --break-lock` has no tool.

### Disclosure modes

- `--mode`, else `PROTONOTARY_SERVE_MODE`, else `config/protonotary/serve/mode` selects how tools
  are disclosed; the default `tools` lists every tool of the tier (D0056).
- `search` adds fastmcp's stable search transform: the client lists `search_tools` and `call_tool`.
- `code` adds fastmcp's experimental `CodeMode` (`search`, `get_schema`, `execute`); `--help` and
  the documentation call it experimental.
- `code` needs the `[mcp-code]` extra (fastmcp's `code-mode` extra and `pydantic-monty>=1.1,<2`);
  without it `serve --mode code` exits 1 at start, naming the extra.
- `--mode code` together with `--allow-exec` exits 1 as a usage error until the sandbox has been
  reviewed: whenever `--allow-exec` is given and the mode resolves to `code` from any source, also
  when the project configuration would turn execution off (maintainer, 2026-12-03, accepted as
  built).
- One `execute` makes at most 50 tool calls.
- The tier filter and `--tools` are applied before the transform, and the operation layer's tier
  check stays; a tool outside the tier is neither found nor callable in any mode, and looks absent
  ("Unknown tool") rather than refused with `not_permitted`.
- The pydantic-ai toolset offers no modes.

### Tools kept from the predecessor

Names and arguments kept (R0002); all `read`.

- `list_record_kinds()`: one entry per selectable document part,
  `{name, kind, part, aliases, provider, render_tool}`, provider kinds included. `name` is the kind
  name for records and the first core alias for a core document, such as `adr-core`; a core that no
  alias selects is left out. `render_tool` is the part's legacy render tool for the kinds of
  `builtin.jkrenzer`, else `render_record` (maintainer, 2026-12-03, accepted as built).
- `get_record_schema(kind)`: the JSON Schema of a kind, as `schema <kind>`; `kind` accepts every
  kind name and alias of S0007 and provider kinds.
- `render_decision(record)`, `render_requirement(record)`, `render_specification(record)`: render
  one record as `render adr -`, `render arr -` and `render asr -` do; each tool's input schema is
  the kind model's JSON Schema.
- `render_decision_core(record)`, `render_requirement_core(record)`,
  `render_specification_core(record)`: render a core document; its `records` index is generated from
  the project's records, as `build` does, and giving it as input is an error (S0007).
- `lint_record_markdown(markdown, path=None)`: lints Markdown text with the configured linter. With
  `path`, relative to the project root, confined to it and not in the state tree, the temporary copy
  is placed beside that path (D0008); without it, the copy is `<state>/lint/document.md` and the
  findings name `document.md`. With `builtin.none` it is a configuration error, exit 1, as for
  `protonotary lint` (maintainer, 2026-12-03, accepted as built).

### Tools added in 0.1.0a2

- `render_record(kind, record)` (`read`): renders a record of any registered kind, provider kinds
  included; the six built-in render tools are this tool with `kind` fixed.
- `list_records`, `get_record`, `check_project` (as `build --check`), `doctor`, `explain`,
  `list_proposals`, `show_proposal` (`read`).
- `list_records(kind=None)` and `get_record(id)` include core documents, marked by the `part` field;
  `get_record` takes a bare or absolute ID or a `uuid` and does not lint (maintainer, 2026-12-03,
  accepted as built).
- `propose_build`, `propose_record`, `propose_delete_record` (`stage`), as `propose`,
  `propose <kind> <INPUT>` and `propose --delete <id>` (S0011).
- `apply_proposal`, `build`, `recover` without breaking the lock (`write`).
- `discard_proposal` (`destructive`).
- Their arguments carry the names of the command-line arguments (S0011):
  `build(check=False, strict=False)`, `check_project(strict=False)`,
  `apply_proposal(id=None, check=False)`, `recover(check=False)`,
  `discard_proposal(id, check=False)`, `propose_delete_record(id)` for `propose --delete ID`,
  `show_proposal(id)` and `explain(id)` (maintainer, 2026-12-03, accepted as built).

### Linting in tools

- The render tools, `render_record` included, lint their result whenever a linter is set and, for a
  linter that executes, execution is admitted. Without admitted execution they return the document
  with `lint.ran` false and `skipped_reason` "execution not allowed"; with `builtin.none` with
  `lint.ran` false and `skipped_reason` "no linter set"; both succeed (maintainer, 2026-12-03,
  accepted as built).
- `lint_record_markdown` with a linter that executes and without `--allow-exec` returns the error
  `not_permitted`.

### Results

- Every tool returns its operation's result model as structured content (D0055).
- A finding is a successful result, not an error: drift (`check_project`, exit 3) and lint problems
  (exit 5) return the result model as structured content, and the exit code, its name and the
  messages the command line prints on stderr travel in `_meta.protonotary` as
  `{exit, name, messages}` (maintainer, 2026-12-03, accepted as built).
- `RenderedRecord` (render tools, `render_record`, `get_record`): `kind`, `id`, `path` (from
  `output_path_for`, relative to the project root, POSIX; nothing is written), `markdown`,
  `data_hash`, `exists` (a file is at `path`), `differs` (its bytes differ from `markdown`) and
  `lint`.
- Every result that names a record carries its `uuid` next to `id`: `RenderedRecord` and the records
  of `get_record` and `list_records` (D0058).
- `lint`: `{ran, linter, problems, returncode, output, skipped_reason}`; `skipped_reason` is "no
  linter set" or "execution not allowed" when `ran` is false.
- `ProposalSummary`: `id`, `created`, `source` (`cli`, `mcp:<tool>` or `pydantic-ai:<tool>`),
  `command`, `summary`, `stale`, and `operations`, each `{op, path, base, after}`; `list_proposals`
  returns a list of them as `proposals`, and `show_proposal` adds `diffs`, each `{path, diff}` with
  a unified diff, null for a file that is not UTF-8 text.
- `ProposeReport` (`propose_build`, `propose_record`, `propose_delete_record`): `proposal`, the
  `ProposalSummary` staged, or null when nothing changes and no proposal is staged.
- `BuildReport` (`build`, `check_project`, `apply_proposal`): `documents`, each `{status, path}`
  with the statuses of D0049, `lock` `{status, path}`, `degradations` and `transaction`, its ID or
  null.
- `RecordKinds` (`list_record_kinds`) and `RecordList` (`list_records`) belong to the result models
  and to the envelope's result union, so `schema output` covers every operation's result (S0014;
  maintainer, 2026-12-03, accepted as built).

### Errors

- Only a raised error makes a call fail: it returns an MCP error result (`isError` true) whose
  structured content is `{exit, name, message, details}`, the error object of S0014; `name` is the
  exit code's name in lower case, such as `blocked`.
- A tier or execution refusal is `not_permitted` with `exit` 1 (D0054).
- A held write lock is `blocked`, naming the holder (S0012).

### pydantic-ai toolset

- Behind the `[pydantic-ai]` extra, the factory
  `protonotary.agents.toolset(root=None, *, data=None, tier="propose", allow_exec=False, tools=None)`
  returns a pydantic-ai `FunctionToolset` with the id `protonotary` and the same tool names,
  arguments, descriptions and result models as the MCP server, filtered by the same tier, execution
  switch and allow-list (maintainer, 2026-12-03, accepted as built).
- `root` and `data` name the project as `--root` and `--data` do; without them the project is found
  from the working directory. `tools` is a list of tool names or a comma-separated string. The
  factory takes no configuration overrides and reads no environment variable: the calling program
  sets tier and execution; the project's `serve` settings only lower the tier and turn execution
  off, when the toolset is built and again on every call (maintainer, 2026-12-03, accepted as
  built).
- pydantic-ai is never imported at module level; without the extra the factory raises a
  configuration error (exit 1) naming `protonotary[pydantic-ai]`, as it does for an unknown tier or
  tool name.
- Every error of protonotary, `not_permitted` included, becomes a pydantic-ai `ToolFailed` whose
  message is the error object `{exit, name, message, details}` of S0014 as JSON; the agent run goes
  on. Any other exception is a defect and ends the run, with its traceback (maintainer, 2026-12-03,
  accepted as built).
- A call returns a pydantic-ai `ToolReturn` whose return value is the tool's result model and whose
  `metadata` holds `protonotary`: `{exit, name, messages}`, the counterpart of the server's
  `_meta.protonotary`. Each tool's return schema is its result model's JSON schema, and the toolset
  carries the server instructions (maintainer, 2026-12-03, accepted as built).
- The staging, writing and destructive tools are sequential: pydantic-ai runs each alone, so calls
  do not race for the write lock and run in a fixed order; reading tools may run in parallel
  (maintainer, 2026-12-03, accepted as built).
- A project that does not load still gets its toolset, as on the server: a warning goes to the
  `protonotary.agents` logger, every call fails until the project loads, and the `doctor` tool says
  why; notes on a lowered tier go to that logger too (maintainer, 2026-12-03, accepted as built).
- A staging tool records the proposal source `pydantic-ai:<tool>` (maintainer, 2026-12-03, accepted
  as built).
- The toolset offers no disclosure modes (D0056).
- The MCP server and the toolset translate errors and call outcomes with the same helpers of the
  operation layer (D0055; maintainer, 2026-12-03, accepted as built).

## Conformance

- Tests with fastmcp's in-memory client per tier list the tools and assert that a call outside the
  tier or without `--allow-exec` is refused.
- A contract test compares the tool names, input schemas and tier filtering of the MCP server and
  the pydantic-ai toolset; it is skipped without the extra.
- The descriptor table tests of the first section.
- The tier tests and the tool contract test run once per mode; denied tools are absent from `search`
  and `get_schema` and fail in `execute`.
- CI's test matrix installs all extras, so the server's tests run; the wheel job tests the plain
  install (maintainer, 2026-12-03).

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

The descriptor table, the server, tiers, disclosure modes, tools and their results, and the
pydantic-ai toolset are implemented for 0.1.0a2. The maintainer accepted as built, on 2026-12-03,
the points the implementation settled: the `serve` row, findings as results with
`_meta.protonotary`, the shape of `list_record_kinds`, core documents in `list_records` and
`get_record`, the tool arguments, the annotations, `--tools` above the tier, a project that does not
load at start, `--mode code` with `--allow-exec`, `lint_record_markdown` without `path`, linting
with no linter set, the new result models and the `serve` configuration key. For the pydantic-ai
toolset the maintainer accepted as built, on 2026-12-03, the factory and its arguments, errors as
tool failures, the proposal source `pydantic-ai:<tool>`, sequential writing tools, a project that
does not load, results with metadata and the shared translation helpers.
