# Release notes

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
