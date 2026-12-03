---
title: 'Structured CLI Mode: JSON Envelope for Results, Messages and State'
id: S0014
uuid: c7b4d43f-9e29-47cc-bc5f-24c3923f9629
addresses:
  - R0002
short_title: Structured CLI Mode
description: >-
  The global options `--json-output` and `--json-input`: one JSON document carrying a command's
  result, messages, project state and error, and one JSON request in place of command-line
  arguments.
tags: []
author: jkrenzer
date: '2026-12-02'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-12-02'
    description: Initial record.
data_hash: c1:sha256:794ede8fec99c0501933df99e7fab88f15ff3721121ec83afc9f433c7f70d469
---

## Context

D0048 keeps stdout for results and promises a structured mode that delivers results, messages and
state together in a documented data structure. D0055 makes its result the same as an agent tool's.

## Subject

- The options `--json-output` and `--json-input` of every command except `serve`.
- Excluded: the text output of commands (S0011) and the MCP server (S0013).

## Terms

- Envelope: the JSON document `--json-output` prints.
- Request: the JSON document `--json-input` reads.

## Specification

### Output envelope

- With `--json-output`, stdout carries exactly one JSON document, UTF-8, on one line, followed by
  LF, and nothing else.
- stderr stays empty, except for output produced before the options are parsed or by a crash of the
  interpreter.
- The exit code is the same as without the option.
- The envelope's fields are `v` (format version 1), `command`, `exit`, `name` (the exit code's name
  in lower case), `result`, `messages`, `state` and `error`.
- `result` is the operation's result model, identical to the structured content of the matching
  agent tool (S0013); it is null when the command failed before a result existed.
- A `result` that names a record carries its `uuid` next to `id`, null for an input without one:
  `render`'s `RenderedRecord` and the hashes of `hash` (D0058).
- `render --lint` that fails linting still carries the document in `result.markdown`, its lint
  result in `result.lint`, and `exit` 5 (D0048).

### Messages and state

- `messages` holds everything that goes to stderr in text mode, each `{level, code, path, text}`:
  `level` is `info`, `warning`, `degradation` or `error`, `code` a stable name, `path` optional. The
  error line and the linter's output are not repeated there, because they have their own fields:
  `error.message` and `result.lint.output`.
- `state` describes the project after the command: `incomplete_transactions`, `write_lock` (its
  holder or null) and `pending_proposals`; it is null when the project did not load.

### Errors

- `error` is null when `exit` is 0, else `{exit, name, message, details}`, the same object as an MCP
  error result (S0013).
- `error` is set also for a finding that ends with a result and a non-zero exit, such as drift (3),
  degradations (4) or lint findings (5): `result` stays set and, unless the command raised an error
  of its own, `message` is the exit code's meaning (S0005). A script can test `error` alone.

### Input request

- `--json-input` reads one JSON request from stdin, or from `--json-input FILE`.
- A request has `v` (1), `command`, `args` and `options`; `command` is the command's name as on the
  command line, or `version`; `args` carry the command's arguments and options by their command-line
  names, `--break-lock` as `break_lock`, which the agent tools reuse (S0013); `options` hold global
  options such as `data` and `set`.
- A record argument carries the record inline instead of an INPUT file.
- An argument name the command does not have, or a value of the wrong type, makes the request
  invalid.
- Command-line arguments given together with a request are a usage error.
- An invalid request, or one naming an unknown command, exits 1 (D0029).
- `--json-input` implies nothing about the output; combined with `--json-output` both directions are
  JSON.

### Special commands

- `serve` refuses both options with exit 1, because it speaks MCP.
- `--version` with `--json-output` prints an envelope with `command` `version` and `result`
  `{version}`.
- `protonotary schema output` prints the JSON Schema of the envelope and of every result (D0055).

## Conformance

- Tests run every command with `--json-output`, assert the same exit code as in text mode, an empty
  stderr, and an envelope that validates against `schema output`.

## References and Links

- **Governing decisions**:
  - [D0048: Stdout for Results Only](../decisions/D0048-stdout-for-results-only.md)
  - [D0055: One Result Structure](../decisions/D0055-one-result-structure.md)
  - [D0029: Usage Errors and Ref Resolution](../decisions/D0029-usage-errors-and-ref-resolution.md)
- **Related specifications**:
  - [S0005: Exit Codes](S0005-exit-codes.md)
  - [S0011: Commands and Options](S0011-commands-and-options.md)
  - [S0013: MCP Server and Agent Tools](S0013-mcp-server-and-agent-tools.md)

## Notes

Implemented for 0.1.0a2, except the statement on `serve`, which arrives with the MCP server (S0013).
