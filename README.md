# protonotary

Protonotary keeps a project's records, such as decisions, requirements and specifications, as
validated data and renders them into Markdown documents: one document per record, plus a core
document per kind that introduces and indexes its records. Builds are incremental and deterministic:
a lock file records what each document was rendered from, only documents whose inputs changed are
rendered again, and the same input gives the same bytes.

**Status: alpha (`0.1.0a1`).** The command line is complete for this stage. The data format, the
configuration and the commands may still change before `0.1.0`. An MCP server, so that an AI agent
can maintain the records alongside you, is planned for `0.1.0a2`.

## Installation

Protonotary needs Python 3.11 or later. Installation from PyPI is planned. Until then, install a
release's wheel from its [GitHub Release](https://github.com/jkrenzer/protonotary.py/releases), or
install from the repository:

```bash
pip install "git+https://github.com/jkrenzer/protonotary.py.git@v0.1.0a1"
```

[pipx](https://pipx.pypa.io/) installs the `protonotary` command in an environment of its own; use
`pipx install` with the same argument. See
[Installation](https://github.com/jkrenzer/protonotary.py/blob/main/docs/user/installation.md).

## Quickstart

Create `protonotary.yaml` in your repository with one decision and the decisions' core document:

```yaml
_api:
  protonotary:
    version: "2.0.0"
    kind: project_records
decisions:
  core:
    id: D0000
    title: Decision records
    short_title: Decisions
    description: How this project records its decisions.
    author: Jane Doe
    state: accepted
    revisions:
      - version: 1.0.0
        date: 2026-11-28
        description: First version.
    introduction: Each decision record states one decision, its context and its consequences.
    rule_sets:
      - scope: All decisions
        rules:
          - Record a decision before you implement it.
  records:
    - id: D0001
      title: Keep the records as data
      short_title: Records as data
      description: The records live in protonotary.yaml and are rendered into Markdown.
      author: Jane Doe
      state: accepted
      revisions:
        - version: 1.0.0
          date: 2026-11-28
          description: First version.
      context: Hand-written decision documents drift apart in form and in content.
      decision:
        - Keep every decision as data in protonotary.yaml and render it with protonotary.
      consequences:
        - The documents in arch/decisions are generated; edit the data, not the documents.
```

Then render the documents and check them:

```bash
protonotary build          # writes arch/decisions/D0000-decisions.md, D0001-records-as-data.md
protonotary build --check  # exit 0: every document matches the data
protonotary doctor         # checks the project as a whole
```

The [quickstart](https://github.com/jkrenzer/protonotary.py/blob/main/docs/user/quickstart.md) goes
on from here.

## Commands

| Command     | Purpose                                                                    |
| ----------- | -------------------------------------------------------------------------- |
| `build`     | Render every document whose inputs changed; `--check` reports drift only.  |
| `render`    | Validate one record and print its document; nothing is written.            |
| `lint`      | Lint a record's document, or documents on disk, with the project's linter. |
| `hash`      | Print the data hash of records, as written into their documents.           |
| `explain`   | Name the inputs of a record's documents that moved since the lock.         |
| `schema`    | Print the JSON Schema of a kind, the configuration, the data or the lock.  |
| `doctor`    | Check the project: providers, sections, wrap width, outputs, degradations. |
| `recover`   | Settle a write that an interruption left incomplete.                       |
| `providers` | List the loaded providers: built-in, installed and local ones.             |

Every command exits with a fixed code: 0 success, 1 configuration error, 2 invalid input, 3 drift, 4
degradation under `--strict`, 5 linter findings, 6 internal error, 7 write blocked.

Opening a project imports its Python code (local providers, models, loaders), also for commands that
only read. Run protonotary only on projects whose code you trust.

## Documentation

- [User documentation](https://github.com/jkrenzer/protonotary.py/blob/main/docs/user/index.md):
  installation, quickstart, configuration, commands, templates.
- [Developer documentation](https://github.com/jkrenzer/protonotary.py/blob/main/docs/developer/index.md):
  setup, tests, layout, releasing.
- [Changelog](https://github.com/jkrenzer/protonotary.py/blob/main/CHANGELOG.md).

The documentation builds with Sphinx (`poetry do docs` in a checkout).

## Contributing

See [CONTRIBUTING.md](https://github.com/jkrenzer/protonotary.py/blob/main/CONTRIBUTING.md).
Contributions need a signed contributor licence agreement.

## License

Copyright (C) 2026 Jörn Krenzer.

Protonotary is licensed under the
[GNU Affero General Public License v3.0](https://github.com/jkrenzer/protonotary.py/blob/main/LICENSE)
only. You are free to use and run it; if you pass on a modified version, you must pass on its source
under the same license.

As provided in section 14 of the license, Jörn Krenzer is designated as proxy to decide whether
future versions of the GNU Affero General Public License can be used for protonotary.
