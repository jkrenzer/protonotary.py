# Configuration reference

This page lists every configuration setting protonotary reads, where it is read from, and its
default. Settings live in the data file under `config/protonotary`:

```yaml
config:
  protonotary:
    wrap_width: 100
```

`protonotary schema config` prints the full schema of the configuration, with every setting, its
default and its description, for the providers the project loads.

(project-root)=

## The project root

Protonotary first finds the data file: the path given with `--data`, else the one in the environment
variable `PROTONOTARY_DATA`, else the nearest `protonotary.yaml` from the current folder upwards. It
then finds the project root by a hierarchy:

1. A root named directly wins: `--root FOLDER`, else the environment variable `PROTONOTARY_ROOT`. A
   relative path resolves against the current folder. The search for the data file then starts at
   the current folder when it lies inside the root, else at the root, and never goes above the root;
   a data file outside the root is a configuration error (exit 1).
2. Otherwise the preference `root_discovery` decides. It is taken from `--root-discovery`, else the
   environment variable `PROTONOTARY_ROOT_DISCOVERY`, else `config/protonotary/root_discovery` in
   the main data file, else the default `data-file`:
   - `data-file`: the folder that holds the data file, whatever its name.
   - `repository`: the nearest folder, from the data file's folder upwards, that holds a
     `pyproject.toml` or a `.git`; when there is none, the data file's own folder. The nearest one
     wins, so a `pyproject.toml` above the repository does not take the root out of it.

A named root that is not an existing folder and an unknown `root_discovery` value are configuration
errors (exit 1). `root_discovery` is read from the main data file only, and `--set` cannot reach it,
because the root decides where everything else is read from; use `--root-discovery` for a single
run. Neither the preference nor a named root enters the configuration digest. `protonotary doctor`
names the root and the rule that found it.

Every path in the configuration is relative to the project root, and so are the documents, the lock,
the snapshot and the state tree, and every one must stay inside it. By default a `protonotary.yaml`
in a subfolder of a repository therefore reads and writes relative to that subfolder: with
`kinds.decisions.folder` left at its default, a `records/protonotary.yaml` writes its documents to
`records/arch/decisions/` and its lock to `records/protonotary.lock`. To read and write relative to
the repository root instead, set `root_discovery: repository` or name the root with `--root`;
`doctor` points out a `pyproject.toml` or `.git` above a `data-file` root.

(project-code-runs)=

## Opening a project runs its code

Opening a project imports the Python code it names: local providers and their models, `data_model`,
the kinds' `model` and `core_model`, and formatter, linter, loader and version-scheme types given as
`path/to/file.py:Class` or `module:Class`. Installed providers are imported too. This happens for
every command, also for those that only read, such as `hash`, `schema`, `explain` and `doctor`. Run
protonotary only on projects whose code you trust, as you would run their tests.

## Settings

- `providers`: local providers, a list of `name` and `path` ({ref}`providers`). Default: none.
- `include`: further data files or folders to merge into the data tree. Default: none.
- `loaders`: configuration loaders, highest priority first (see below). Default:
  `[builtin.data_file]`.
- `data_model`: the project's own root model, `path/to/file.py:Class` or `module:Class`
  ({ref}`root-model`). Default: none.
- `root_discovery`: how the project root is found, `data-file` or `repository`
  ({ref}`project-root`). Default: `data-file`.
- `kinds.<kind>`: per kind, its output folder, data file, templates and models ({ref}`kinds`).
  Default: the provider's.
- `wrap_width`: the width that rendered prose wraps at. Default: `100`.
- `formatter`: shapes every rendered document ({ref}`formatter-and-linter`). Default:
  `{type: builtin.mdformat}`.
- `linter`: checks documents for `lint` and `render --lint`. Default: `{type: builtin.none}`.
- `versioning.scheme`: the version scheme of the record set ({ref}`versions-and-absolute-ids`).
  Default: `free`.
- `versioning.absolute_id`: the format of an absolute record ID. Default: `{version}:{id}`.
- `lock`: the lock file. Default: `protonotary.lock`.
- `snapshot`: a file that each build writes the validated data to, as JSON. Default: none.
- `state`: the state tree, for the write lock, journals and backups ({ref}`how-protonotary-writes`).
  Default: `.protonotary`.
- `serve.max_tier`, `serve.allow_exec`, `serve.mode`: limits for the MCP server
  ({ref}`authority-tiers`). `max_tier` lowers the tier `serve` runs at to at most `read`, `propose`,
  `apply` or `admin`; `allow_exec: false` turns `--allow-exec` off; neither can raise what `serve`'s
  options grant. `mode` is the disclosure mode when neither `--mode` nor `PROTONOTARY_SERVE_MODE`
  sets one. Default: no limit, execution not turned off, no mode. Like `linter`, these settings stay
  out of the configuration digest.

`formatter` and `linter` take a mapping with `type` and the type's own settings, also when there are
none: `formatter: {type: builtin.none}`, not `formatter: builtin.none`. `loaders` takes either form.

The lock and the snapshot are files of their own. A `lock` or `snapshot` path that is the same file
as any file protonotary reads while it loads the project and plans the build is a configuration
error (exit 1) that names the setting. That covers the data files (the main one, an included one or
a kind's, also one that does not exist yet), the files a configuration loader reads, local provider
manifests, modules and templates, Python files named as `path/to/file.py:Class` (`data_model`, model
overrides, formatter, linter, loader and version-scheme types), and the files that find the project
root (`pyproject.toml`, `protonotary.yaml`, and `.git` where it is a file). A document path (one the
records plan or one the lock lists) and the other of the two outputs are refused the same way. Paths
are compared resolved and without regard to case, so a layout that collides only on a
case-insensitive file system is refused too. Protonotary checks this while it plans, before it
writes anything, also under `--check` and with `--set` values applied, and `doctor` reports it as a
problem. A mistyped path therefore cannot overwrite your data.

## Where settings come from

Settings below `config/protonotary` arrive from several sources; a higher one wins:

1. `--set KEY=VALUE` on the command line, for every command, `doctor` included, e.g.
   `protonotary --set wrap_width=80 build`. `KEY` is dotted (`kinds.decisions.folder`); `VALUE` is
   plain YAML, without tags or anchors.
2. The environment: `PROTONOTARY_WRAP_WIDTH=80`, nested keys joined with `__`.
3. The config loaders listed in `config/protonotary/loaders`, the first one highest. The default,
   `builtin.data_file`, reads the data file. A provider or an import path (`path/to/file.py:Class`)
   can add loaders, written as a type or as a mapping with `type` and the loader's own arguments.
4. A supplied root model's configuration defaults (see below), then the providers' and protonotary's
   own defaults.

`providers`, `include`, `loaders`, `data_model` and `root_discovery` are read first, from the main
data file only. Under `kinds`, each kind's settings merge field by field: a source that sets only
`kinds.decisions.folder` keeps that kind's other settings from the levels below. Every other nested
value (`formatter`, `linter`, `loaders`, `providers`, `include`) is replaced as a whole by the
highest source that sets it. Every setting enters the configuration digest, `--set` values too,
except the file-layout keys `include`, `loaders`, `snapshot`, `lock`, `state` and each kind's
`data`, which only say where data is read from, output goes or protonotary keeps its write state,
`linter`, which only reports, and `root_discovery`, which only locates the project: changing them
rebuilds nothing.

Every path protonotary takes from the configuration, the data, the lock, its journal, a command-line
argument or a local provider is resolved, symlinks followed and `..` collapsed, and must stay inside
the project root; a local provider's templates stay inside its template folder. A path that leads
out, also through a symlink, is a configuration error (exit 1). Files a scan finds in a kind's
folder are skipped when a symlink leads out. A build with `--set` records its values in the lock,
and a later `build --check` without them reports drift, which `explain` names. The digest records
`--set` overrides as such: a build made with `--set wrap_width=60` is reproduced only with the same
`--set`; the same value from the environment or the data file counts as drift.

Because every digest refuses floats (`0.1.0:S0003`), a float anywhere below `config/protonotary`,
such as `timeout: 0.5`, is a configuration error (exit 1) that names the key; write a whole number,
or a quoted string where the setting takes one.

(where-record-data-lives)=

## Where record data lives

Records live in the data file `protonotary.yaml`, in further files listed under
`config/protonotary/include`, or, per kind, in a data file of its own (`kinds.<kind>.data`, see
{ref}`kinds`):

```yaml
config:
  protonotary:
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

The data file declares its format under `_api/protonotary`: `version: "0.3.0"`, the format this
release reads, and `kind: project_records`. The file formats moved to major 0 with protonotary
0.1.0a2: a data file still declaring `"2.0.0"` and a provider manifest still declaring `1.0.0` are
refused with exit 1, naming the version to declare. A lock of an earlier format is ignored and
rewritten by the next build.

(record-identity)=

## Record identity

Every record and core document carries a `uuid` next to its `id`: a UUID in canonical form,
lowercase with hyphens, 36 characters. The ID and the document's file name may change, when records
are renumbered, a short title is reworded or the project changes its ID format; the `uuid` does not,
so the item stays recognisable as the same one.

```yaml
decisions:
  records:
    - id: D0001
      uuid: 0b7c2f4e-9d1a-4c3b-8e5f-6a7b8c9d0e1f
      title: Keep the records as data
```

- **Filling in.** You never write a `uuid` yourself. `propose`, in every form, and a plain `build`
  give each item without one a new UUID (version 4) and write it into the item's data file; any UUID
  version is accepted as input. `build --check`, `build --strict` and the agent tool `check_project`
  expect complete data and exit 2 instead, naming the commands that fill them in. `render` and
  `lint` take a record without `uuid` and render it without one; `doctor` reports each item without
  one.
- **Never edit it.** The lock records each item's `uuid` next to its ID. A `uuid` that differs from
  the one the lock recorded for the same ID, or a `uuid` removed, exits 2 with a message naming the
  `uuid` to restore; so does a record deleted and added again under the same ID with a new `uuid`.
  Changing an ID while keeping the `uuid` is an ordinary edit: the old document becomes an orphan
  and the new one is written.
- **Copying a record.** Drop the `uuid` from the copy; the next `propose` or `build` gives it its
  own. Two items sharing a `uuid`, also across files and kinds, exit 2.
- **Spelling.** Upper case, braces and `urn:uuid:` fail validation (exit 2); protonotary does not
  rewrite a value into canonical form.
- **References.** A reference field accepts a record's `uuid` besides its ID; it names the record
  that carries that `uuid`, and a `uuid` that names no record is a dangling reference. `hash`,
  `explain` and `propose --delete` take a `uuid` as well.
- **Digest and front matter.** The `uuid` is record data: it enters the record's `data_hash` and the
  document's front matter, so filling it in renders each document once more.

(kinds)=

## Kinds

A top-level section of the data tree named after a kind, such as `decisions`, holds that kind's
records; sections no kind owns are ignored. A provider declares a kind;
`config/protonotary/kinds/<kind>` sets it up for the project. Each setting is optional and falls
back to the provider's:

- `folder`: the output folder of the kind's documents, relative to the project root. Its parts and
  the documents' file names must be portable; see "File names" in {doc}`templates`.
- `data`: a file that holds the kind's section, `core` and `records` (see
  {ref}`where-record-data-lives`).
- `templates.records`, `templates.core_document`: the templates of a record's document and of the
  kind's core document, as `<provider>/<file>` ({doc}`templates`).
- `model`, `core_model`: subclasses of the provider's record and core models,
  `path/to/file.py:Class` or `module:Class`.

The built-in provider `builtin.jkrenzer` declares three kinds. Each has an alias for commands such
as `render` and `schema`, and one for its core document:

| Kind             | Default folder       | Aliases           |
| ---------------- | -------------------- | ----------------- |
| `decisions`      | `arch/decisions`     | `adr`, `adr-core` |
| `requirements`   | `arch/requirements`  | `arr`, `arr-core` |
| `specifications` | `arch/specification` | `asr`, `asr-core` |

The templates are `builtin.jkrenzer/decision.md.j2` for a decision and
`builtin.jkrenzer/decision-core.md.j2` for the decisions' core document, and likewise for the other
two kinds. Note the singular default folder of `specifications`; set `kinds.specifications.folder`
to change it.

A model override must subclass the provider's model, so the kind's templates keep working. It is
fingerprinted like all project code ({ref}`fingerprints`).

(providers)=

## Providers

Providers contribute kinds, templates, models, formatters, linters, configuration loaders and
version schemes. Protonotary loads them in this order:

1. its own, `builtin` and `builtin.jkrenzer`;

2. installed ones: distributions that register an entry point in the group `protonotary.providers`;

3. local ones, listed under `config/protonotary/providers`:

   ```yaml
   config:
     protonotary:
       providers:
         - name: local          # must match the manifest's name
           path: templates      # folder of the provider, relative to the project root
   ```

A local provider's folder holds its manifest, `protonotary-provider.yaml`:

```yaml
_api:
  version: "0.1.0"
  kind: protonotary_provider
name: local
version: 1.0.0                  # optional; without it, a degradation
templates:
  directory: my                 # its templates, relative to the provider's folder
```

The manifest can also declare `kinds`, and `formatters`, `linters`, `config_loaders` and
`version_schemes` as `name: module:Class`. A kind declared with `fields` instead of a `model` can
set `id_pattern`, the shape of its record IDs; references of that shape that name no record are then
dangling ({doc}`templates`); `protonotary schema provider` prints its schema. Contributions are
addressed as `<provider>/<name>`, such as `local/decision.md.j2`. `protonotary providers` lists the
loaded providers with their origin and fingerprint. Overriding a built-in template with a local
provider is shown in {doc}`templates`.

(versions-and-absolute-ids)=

## Versions and absolute IDs

The record set as a whole can carry a version, kept as data in the `meta` facet next to `_api` and
`config`:

```yaml
meta:
  protonotary:
    version: "0.1.0"
config:
  protonotary:
    versioning:
      scheme: semver              # semver, pep440, free (the default), or a provider's scheme
      absolute_id: "{version}:{id}"
```

With a scheme that checks versions (`semver`, `pep440`), protonotary checks that the record-set
version and every revision version parse under the scheme, and that a record's revision versions
increase from oldest to newest. With `free`, only the record models' own rules apply. A provider can
contribute further schemes, and a project can name one by import path (`path/to/file.py:Class`), as
for formatters and linters.

An absolute ID combines the record-set version and a record ID, `0.1.0:D0017` with the default
format. Use absolute IDs when referring to records from outside the record set, such as in code,
commit messages or other projects. Inside the record data, a bare ID (`D0017`) means the current
version; an absolute ID of the current version means the same. An absolute ID of an older version is
a historic reference: it is not checked against the current data, protonotary warns about it,
`protonotary doctor` lists every one, and templates can mark it. When the record set's version
increases, absolute IDs of the previous version become historic by themselves. An absolute ID of a
newer version than the data is invalid.

`protonotary explain` and `protonotary hash` accept absolute IDs too; for a historic one they warn
and show the current record of that ID.

Templates see the record-set version as `meta.version` and each record's absolute ID as
`absolute_id`. A change of the version or of the format rebuilds every document.

The format must contain the fields `{version}` and `{id}` once each, as plain fields without a
conversion (`!r`) or a format spec (`:>10`), with a separator of at least one character between
them. Any other format is a configuration error (exit 1).

(formatter-and-linter)=

## Formatter and linter

`config/protonotary/formatter` shapes every rendered document: `builtin.mdformat` (the default, at
`wrap_width`), `builtin.none`, or a provider's type. `config/protonotary/linter` checks documents
for `lint` and `render --lint`. A linter only reports findings; it never changes a file. A tool that
can also repair is configured as a formatter for that. The linter's settings are checked whenever a
project loads, by every command and `doctor` too: an unknown type or a misspelt key is a
configuration error (exit 1), even for commands that do not lint.

The default linter `builtin.none` makes `lint` fail with "No linter set". `builtin.shell` runs a
command of the project:

```yaml
config:
  protonotary:
    linter:
      type: builtin.shell
      command: [pymarkdown, scan]   # an argv list, run without a shell
      input: paths                  # or stdin
      timeout: 60                   # whole seconds; unset waits
```

The command runs in the project root. `lint` and `render --lint` hand it the rendered document as a
hidden temporary file beside the document's own path (`.<name>.protonotary-lint<suffix>`), so a
linter configuration that applies by location applies as to the document; the file is removed
afterwards, also on failure, and the findings name the document instead. `lint --files` hands it the
given documents on disk, relative to the project root. With `input: paths`, the files to check are
appended to the command. With `input: stdin`, the command reads the file's content on stdin. Exit
status 0 means no findings, any other status means findings (exit 5). The command's stdout and
stderr together are the findings. A command that cannot be started or does not finish in time is a
configuration error (exit 1).

`builtin.python` calls a Python function or class in-process instead of running a command:

```yaml
config:
  protonotary:
    linter:
      type: builtin.python
      callable: tools/lint_md.py:check   # or package.module:check
      params: {max_line: 100}            # keyword arguments, optional
```

`callable` is written like every code reference: `path/to/file.py:name`, relative to the project
root and confined to it, or `package.module:name` of an installed package. A function is called as
`check(paths, context, **params)`; a class is instantiated with `params`, and the instance is called
as `instance(paths, context)`. `paths` are the files to check, as absolute paths, the same files
`builtin.shell` gets; `context.root` is the project root. The callable must return a
`protonotary.api.LintResult`:

```python
from protonotary.api import LintResult


def check(paths, context, max_line=100):
    long = [
        f"{path.name}:{number}: line longer than {max_line}"
        for path in paths
        for number, line in enumerate(path.read_text("utf-8").splitlines(), 1)
        if len(line) > max_line
    ]
    return LintResult(problems=bool(long), output="".join(f"{line}\n" for line in long))
```

`problems` true means findings (exit 5), and `output` is the findings text. The code is imported
only when a document is linted, not when the project loads, and it runs without a timeout. What it
prints goes to stderr. A callable that cannot be imported or returns anything other than a
`LintResult` is a configuration error naming it (exit 1); so is an exception it raises, with its
message, and `-v` logs the traceback.

`builtin.shell` and `builtin.python` both execute code. An agent tool runs either only when
execution is allowed. Neither the linter setting nor the linter's code enters the configuration
digest or the lock: changing the linter rebuilds no document.

## Looking into problems with the data file

Protonotary reads every top-level section of the data tree. Sections it does not own, such as
another tool's kinds or a misspelled kind name, are ignored without an error. To see how each
section was read, raise the log level with `-v` (`--verbose`) before the command:

```bash
protonotary -v build --check
```

The log names every section, the provider of its kind or that it was ignored, and the files it came
from, followed by the configuration sources in the order they apply. `protonotary doctor` also lists
ignored sections.

(root-model)=

## Supplying a root model

A project can validate its data tree with its own Pydantic root model, named in
`config/protonotary/data_model` as `path/to/file.py:Class` (relative to the project root) or
`module:Class`. Build it from the bases in `protonotary.api`, and it inherits every field and its
default: `_api`, `config`, and the configuration with all of protonotary's defaults. Declare one
field per record kind, typed with that kind's section.

For the built-in kinds the sections are ready-made:

```python
from protonotary.api import ProjectModel
from protonotary.builtin.jkrenzer.models import DecisionSection, RequirementSection


class Catalogue(ProjectModel):
    decisions: DecisionSection | None = None
    requirements: RequirementSection | None = None
```

Kinds the root model does not declare are validated by protonotary's generated models as before.
Output folders, templates and every other setting stay configurable as usual.

To change a configuration default or add a setting of your own, subclass `ProtonotaryConfig` and the
`ConfigTree` that holds it, and use `default_factory`:

```python
from pydantic import Field

from protonotary.api import ProtonotaryConfig, ConfigTree


class MyConfig(ProtonotaryConfig):
    wrap_width: int = 80
    team: str = Field(default="docs", description="Owning team.")


class MyConfigTree(ConfigTree):
    protonotary: MyConfig = Field(default_factory=MyConfig)


class Configured(Catalogue):
    config: MyConfigTree = Field(default_factory=MyConfigTree)
```

Defaults for a kind work the same way: `kinds = {"decisions": KindConfig(folder="docs/adr")}` in
`MyConfig` changes the decisions' folder and keeps every other setting of that kind, and a model
override set there takes the same checks as one in the data file.

Protonotary builds its configuration on top of `MyConfig`, so the added setting and any validator
take effect, appear in `protonotary schema config`, and enter the configuration digest. What the
data file sets wins over the class defaults, and the environment (`PROTONOTARY_*`) wins over both. A
record section's models must be subclasses of the kind's built-in models, so the kind's templates
keep working.

(fingerprints)=

## How protonotary fingerprints code

Every piece of code a build uses is fingerprinted, so that changing it rebuilds the documents:
providers and their models, model overrides, a root model, and formatter, linter and loader types
named by import path. Any change in any fingerprint rebuilds every document, and
`protonotary explain ID` names the fingerprint that moved. The fingerprint depends on where the code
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
library, at installed distributions (which count by their version) and at protonotary itself. An
optional import guarded by `except ImportError` that is not installed is recorded as absent, so
installing it later rebuilds. An import that cannot be resolved, or one whose name is computed at
runtime, makes the fingerprint incomplete and is reported as a degradation; `build --strict` fails
on degradations.

The renderer's own fingerprint covers protonotary's version (and its source, in an editable
install), the Python version, and the installed versions of the libraries that shape the output. So
the same digest means the same bytes from the same input; `build --strict` fails only where that
cannot be guaranteed. Files that code reads while it runs are outside every fingerprint. The lock's
`renderer` field records protonotary's version by its release part too, so committing does not make
a lock stale.

(how-protonotary-writes)=

## How protonotary writes

Every file protonotary writes into the project, documents, the snapshot, the lock and data files
written back by a proposal, goes through one write pipeline (`0.1.0:S0012`). Protonotary writes
documents, the lock and the snapshot with LF line endings. A document that differs from what the
lock recorded only in its line endings, such as one that a git checkout converted to CRLF, counts as
unchanged and is not rewritten. A `build` that changes anything applies its changes as one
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

The state tree is `.protonotary/` at the project root; `config/protonotary/state` moves it, inside
the root. It holds a `.gitignore` that ignores the whole folder, so your own `.gitignore` needs no
entry. Protonotary never reads data from it, and a data file, kind folder, lock or snapshot inside
it is a configuration error (exit 1).

(proposals)=

### Proposals

`protonotary propose` stages a change instead of writing it: the change set, with the bytes it would
write, goes into `proposals/<id>/` in the state tree (`change-set.json` and the staged files below
`files/`). Its ID has the transaction ID format. Each operation records the digest of the file it
was planned against, its base. A proposal is `ready` while every base holds and `stale` once a file
changed; `apply` applies a ready proposal through the write pipeline, as one transaction, and
removes it after the commit. A stale proposal is refused with exit 7, never merged. Proposals never
expire: `proposals --discard` removes one. While proposals are pending, `build` warns about them and
names those its change makes stale.

A record proposal writes the record into the data through a YAML round trip, so comments, key order
and quoting stay where the round trip can keep them: unchanged values keep their form, a changed
value is replaced in place, and a new record is inserted in ID order with its fields in model order.
The values written are what the kind model's `model_save` returns. A data file with CRLF line
endings keeps them. When a data file does not survive the round trip unchanged, for instance a flow
mapping inside a flow list, `propose` warns that it rewrites more than the record; check the diff
with `proposals --show`.

A build that was killed, or whose roll-back failed, leaves an incomplete journal. While one exists,
`build` and `build --check` exit 7 and name the transaction, `doctor` reports it as a problem, and
the reading commands warn. `protonotary recover` settles it by rolling it back (see {doc}`cli`); run
`build` again afterwards.
