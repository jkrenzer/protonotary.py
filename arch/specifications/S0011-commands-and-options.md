---
title: Commands, Arguments and Options of the Console Script
id: S0011
addresses:
  - R0002
short_title: Commands and Options
description: >-
  The commands of the `chancellor` console script, their arguments and options, and which of them
  write.
tags: []
author: jkrenzer
date: '2026-11-03'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-03'
    description: Initial record.
data_hash: c1:sha256:cdb5c91f84cf8b67568d17ee9593fb07e68961a585596d4fc98bea339b641b7f
---

## Context

Scripts, task runners and CI call chancellor by command and option, so both are a contract (R0002).
D0039 puts them into one specification.

## Subject

- The commands, arguments and options of the `chancellor` console script.
- Excluded: exit codes (S0005), the MCP tools and messages on stderr.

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
- A command that writes nothing takes no `--check`.
- Each command's help states its arguments, its options and the exit codes it can return (S0005).

### Global options

- `--data <path>`: the data file; default `$CHANCELLOR_DATA`, else the nearest `chancellor.yaml`
  upwards.
- `--set KEY=VALUE`: overrides a setting below `config/chancellor` for one run; repeatable; the
  value is plain YAML; the override enters the configuration digest (D0034).
- `-v`, `--verbose`: logs the load steps to stderr.
- `--version`: prints chancellor's version and exits.

### Commands that write nothing

- `render <kind> <INPUT>`: validates one record, read from a YAML file or from stdin for `-`, and
  prints its document to stdout; `<kind>` is a kind, an alias or a provider's kind.
- `schema <name>`: prints a JSON Schema for a kind or alias, or for `config`, `data`, `provider` or
  `lock` (D0026).
- `hash [<id>...]`: prints the data hash of the named records, of all records without an ID (D0026).
- `providers`: lists the loaded providers in load order with name, origin, type, fingerprint and
  kinds.
- `explain <id>`: names the digest parts of a record's documents that moved since the lock.
- `doctor`: checks the project: declared providers, sections, wrap width, outputs and degradations.
- `lint [<path>...]`: runs the configured linter on the paths, or on what the linter decides without
  paths.

### Commands that write

- `build`: renders every document whose inputs changed since the lock, removes orphans that are
  still what chancellor wrote, and updates the lock; it takes no input argument.
- `build --check`: writes nothing; exits 3 if anything would change.
- `build --strict`: exits 4 if the build has degradations; it combines with `--check`.
- `build --quiet`, `-q`: lists only the documents that change.

### Planned commands

Not implemented yet; their arguments and options are not specified until they are designed.

- `serve`: starts the MCP server (R0002).
- `propose`, `apply` and `recover`: the staged write path (D0023); whether they are commands awaits
  the pipeline specification.
- `model generate`: generates record models, in the `[schema]` extra (R0017, D0007).
- A planned command that writes follows the general rules, `--check` included.

## Conformance

- `chancellor --help` and each command's `--help` list the commands, arguments and options stated
  here.
- `tests/test_cli.py` covers `build`, `build --check` and `build --strict`.

## References and Links

- **Governing decisions**:
  - [D0039: Commands and Options Specified](../decisions/D0039-commands-and-options-specified.md)
  - [D0040: One Check Option Name](../decisions/D0040-one-check-option-name.md)
  - [D0026: CLI Changes While Coding](../decisions/D0026-cli-changes-while-coding.md)
- **Exit codes**:
  - [S0005: Exit Codes](S0005-exit-codes.md)

## Notes

None.
