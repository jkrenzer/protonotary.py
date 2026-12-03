# Project layout

- `src/protonotary/`: the package (see below).
  - `builtin/core/`: the `builtin` provider, with protonotary's formatters, linters, configuration
    loader and version schemes.
  - `builtin/jkrenzer/`: the `builtin.jkrenzer` provider, with the three record kinds, their models
    and, in `templates/`, their Jinja2 templates. Both providers ship in sdist and wheel.
- `tests/`: the pytest suite, with `fixtures/` and `golden/` ({doc}`testing`).
- `docs/`: this documentation, Sphinx with MyST Markdown sources.
- `arch/` and `protonotary.yaml`: protonotary's own design records and their data file
  ({doc}`design-records`).
- `.github/workflows/`: CI: tests, pre-commit hooks, the CLA check and releases. Every action is
  pinned to a full commit SHA with its version as a comment
  (`uses: actions/checkout@<sha> # v7.0.1`); pin a new one the same way, the SHA of the commit its
  release tag points at. Checkouts keep no credentials (`persist-credentials: false`), the token is
  read-only unless a job needs more, and every job has a timeout.
- `.github/dependabot.yml`: one grouped pull request a week that updates those pins, offering only
  releases at least a week old.
- `.agents/`: rules, skills and context for AI coding agents.
- `pyproject.toml`: package metadata and the configuration of all tools.
- `CHANGELOG.md`, `CHANGELOG.md.j2`, `RELEASE_NOTES.md`: the release history, its template and the
  notes for the next release ({doc}`releasing`).

## Modules

The command line (`cli.py`) opens a project (`project.py`) and runs an operation on it.

- **Operations.** `ops/` is the one layer behind every command and, from 0.1.0a2, every agent tool
  (`0.1.0:D0055`). `ops/core.py` holds one function per operation: it takes the loaded project and
  plain arguments, returns a result model of `results.py`, and never prints or exits; a finding such
  as drift sets the result's exit code, an error raises an exception of `errors.py`. `ops/table.py`
  is the descriptor table (`0.1.0:D0047`): each operation's effect class, whether it runs the
  configured linter, its stability, command line, agent tools and result model; tests check the
  command line against it. `ops/tiers.py` holds the authority tiers and the check the agent front
  ends call on every call (`0.1.0:D0054`). The command line only reads input, calls an operation and
  prints its result as text.
- **Finding and loading a project.** `paths.py` finds the data file and the project root and keeps
  every path inside it. `datatree.py` and `yamlio.py` read the data tree, `config.py` builds the
  configuration from its sources, `providers.py` loads the providers and `registry.py` is the one
  lookup from a kind to its provider, models and templates. `codeload.py` imports the code a project
  names and fingerprints it.
- **Rendering.** `rendering.py` renders one record into its document, with the Jinja2 environment of
  `templating.py` and the formatters of `formatting.py`. `linting.py` holds the linter types.
- **Building.** `build.py` plans a build against the lock (`lock.py`), from the digests of
  `hashing.py` and `canonical.py`. `versions.py` holds the version schemes and absolute IDs.
- **Writing.** `write/` is the one path that writes into the project: the pipeline with its write
  lock (`pipeline.py`), the journal (`journal.py`), file access (`store.py`) and `recover`
  (`recover.py`).
- **Checks and errors.** `doctor.py` holds the project checks, `errors.py` the exit codes.
- **Public interface.** `api.py` is what providers and projects build on: base models, provider,
  formatter, linter, loader and version-scheme interfaces.
