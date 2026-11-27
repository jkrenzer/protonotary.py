# Configuration reference

This page lists every configuration setting chancellor reads, where it is read from, and its
default.

## Where settings come from

Settings below `config/chancellor` arrive from several sources; a higher one wins:

1. `--set KEY=VALUE` on the command line, e.g. `chancellor --set wrap_width=80 build`. `KEY` is
   dotted (`kinds.decisions.folder`); `VALUE` is plain YAML, without tags or anchors.
2. The environment: `CHANCELLOR_WRAP_WIDTH=80`, nested keys joined with `__`.
3. The config loaders listed in `config/chancellor/loaders`, the first one highest. The default,
   `builtin.data_file`, reads the data file. A provider or an import path (`path/to/file.py:Class`)
   can add loaders, written as a type or as a mapping with `type` and the loader's own arguments.
4. A supplied root model's configuration defaults (see below), then the providers' and chancellor's
   own defaults.

`providers`, `include`, `loaders` and `data_model` are read first, from the main data file only.
Under `kinds`, each kind's settings merge field by field: a source that sets only
`kinds.decisions.folder` keeps that kind's other settings from the levels below. Every other nested
value (`formatter`, `linter`, `loaders`, `providers`, `include`) is replaced as a whole by the
highest source that sets it. Every setting enters the configuration digest, `--set` values too,
except the file-layout keys `include`, `loaders`, `snapshot`, `lock`, `state` and each kind's
`data`, which only say where data is read from, output goes or chancellor keeps its write state, and
`linter`, which only reports: changing them rebuilds nothing.

Every path chancellor takes from the configuration, the data, the lock, its journal, a command-line
argument or a local provider is resolved, symlinks followed and `..` collapsed, and must stay inside
the project root; a local provider's templates stay inside its template folder. A path that leads
out, also through a symlink, is a configuration error (exit 1). Files a scan finds in a kind's
folder are skipped when a symlink leads out. A build with `--set` records its values in the lock,
and a later `build --check` without them reports drift, which `explain` names. The digest records
`--set` overrides as such: a build made with `--set wrap_width=60` is reproduced only with the same
`--set`; the same value from the environment or the data file counts as drift.

Because every digest refuses floats (`0.1.0:S0003`), a float anywhere below `config/chancellor`,
such as `timeout: 0.5`, is a configuration error (exit 1) that names the key; write a whole number,
or a quoted string where the setting takes one.

## Where record data lives

Records live in the data file `chancellor.yaml`, in further files listed under
`config/chancellor/include`, or, per kind, in a data file of its own:

```yaml
config:
  chancellor:
    kinds:
      decisions:
        data: arch/data/decisions.yaml   # holds the kind's section: core and records
        folder: arch/decisions           # where the documents are written
```

A kind's data file holds that kind's section only, so it cannot also be listed under `include`. A
data file that does not exist yet means the kind has no records; this is no error and no
degradation. Documents of the kind that already exist are kept, never deleted on that basis: `build`
reports them as `orphan` or `untracked` and logs the missing path at INFO level (visible with `-v`),
and `doctor` lists the kind and its documents as notes. A misspelt path therefore loses no
documents; fix the path, or delete the documents yourself if the kind has no data any more. Moving
records between these files changes no digest. A file shared by several kinds, with a key path to
each kind's section, is planned for a later version.

## Versions and absolute IDs

The record set as a whole can carry a version, kept as data in the `meta` facet next to `_api` and
`config`:

```yaml
meta:
  chancellor:
    version: "0.1.0"
config:
  chancellor:
    versioning:
      scheme: semver              # semver, pep440, free (the default), or a provider's scheme
      absolute_id: "{version}:{id}"
```

With a scheme that checks versions (`semver`, `pep440`), chancellor checks that the record-set
version and every revision version parse under the scheme, and that a record's revision versions
increase from oldest to newest. With `free`, only the record models' own rules apply. A provider can
contribute further schemes, and a project can name one by import path (`path/to/file.py:Class`), as
for formatters and linters.

An absolute ID combines the record-set version and a record ID, `0.1.0:D0017` with the default
format. Use absolute IDs when referring to records from outside the record set, such as in code,
commit messages or other projects. Inside the record data, a bare ID (`D0017`) means the current
version; an absolute ID of the current version means the same. An absolute ID of an older version is
a historic reference: it is not checked against the current data, chancellor warns about it,
`chancellor doctor` lists every one, and templates can mark it. When the record set's version
increases, absolute IDs of the previous version become historic by themselves. An absolute ID of a
newer version than the data is invalid.

`chancellor explain` and `chancellor hash` accept absolute IDs too; for a historic one they warn and
show the current record of that ID.

Templates see the record-set version as `meta.version` and each record's absolute ID as
`absolute_id`. A change of the version or of the format rebuilds every document.

(formatter-and-linter)=

## Formatter and linter

`config/chancellor/formatter` shapes every rendered document: `builtin.mdformat` (the default, at
`wrap_width`), `builtin.none`, or a provider's type. `config/chancellor/linter` checks documents for
`lint` and `render --lint`. A linter only reports findings; it never changes a file. A tool that can
also repair is configured as a formatter for that.

The default linter `builtin.none` makes `lint` fail with "No linter set". `builtin.shell` runs a
command of the project:

```yaml
config:
  chancellor:
    linter:
      type: builtin.shell
      command: [pymarkdown, scan]   # an argv list, run without a shell
      input: paths                  # or stdin
      timeout: 60                   # whole seconds; unset waits
```

The command runs in the project root. `lint` and `render --lint` hand it the rendered document as a
hidden temporary file beside the document's own path (`.<name>.chancellor-lint<suffix>`), so a
linter configuration that applies by location applies as to the document; the file is removed
afterwards, also on failure, and the findings name the document instead. `lint --files` hands it the
given documents on disk, relative to the project root. With `input: paths`, the files to check are
appended to the command. With `input: stdin`, the command reads the file's content on stdin. Exit
status 0 means no findings, any other status means findings (exit 5). The command's stdout and
stderr together are the findings. A command that cannot be started or does not finish in time is a
configuration error (exit 1).

## Looking into problems with the data file

Chancellor reads every top-level section of the data tree. Sections it does not own, such as another
tool's kinds or a misspelled kind name, are ignored without an error. To see how each section was
read, raise the log level with `-v` (`--verbose`) before the command:

```bash
chancellor -v build --check
```

The log names every section, the provider of its kind or that it was ignored, and the files it came
from, followed by the configuration sources in the order they apply. `chancellor doctor` also lists
ignored sections.

## Supplying a root model

A project can validate its data tree with its own Pydantic root model, named in
`config/chancellor/data_model` as `path/to/file.py:Class` (relative to the project root) or
`module:Class`. Build it from the bases in `chancellor.api`, and it inherits every field and its
default: `_api`, `config`, and the configuration with all of chancellor's defaults. Declare one
field per record kind, typed with that kind's section.

For the built-in kinds the sections are ready-made:

```python
from chancellor.api import ProjectModel
from chancellor.builtin.jkrenzer.models import DecisionSection, RequirementSection


class Catalogue(ProjectModel):
    decisions: DecisionSection | None = None
    requirements: RequirementSection | None = None
```

Kinds the root model does not declare are validated by chancellor's generated models as before.
Output folders, templates and every other setting stay configurable as usual.

To change a configuration default or add a setting of your own, subclass `ChancellorConfig` and the
`ConfigTree` that holds it, and use `default_factory`:

```python
from pydantic import Field

from chancellor.api import ChancellorConfig, ConfigTree


class MyConfig(ChancellorConfig):
    wrap_width: int = 80
    team: str = Field(default="docs", description="Owning team.")


class MyConfigTree(ConfigTree):
    chancellor: MyConfig = Field(default_factory=MyConfig)


class Configured(Catalogue):
    config: MyConfigTree = Field(default_factory=MyConfigTree)
```

Defaults for a kind work the same way: `kinds = {"decisions": KindConfig(folder="docs/adr")}` in
`MyConfig` changes the decisions' folder and keeps every other setting of that kind, and a model
override set there takes the same checks as one in the data file.

Chancellor builds its configuration on top of `MyConfig`, so the added setting and any validator
take effect, appear in `chancellor schema config`, and enter the configuration digest. What the data
file sets wins over the class defaults, and the environment (`CHANCELLOR_*`) wins over both. A
record section's models must be subclasses of the kind's built-in models, so the kind's templates
keep working.

## How chancellor fingerprints code

Every piece of code a build uses is fingerprinted, so that changing it rebuilds the documents:
providers and their models, model overrides, a root model, and formatter, linter and loader types
named by import path. Any change in any fingerprint rebuilds every document, and
`chancellor explain ID` names the fingerprint that moved. The fingerprint depends on where the code
comes from:

- **An installed distribution:** its exact version string. No degradation.
- **An editable install** (`pip install -e`, `poetry install`): its version plus a digest of all its
  package's files. No degradation while every file can be hashed; a compiled extension or an
  unreadable file makes it an `editable-install` degradation. The version counts by its release part
  only: a development build's `.devN` and local `+g<commit>` segments, which dynamic versioning
  changes with every commit, are left out, because the digest already catches every code change.
  `0.1.1.dev3+g9f2c1ab` counts as `0.1.1`.
- **A file in the project, or a module no distribution owns:** a digest of its source and of every
  module it imports. No degradation.
- **Code whose imports cannot all be followed:** a digest of what could be followed, and an
  `unfingerprinted-code` degradation.

Imports are found by reading the source, never by running it: imports at module level and inside
functions alike, with the package `__init__.py` files on the way. The walk stops at the standard
library, at installed distributions (which count by their version) and at chancellor itself. An
optional import guarded by `except ImportError` that is not installed is recorded as absent, so
installing it later rebuilds. An import that cannot be resolved, or one whose name is computed at
runtime, makes the fingerprint incomplete and is reported as a degradation; `build --strict` fails
on degradations.

The renderer's own fingerprint covers chancellor's version (and its source, in an editable install),
the Python version, and the installed versions of the libraries that shape the output. So the same
digest means the same bytes from the same input; `build --strict` fails only where that cannot be
guaranteed. Files that code reads while it runs are outside every fingerprint. The lock's `renderer`
field records chancellor's version by its release part too, so committing does not make a lock
stale.

(how-chancellor-writes)=

## How chancellor writes

Every file chancellor writes into the project, documents, the snapshot and the lock, goes through
one write pipeline (`0.1.0:S0012`). A `build` that changes anything applies its changes as one
transaction:

1. It takes the write lock, `write.lock` in the state tree, holding the process ID, host, command,
   transaction ID and start time. When another process holds it, the build stops at once with exit
   7; it never waits.
2. It refuses with exit 7, before a byte is written, while an earlier transaction was interrupted,
   or when a file changed between planning and writing.
3. It records each step in a journal, `tx/<transaction id>/journal.ndjson`. Before it changes a
   file, it saves the current content in the transaction's `backup/` folder. It writes each file
   atomically: to a temporary file beside the target, flushed to disk and renamed onto it. A delete
   moves the file into the backup. Each backup is checked against the content the build planned on:
   a file edited while the build runs stops it with exit 7, the files already written rolled back
   and the edit kept. The documents and the snapshot come first, then deletes, then the lock file
   last.
4. It records the commit and releases the lock. The journals and backups of the last three
   transactions are kept.

When a step fails, the build rolls back at once: every file it changed gets its earlier content
back, files it created are removed, and it exits 6. Each file changes atomically, and the build as a
whole is all or nothing, but another program reading the files meanwhile may see a mix of old and
new ones.

The state tree is `.chancellor/` at the project root; `config/chancellor/state` moves it, inside the
root. It holds a `.gitignore` that ignores the whole folder, so your own `.gitignore` needs no
entry. Chancellor never reads data from it, and a data file, kind folder, lock or snapshot inside it
is a configuration error (exit 1).

A build that was killed, or whose roll-back failed, leaves an incomplete journal. While one exists,
`build` and `build --check` exit 7 and name the transaction, `doctor` reports it as a problem, and
the reading commands warn. `chancellor recover` settles it by rolling it back (see {doc}`cli`); run
`build` again afterwards.
