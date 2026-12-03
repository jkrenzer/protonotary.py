---
title: Keep stdout for a Command's Documented Results
id: D0048
uuid: 8ad0da11-6475-4b49-b1c5-f535ca4bea24
addresses:
  - R0002
short_title: Stdout for Results Only
description: >-
  stdout carries only a command's documented results; progress, state, warnings and errors go to
  stderr, and a structured mode delivers both together.
tags: []
author: jkrenzer
date: '2026-11-26'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-26'
    description: Initial record.
data_hash: c1:sha256:7413a8db893a530a0047c239e4ec7f8e6878c5356f6c7a362441878dbd979aef
---

## Context

Scripts and agents pipe protonotary's output into other tools. In the maintainer's words: "Imagine a
command expecting e.g. a list of files returned on stdout but getting log messages warning." Lint
findings went to stdout from both `lint` and `render --lint`, where stdout also carries the rendered
document.

## Decision

- stdout carries only the results a command is meant to output, results that a caller may process
  further; messages on progress, state, warnings and errors go to stderr.
- Whether findings are a result depends on the command: where they are its intended result they go
  to stdout, where they are a by-product they go to stderr.
- Every command documents what it writes to stdout, or to files, and holds to it.
- A caller that wants results, messages and state together uses a structured mode with a documented
  data structure; options such as `--json-output` and `--json-input` are planned for it.
- `lint` is a command of its own, a sibling of `render`, and its stdout is the findings, printed
  only when there are any; a clean linter's output goes to stderr. `doctor`'s report is its stdout.
- `render --lint` is a safeguard: it prints the document only if it lints clean; otherwise it prints
  nothing to stdout, reports the findings on stderr and exits 5.
- The structured mode may return rendered documents together with their findings.
- The temporary file `lint` and `render --lint` lint is hidden and sits beside the target document;
  it is never a result and is removed after the run (D0008).

## Alternatives Considered

- `render --lint` printing the document and its findings on stderr: not chosen, because a document
  that fails linting would still reach stdout.

## Consequences

- A script can pipe any command's stdout without filtering messages out of it.
- Each command's help states its stdout, as S0011 does for its commands.

## References and Links

- **Related records**:
  - [D0008: Formatter and Linter by Type](D0008-formatter-and-linter-by-type.md)
  - [S0011: Commands and Options](../specifications/S0011-commands-and-options.md)
  - [D0049: Build Output Streams](D0049-build-output-streams.md)
  - [S0014: Structured CLI Mode](../specifications/S0014-structured-cli-mode.md)

## Notes

The structured mode (S0014) is implemented for 0.1.0a2.
