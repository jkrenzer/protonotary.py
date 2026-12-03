---
title: Commands, Arguments and Options of the Console Script
id: S0011
uuid: ecccde14-f882-4487-a89e-fb83a1820f89
addresses:
  - R0002
short_title: Commands and Options
description: >-
  The commands of the `protonotary` console script, their arguments and options, and which of them
  write.
tags: []
author: jkrenzer
date: '2026-11-03'
state: accepted
version: 1.1.0
revisions:
  - version: 1.0.0
    date: '2026-11-03'
    description: Initial record.
  - version: 1.1.0
    date: '2026-12-03'
    description: >-
      `explain` of an ID only the lock knows (D0058); `-v` logs both root notes (D0062).
data_hash: c1:sha256:f63ffbae9ccf26a051ca3d6c6d2c1056fa9e009d1656937454bc6a1033a033d5
---

## Context

Scripts, task runners and CI call protonotary by command and option, so both are a contract (R0002).
D0039 puts them into one specification.

## Subject

- The commands, arguments and options of the `protonotary` console script.
- Excluded: exit codes (S0005), the MCP tools (S0013), the structured mode's data structures (S0014)
  and messages on stderr.

## Terms

- Writing command: a command that creates, changes or deletes files of the project.
- Command set: commands written as one pattern with placeholders in angle brackets, such as
  `plugin <plugin name> version`.

## Specification

### General rules

- A statement covers one command, or a command set; a statement on a command set applies to every
  command its pattern matches.
- A writing command writes by default (D0039).
- Every writing command takes `--check`: it then writes nothing, lists what it would change and
  exits 3 if anything would change (D0040).
- No command takes `--dry-run` or `--write`.
- Which commands take `--check` follows from their effect class: `write` and `destructive` commands
  take it, `read` and `stage` commands do not (D0047).
- Each command has an effect class (D0047): `render`, `schema`, `hash`, `providers`, `explain`,
  `doctor`, `lint` and `proposals` are `read`; `propose` is `stage`; `build`, `apply` and `recover`
  are `write`; `proposals --discard` and `recover --break-lock` are `destructive`, so they take
  `--check` as well.
- Each command's help states its arguments, its options and the exit codes it can return (S0005).
- stdout carries only a command's results as stated here; progress, state, warnings and errors go to
  stderr (D0048).

### Global options

- `--data <path>`: the data file; default `$PROTONOTARY_DATA`, else the nearest `protonotary.yaml`
  upwards.
- `--root <folder>` (default `$PROTONOTARY_ROOT`): names the project root directly;
  `--root-discovery data-file|repository` (default `$PROTONOTARY_ROOT_DISCOVERY`, else
  `config/protonotary/root_discovery`, else `data-file`): how the root is found (D0061, D0062,
  S0002).
- `--set KEY=VALUE`: overrides a setting below `config/protonotary` for one run; repeatable; the
  value is plain YAML; the override enters the configuration digest (D0034).
- `-v`, `--verbose`: logs the load steps to stderr.
- `--version`: prints protonotary's version and exits.
- `--json-output`, `--json-input [FILE]`: the structured mode (S0014).

### Commands that write nothing

- `render <kind> <INPUT> [--lint]`: validates one record, read from a YAML file or from stdin for
  `-`, and prints its document to stdout; `<kind>` is a kind, an alias or a provider's kind. With
  `--lint` it prints the document only if the configured linter finds nothing; otherwise stdout
  stays empty, the findings go to stderr and it exits 5 (D0048). With `--lint` the linter runs on a
  hidden temporary copy `.<name>.protonotary-lint<suffix>` in the target document's folder, removed
  afterwards (D0008). If the temporary file already exists, it is left untouched and the command
  exits 6 naming it; findings show the document's own name, not the copy's (D0008).
- `schema <name>`: prints a JSON Schema for a kind or alias, or for `config`, `data`, `provider` or
  `lock` (D0026).
- `schema output`: prints the JSON Schema of the structured mode's envelope and of every result
  (S0014).
- `hash [<id>...]`: prints the data hash of the named records, of all records without an ID (D0026).
- `providers`: lists the loaded providers in load order with name, origin, type, fingerprint and
  kinds.
- `explain <id>`: names the digest parts of a record's documents that moved since the lock; for an
  ID only the lock knows, its documents as orphans and the ID the same `uuid` has now (D0058); an ID
  neither knows exits 1.
- `doctor`: checks the project: declared providers, sections, wrap width, outputs and degradations;
  its report, notes and problems, is its stdout, one finding per line (D0048). A problem outside the
  record data, such as an untracked document (D0035), exits 1; a record-data problem, such as a
  one-sided link, exits 2 (S0005). An item without `uuid` and a `uuid` that breaks the identity the
  lock recorded are record-data problems (D0060).
- `doctor` reports the project root and the rule that found it (`--root`, `$PROTONOTARY_ROOT`, or
  `root_discovery` with its source: option, environment, configuration or default) as a note; under
  `data-file`, when a `pyproject.toml` or `.git` lies above the root, a second note names that
  folder and `repository`. Neither is a problem; `-v` logs the same notes (D0062).
- `lint <kind> <INPUT>`: takes the arguments of `render`, validates one record and renders its
  document in memory, runs the configured linter on it and prints the findings to stdout, with the
  linter's own output unchanged and only when it reports problems; the output of a clean run goes to
  stderr; findings exit 5, and nothing of the run enters the lock (D0048). The linter runs on a
  hidden temporary copy `.<name>.protonotary-lint<suffix>` in the target document's folder, created
  exclusively, confined (D0051) and removed afterwards, also on failure; a folder protonotary had to
  create is removed again. If the temporary file already exists, it is left untouched and the
  command exits 6 naming it; findings show the document's own name, not the copy's (D0008).
- `lint --files <path>...`: lints files on disk with the configured linter; it takes no `<kind>` or
  `<INPUT>`; findings go to stdout, exit 5, and nothing enters the lock; a path that belongs to no
  document exits 1 (D0048).
- `proposals`: lists the pending proposals, one per line, `id<TAB>created<TAB>state<TAB>summary`,
  where `state` is `ready` or `stale`.
- `proposals --show <id>`: prints the proposal's change set as a unified diff.

### Commands that write

- `build`: renders every document whose inputs changed since the lock, removes orphans that are
  still what protonotary wrote, and updates the lock, all through the write pipeline as one
  journalled transaction (S0012); it exits 7 while another writer holds the write lock or an
  interrupted write awaits `recover`; it takes no input argument.
- `build --check`: writes nothing; exits 3 if anything would change.
- `build --strict`: exits 4 if the build has degradations; it combines with `--check`.
- `build` without `--check` and `--strict` fills in a UUID4 for every item without `uuid` and writes
  the data files in the same transaction; with `--check` or `--strict` it writes nothing, exits 2
  and names the items and the commands that fill them in (D0058, D0060). `propose`, in every form,
  fills them in as well.
- `build --quiet`, `-q`: lists only the documents that change.
- `recover [--check] [--break-lock]`: settles interrupted write transactions by rolling them back;
  `--break-lock` removes the write lock, also one held by a live process or by another host (S0012);
  `--check` reports what recovery would do and exits 3 if it would do anything.
- `propose`: stages what `build` would write as one proposal and prints its ID; with nothing to
  change it stages nothing, prints nothing to stdout, says so on stderr and exits 0 (S0012). Effect
  class `stage`, no `--check`.
- `propose <kind> <INPUT>`: takes the arguments of `render`, validates one record, writes it into
  the data and stages the data file with the documents, core index and lock it changes as one
  proposal; prints its ID; a record failing its model or a dangling reference exits 2 (S0012).
- `propose --delete <id>`: stages removing a record from its data file together with its documents;
  prints the proposal ID (S0012).
- `proposals --discard <id> [--check]`: removes a proposal and prints `discarded<TAB><id>`; effect
  class `destructive`.
- `apply [<id>] [--check]`: applies a proposal while its bases hold, without an ID the only pending
  one; prints `status<TAB>path` lines as `build` does (D0049), one line per file the proposal
  changes, data files included: `removed` for a delete, `new` for a file without a base, `changed`
  otherwise, and the lock line; a stale proposal exits 7.

### Agent server

- `serve [--tier read|propose|apply|admin] [--allow-exec] [--tools NAME,...] [--mode tools|search|code]`:
  starts the MCP server over stdio with the tools of its tier (S0013, D0054, D0056); it needs the
  `[mcp]` extra and exits 1 naming it without; stdout is the protocol channel; it refuses
  `--json-output` and `--json-input` with exit 1.

### Planned commands

Not implemented yet; their arguments and options are not specified until they are designed.

- `model generate`: generates record models, in the `[schema]` extra (R0017, D0007).
- A planned command that writes follows the general rules, `--check` included.

## Conformance

- `protonotary --help` and each command's `--help` list the commands, arguments and options stated
  here.
- `tests/test_cli.py` covers `build`, `build --check` and `build --strict`.

## References and Links

- **Governing decisions**:
  - [D0039: Commands and Options Specified](../decisions/D0039-commands-and-options-specified.md)
  - [D0040: One Check Option Name](../decisions/D0040-one-check-option-name.md)
  - [D0026: CLI Changes While Coding](../decisions/D0026-cli-changes-while-coding.md)
  - [D0047: Operation Effect Classes](../decisions/D0047-operation-effect-classes.md)
  - [D0048: Stdout for Results Only](../decisions/D0048-stdout-for-results-only.md)
  - [D0049: Build Output Streams](../decisions/D0049-build-output-streams.md)
  - [D0050: Files Qualifying for lint --files](../decisions/D0050-files-qualifying-for-lint-files.md)
  - [D0054: Authority Tiers](../decisions/D0054-authority-tiers.md)
  - [D0058: Record UUID Details](../decisions/D0058-record-uuid-details.md)
  - [D0061: Root Discovery Hierarchy](../decisions/D0061-root-discovery-hierarchy.md)
  - [D0035: Unvouched Documents Kept](../decisions/D0035-unvouched-documents-kept.md)
  - [D0062: Root Discovery Details](../decisions/D0062-root-discovery-details.md)
- **Exit codes, agent tools and structured mode**:
  - [S0005: Exit Codes](S0005-exit-codes.md)
  - [S0013: MCP Server and Agent Tools](S0013-mcp-server-and-agent-tools.md)
  - [S0014: Structured CLI Mode](S0014-structured-cli-mode.md)
- **Write pipeline**:
  - [S0012: Write Pipeline](S0012-write-pipeline.md)

## Notes

None.
