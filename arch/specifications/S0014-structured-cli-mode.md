---
title: 'Structured CLI Mode: JSON Envelope for Results, Messages and State'
id: S0014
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
data_hash: c1:sha256:e325e0418471a8d3b389e5db3d129c2ac7c9695951b2871c2fb3ae067f2f4e74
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
- `render --lint` that fails linting still carries the document in `result.markdown`, its lint
  result in `result.lint`, and `exit` 5 (D0048).

### Messages and state

- `messages` holds everything that goes to stderr in text mode, each `{level, code, path, text}`:
  `level` is `info`, `warning`, `degradation` or `error`, `code` a stable name, `path` optional.
- `state` describes the project after the command: `incomplete_transactions`, `write_lock` (its
  holder or null) and `pending_proposals`; it is null when the project did not load.

### Errors

- `error` is null on success, else `{exit, name, message, details}`, the same object as an MCP error
  result (S0013).

### Input request

- `--json-input` reads one JSON request from stdin, or from `--json-input FILE`.
- A request has `v` (1), `command`, `args` and `options`; `args` use the argument names of the agent
  tools; `options` hold global options such as `data` and `set`.
- A record argument carries the record inline instead of an INPUT file.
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

Specified for 0.1.0a2 and not implemented yet.
