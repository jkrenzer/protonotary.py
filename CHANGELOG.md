# Changelog

All notable changes to protonotary, newest release first. Versions are spelt the Python way
([PEP 440](https://peps.python.org/pep-0440/)): `0.1.0a1` is the first alpha of `0.1.0`.

Each release's section is written by `cz bump` when the release is made: the hand-written notes of
`RELEASE_NOTES.md` first, then the Conventional Commits since the previous release, grouped by type.
See [Releasing](https://github.com/jkrenzer/protonotary.py/blob/main/docs/developer/releasing.md).

## v0.1.0a2 (2026-12-03)

The second alpha brings the agent surface. `protonotary serve` runs an MCP server, and
`protonotary.agents.toolset()` offers the same tools to pydantic-ai. Both are gated by authority
tiers. Changes are staged as proposals and applied after review. Every record now has a stable
`uuid`, and the project root is found by a hierarchy. The command line has a structured JSON mode.

**Upgrading from 0.1.0a1.** The file formats move to major version 0: the data tree and the lock are
now `0.3.0`, provider manifests `0.1.0`. A data file or manifest that still declares an older
version is refused with a message naming the new one; an old lock is ignored and rebuilt. Set `_api`
in your data file to `0.3.0`, then run `protonotary propose` and `protonotary apply` (or a plain
`protonotary build`) to give every record its `uuid`. The project root now defaults to the folder of
the data file; `--root-discovery repository` keeps the old rule.

### Features

- **agents**: offer the agent tools as a pydantic-ai toolset (extra `pydantic-ai`)
- **serve**: serve the agent tools over MCP, with authority tiers, `--allow-exec`, `--tools` and
  `--mode tools|search|code` (extras `mcp`, `mcp-code`)
- **proposals**: stage, review and apply changes as proposals: `propose`, `proposals`, `apply`;
  records written back into the data with comments and formatting kept
- **cli**: structured mode, `--json-output` and `--json-input`, and `schema output`
- **root**: find the project root by a hierarchy: `--root`, `$PROTONOTARY_ROOT`,
  `root_discovery: data-file|repository`
- **records**: every record carries a stable `uuid`; the lock pairs IDs with uuids, and references
  may use them
- **ops**: serve every command from one operation layer
- **linting**: add the `builtin.python` linter

### Refactoring

- **ops**: share the error object and call outcome between agent front ends

### CI

- pin the actions by SHA on their current releases, harden the workflows and keep the pins current
  with Dependabot

## v0.1.0a1 (2026-12-01)

The first alpha release. Protonotary keeps a project's records as validated data and renders them
into Markdown documents, incrementally and deterministically. The command line is complete for this
stage; the MCP server follows in `0.1.0a2`. The data format, the configuration and the command line
may still change before `0.1.0`.

- **Record kinds from providers.** The built-in provider `builtin.jkrenzer` ships decisions,
  requirements and specifications, each kind with a core document that introduces and indexes its
  records. Local providers in the project and installed ones (entry points) add kinds, templates,
  models, formatters, linters, configuration loaders and version schemes.
- **Commands.** `build`, `render`, `lint`, `hash`, `explain`, `schema`, `doctor`, `recover` and
  `providers`, with fixed exit codes.
- **Incremental, reproducible builds.** A lock file records each document's input digests: only
  documents whose inputs changed are rendered again, `build --check` reports drift, `explain` names
  what moved, and `--strict` fails on inputs that cannot be fingerprinted.
- **Safe writes.** Every build is one transaction with a write lock, backups and roll-back;
  `recover` settles an interrupted one.
- **Versioned record sets.** Absolute IDs such as `0.1.0:D0017`, historic references, and version
  schemes `semver`, `pep440` and `free`.
- **Configuration** from the data file, the environment and `--set`, and a project's own root model.
- **Linting** through a command of the project (`builtin.shell`), run on a temporary copy beside the
  document.

### Features

- first working protonotary (#2)
