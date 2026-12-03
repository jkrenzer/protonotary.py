---
title: Configure Formatter and Linter by Type With No Default Linter
id: D0008
uuid: ae75c075-abfa-4a1f-9c6a-02aef07b31fa
addresses:
  - R0018
short_title: Formatter and Linter by Type
description: >-
  Formatter and linter are configured as types resolved through the registry; mdformat is the
  default formatter and the default linter is none, which makes `lint` fail.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:0f3423a44317afac1f7e865ea4fa260cbf07777eff1e983c903d21004c914668
---

## Context

Wrapping and linting Markdown is one project's workflow, not protonotary's: another consumer may
emit HTML, pipe the output through pandoc or check it with something else.

## Decision

- Types `builtin.mdformat`, `builtin.shell`, `builtin.python` and `builtin.none` ship; plugins may
  add more.
- `builtin.mdformat` is the default formatter, because the built-in kinds must render correctly from
  an empty configuration.
- `builtin.none` is the default linter, and `lint` under it exits 1 with "No linter set".
- The wrap width becomes `config/protonotary/wrap_width`; `doctor` compares it with
  `[tool.pymarkdown]`.
- `builtin.shell` runs its command as an argv list, without a shell.
- `builtin.python` takes `callable`, a function or class named like every code reference
  (`module:name` or `path.py:name`, confined, D0051), and `params`; a class is instantiated with
  `params` and then called, a function is called as `check(paths, context, **params)`; it runs
  in-process, without a timeout.
- A `builtin.python` callable returns `protonotary.api.LintResult` and nothing else (maintainer,
  2026-12-02); an import failure or another return type exits 1 naming the callable, and an
  exception in the callable exits 1 with its message, the traceback under `-v` (D0010).
- `builtin.python` executes like `builtin.shell`: an agent tool runs either only with `--allow-exec`
  (D0054).
- A linter returns findings only: `lint <kind> <input>` prints them to stdout when there are any,
  and the output of a clean run goes to stderr (D0048), exits 5 when there are findings, and nothing
  of its run enters the lock.
- A tool that can also repair is configured additionally as a formatter; as a linter it never
  changes files.
- `render --lint` runs the configured linter on the rendered document and prints the document only
  if it lints clean; otherwise stdout stays empty, the findings go to stderr and it exits 5 (D0048).
- `lint <kind> <input>` and `render --lint` hand the linter a copy of the rendered text. The
  maintainer chose on 2026-11-27 that a linter reads the rendered text from a hidden temporary file
  in the target document's own folder, so that location-based linter configuration beside the
  document applies: `.<name>.protonotary-lint<suffix>`, created exclusively and confined like every
  path (D0051), always removed afterwards, also on failure; a folder that did not exist is created
  only if needed and removed again.
- If `.<stem>.protonotary-lint<suffix>` already exists beside the document, protonotary leaves it
  untouched and exits 6 naming it (accepted by the maintainer on 2026-11-27).
- Linter findings show the document's own name, not the name of the temporary copy (accepted by the
  maintainer on 2026-11-27).
- The agent tool `lint_record_markdown` gets text, not a record: with its optional argument `path`,
  the temporary copy is placed beside that path; without it, in the state tree (maintainer,
  2026-12-02).

## Alternatives Considered

- A built-in pymarkdown linter: rejected, because protonotary would hard-wire one consumer's
  workflow.

## Consequences

- A project points `builtin.shell` at its own lint task, such as `poe lint`.
- A script calling `lint` without a linter fails loudly instead of passing silently.

## References and Links

- **Related records**:
  - [D0048: Stdout for Results Only](D0048-stdout-for-results-only.md)
  - [D0054: Authority Tiers](D0054-authority-tiers.md)
  - [S0013: MCP Server and Agent Tools](../specifications/S0013-mcp-server-and-agent-tools.md)

## Notes

0.1.0a1 ships `builtin.mdformat`, `builtin.shell` and `builtin.none`; `builtin.python` and
`lint_record_markdown` are implemented for 0.1.0a2 (R0018, S0013).
