# Command-line reference

This page documents the `protonotary` command, its global options, its subcommands, what each prints
to stdout, and the exit codes they return.

## Output streams

stdout carries only a command's result, in the format given under **stdout** for each command, so
scripts can process it. Messages about progress, state, warnings and errors go to stderr; their
wording may change. The structured mode, `--json-output` and `--json-input`, delivers results,
messages and the project's write state together in one documented JSON document; see
[Structured mode](#structured-mode). `--help` prints the help to stdout.

## Global options

Global options come before the subcommand: `protonotary [OPTIONS] COMMAND [ARGS]`.

- `--data PATH`: the data file. Without it, protonotary uses `$PROTONOTARY_DATA`, else the nearest
  `protonotary.yaml` in the working directory or above, never above a named root.
- `--root FOLDER`: the project root, named directly; it wins over `--root-discovery`. Without it,
  protonotary uses `$PROTONOTARY_ROOT`. A data file outside the named root is an error (exit 1).
- `--root-discovery data-file|repository`: how the project root is found when none is named: the
  data file's folder, or the nearest folder upwards holding a `pyproject.toml` or `.git`. Without
  it, protonotary uses `$PROTONOTARY_ROOT_DISCOVERY`, else `config/protonotary/root_discovery`, else
  `data-file`. See {ref}`project-root`.
- `--set KEY=VALUE`: override a setting below `config/protonotary` for this run, for example
  `--set wrap_width=80` or `--set kinds.decisions.folder=out`. Repeatable. The value is plain YAML,
  without tags or anchors. `providers`, `include`, `loaders`, `data_model` and `root_discovery`
  cannot be set this way. Overrides enter the configuration digest, so a build with `--set` is
  reproduced only with the same `--set`.
- `-v`, `--verbose`: log the load steps to stderr, including every top-level section of the data
  tree and the configuration sources.
- `--version`: print the installed version and exit. **stdout:** the version, one line.
- `--json-output`: print one JSON envelope instead of text; see [Structured mode](#structured-mode).
- `--json-input [FILE]`: read the command and its arguments as one JSON request from `FILE`, or from
  stdin without `FILE` or for `-`; see [Structured mode](#structured-mode).

## Commands

### `protonotary render KIND INPUT [--lint]`

Validate one record and print its document to stdout; nothing is written. `KIND` is a kind name or
alias: `decisions` (`adr`), `requirements` (`arr`), `specifications` (`asr`), `adr-core`,
`arr-core`, `asr-core`, or a kind a provider contributes. `INPUT` is a YAML file with the record, or
`-` for stdin. Without a data file, the built-in defaults apply. A core document's index is
generated from the project's records of that kind. A record without `uuid` validates and renders
without one; `propose` gives it one when it enters the data (see
{ref}`record identity <record-identity>`).

- `--lint`: print the document only if it lints clean, as a safeguard. The configured linter checks
  the document as `lint` does. On findings, stdout stays empty, the findings go to stderr, and the
  command exits 5. Without a linter, it fails with a configuration error.

**stdout:** the document, or nothing under `--lint` when the linter reports problems.

### `protonotary lint KIND INPUT`, `protonotary lint --files PATH...`

Validate one record and render its document as `render` does, then run the configured linter
(`config/protonotary/linter`, see {ref}`formatter and linter <formatter-and-linter>`) on it; no
document or lock is written. The linter checks a hidden temporary file beside the document's own
path (`.<name>.protonotary-lint<suffix>`), removed afterwards, so location-based linter
configuration applies; its findings name the document. A folder the file needs is created for the
run and removed again; an existing file of that name is left alone and fails with exit 6. Findings
exit 5. Without a linter, it fails with a configuration error. Nothing of a linter run enters the
lock.

- `--files PATH...`: lint documents on disk instead, as they are, in one run of the linter. Each
  path must be a document of one of the project's kinds, by its records or by the lock; any other
  path, or a missing file, fails with a configuration error before the linter runs. The linter runs
  in the project root and gets the paths relative to it, so its findings name them that way.
  `--files` cannot be combined with `KIND INPUT`.

**stdout:** the linter's findings, its own output unchanged, only when it reports problems. Output
of a clean run goes to stderr.

### `protonotary schema NAME`

Print a JSON Schema, field descriptions included. `NAME` is a kind or alias, or `config` (the merged
configuration for the loaded providers), `data` (the root model), `provider` (a provider manifest)
or `lock` (the lock file), or `output` (the envelope of `--json-output`, with every result model in
its `$defs`).

**stdout:** the schema, as indented JSON.

### `protonotary hash [ID ...]`

Print the data hash of records, as written into their documents; all records without IDs. An ID may
be bare or absolute (`0.1.0:D0017`); for an older version, protonotary warns and shows the current
record of that ID. The same holds for `explain`.

An ID may also be a record's `uuid`.

**stdout:** one line per record, `ID<TAB>hash`.

### `protonotary build [--check] [--strict] [-q]`

Render every document whose inputs changed since the lock, and update the lock. Each document is
listed with its status: `new`, `changed`, `modified` (edited on disk, rendered again), `unchanged`,
`removed` (an orphan protonotary wrote, deleted), `orphan` (kept: edited, or not provably
protonotary's own), or `untracked` (kept: named like a document of its kind but produced by no
record; a warning).

- `--check`: write nothing; exit 3 if anything would change.
- `--strict`: exit 4 if the build has degradations, meaning the same digest could not guarantee the
  same output.
- `-q`, `--quiet`: list only documents that change.

Every record and core document needs a `uuid` (see {ref}`record identity <record-identity>`). A
plain `build` gives each item without one a new UUID and writes it into the item's data file, in the
same transaction as the documents; only the `uuid` keys are added, and a data file that the YAML
round trip cannot keep in its form is named in a `data_reformatted` warning. `--check` and
`--strict` expect complete data: an item without `uuid` makes them exit 2, writing nothing, with a
message naming up to ten items, their count and the commands that fill them in. Before anything is
filled in, a `uuid` that differs from the one the lock recorded for the same ID, or one removed,
exits 2 as well, and so do two items sharing a `uuid`.

Before anything is written, also under `--check`, the build refuses with exit 1 a lock or snapshot
path that is also a file the load reads (a data or config file, a local provider's manifest, module
or template, a Python file named as `path/to/file.py:Class`), a document path (planned, or listed in
the lock), or the other of the two. It refuses a document path that does not work on every platform
the same way (see {doc}`templates`, "File names"). A document whose bytes differ from the lock only
in CRLF line endings, as a checkout with `core.autocrlf` leaves them, counts as unchanged and keeps
its line endings.

The changes are applied as one journalled transaction (see
{ref}`how protonotary writes <how-protonotary-writes>`). Another writer holding the write lock, or
an interrupted earlier write, blocks the build with exit 7 before anything is written; an
interrupted write blocks `--check` too. An I/O failure while writing rolls the build back and exits
6; only when the roll-back fails as well does the message name `protonotary recover`.

While proposals are pending, the build warns on stderr, naming them, and names each proposal its
change makes stale (see {ref}`proposals <proposals>`).

**stdout:** one line per document, `status<TAB>path`, then `updated<TAB>path` (`stale<TAB>path`
under `--check`) when the lock changes. Warnings about untracked files, degradations and pending
proposals go to stderr.

### `protonotary propose [KIND INPUT] [--delete ID]`

Stage a change as a proposal in the state tree instead of writing it (see
{ref}`proposals <proposals>`). Nothing in the project changes; review the proposal with
`proposals --show` and write it with `apply`.

- Without arguments: stage exactly what `build` would write, data files that get missing `uuid`s,
  documents, orphan deletes, snapshot and lock.
- `KIND INPUT`: validate one record, as `render` does, write it into the data and stage the data
  file together with the documents, core index and lock that change. A record of an existing ID
  replaces it in the file it came from; a new record goes to the kind's `kinds.<kind>.data` file
  when one is set, else to the main data file, in ID order. A core kind (`adr-core`) replaces the
  kind's core. A record that replaces another and gives no `uuid` keeps the replaced record's.
- `--delete ID`: stage removing the record from its data file together with its documents. A record
  that other records still refer to is refused with exit 2; remove the references first.

Every form also gives each item without `uuid` a new one and stages its data file with the rest;
`apply` fills in nothing, it writes what the proposal staged. With nothing to change, no proposal is
staged and the command says so on stderr.

**stdout:** the proposal's ID, or nothing.

Exit codes: 0 success, also with nothing to change, 1 configuration error, an unknown ID or a core
under `--delete`, 2 a record failing its model, a dangling reference, a record others refer to or a
`uuid` that breaks the identity the lock recorded, 6 an I/O failure while staging, 7 while an
interrupted write awaits `recover`.

### `protonotary proposals [--show ID | --discard ID [--check]]`

List the pending proposals, oldest first. A proposal is `ready` while every file it changes still
has the content it was staged against, and `stale` once one does not.

- `--show ID`: print the proposal's change set as a unified diff, from the files now to the staged
  content; a file that is not UTF-8 text shows as `Binary files ... differ`.
- `--discard ID`: remove the proposal. Proposals never expire; this is the way to drop one.
- `--check` (with `--discard`): remove nothing; exit 3 if the proposal exists.

**stdout:** one line per proposal, `id<TAB>created<TAB>state<TAB>summary`; with `--show`, the diff;
with `--discard`, `discarded<TAB>id` (also under `--check`).

Exit codes: 0 success, 1 configuration error, an unknown proposal ID or `--check` without
`--discard`, 3 under `--discard --check`.

### `protonotary apply [ID] [--check]`

Apply a proposal, without `ID` the only pending one, as one journalled transaction like `build`, and
remove it. A stale proposal is refused with exit 7 and never merged: propose the change again and
discard the stale one.

- `--check`: write nothing; exit 3, since a proposal always changes something.

**stdout:** one line per file the proposal changes, `status<TAB>path` (`new`, `changed`, `removed`),
then `updated<TAB>path` (`stale<TAB>path` under `--check`) for the lock.

Exit codes: 0 success, 1 configuration error, an unknown proposal ID, or no or several pending
proposals without `ID`, 3 under `--check`, 6 an I/O failure while writing, 7 when the proposal is
stale, the write lock is held or an interrupted write awaits `recover`.

### `protonotary recover [--check] [--break-lock]`

Settle write transactions that an interruption left incomplete, such as a build that was killed. An
interrupted transaction is rolled back from its backups: each file it changed is put back, and each
file it created is removed. A file changed since the transaction wrote it is kept; its earlier
content is saved beside it as `<name>.protonotary-backup`, or as
`<name>.<transaction id>.protonotary-backup` when that name holds other content already, and
`recover` exits 1. A transaction interrupted after its commit only has its clean-up finished.
Recovery never rolls forward: run `build` again afterwards.

A journal with a damaged line cannot be settled on its own. `recover` puts back the files its
readable lines name, keeps every file it cannot account for, saves its earlier content beside it
where a sound backup exists, names each such file and exits 1; the journal stays incomplete. Check
the named files, then remove the transaction's folder below `.protonotary/tx/` to unblock writes.

A write lock left behind by a process that is gone on this host is removed. A lock that names a
running process blocks `recover` with exit 7, naming the process ID. A lock from another host blocks
it too while a journal is open, because protonotary cannot tell from here whether that process still
runs.

- `--check`: change nothing; exit 3 if recovery would do anything.
- `--break-lock`: also remove a lock that names a running process, or one from another host. Use it
  only when that process is known to be gone or to be no protonotary writer, for instance when its
  process ID was reused after a restart.

**stdout:** one line per file, `restored<TAB>path`, `removed<TAB>path` or `kept<TAB>path`, after
`unlocked<TAB>path` when the write lock goes; the same lines under `--check`. A line per transaction
goes to stderr.

Exit codes: 0 when recovery succeeded or there was nothing to do, 1 when a file was kept or a
roll-back failed or would fail, also under `--check` (the journal then stays incomplete), 3 under
`--check` when there is something to do, 7 when the write lock blocks it.

### `protonotary providers`

List the loaded providers in load order, with origin, type, fingerprint and the kinds they
contribute, followed by model overrides and the root model.

**stdout:** one line per provider, `name<TAB>origin<TAB>type<TAB>fingerprint<TAB>kinds`; model
overrides as `model:<kind>`, the root model as `data_model`.

### `protonotary explain ID`

Name the digest parts of a record's documents that moved since the lock: its data, what it reads of
other records, files, templates, the record-set version and absolute-ID format (`meta`),
configuration (including `--set` overrides), the renderer, and the providers, naming the fingerprint
that moved. A record whose ID or document name changed while it kept its `uuid` is named with the ID
and document the lock knows it by; that document is now an orphan.

**stdout:** per document, a line `path (kind, part)` followed by indented lines, one per source or
moved part.

### `protonotary doctor`

Check the project: an interrupted write or a write lock left behind, declared providers missing on
disk, links that only one side records, records nothing references, fields without description, a
wrap width that differs from the Markdown lint, orphans and stale documents, kinds whose data file
does not exist, degradations, items without `uuid` and a `uuid` that differs from the one the lock
recorded (record-data problems, exit 2). A write lock whose process still runs on this host is a
note. Its first note names the project root and the rule that found it; under
`root_discovery: data-file`, a second note names a folder above the root that holds a
`pyproject.toml` or `.git`, which `repository` would take as the root. Like every command, `doctor`
applies `--set`, `--root` and `--root-discovery`.

**stdout:** the report, one line per finding: `note: ...` for information, `problem: ...` for
problems, which set the exit code.

### `protonotary serve [--tier TIER] [--allow-exec] [--tools NAME,...] [--mode MODE]`

Start the MCP server `protonotary-records` over stdio, with the agent tools of its authority tier
(`read`, `propose`, `apply` or `admin`; default `propose`); it runs until the client closes the
connection. It needs the `[mcp]` extra and exits 1 naming it without. `--allow-exec` lets tools run
a linter that executes a program; `--tools` offers only the named tools, within the tier; `--mode`
selects how tools are disclosed: `tools`, `search`, or the experimental `code`, which needs the
`[mcp-code]` extra and cannot be combined with `--allow-exec`. Without `--tier` and `--mode`,
`PROTONOTARY_SERVE_TIER` and `PROTONOTARY_SERVE_MODE` apply; `config/protonotary/serve` can only
lower what they grant. The page {doc}`mcp-server` describes the tiers, the tools and their results.

**stdout:** the MCP protocol channel; logs and warnings go to stderr. Exit codes: 0 when the client
closes the connection, 1 for a missing extra, an invalid option or environment value, an unknown
tool name, or `--mode code` with `--allow-exec`.

(structured-mode)=

## Structured mode

The global options `--json-output` and `--json-input` serve scripts and agents. They come before the
command, like every global option. `serve` takes neither; it exits 1.

### Output envelope

With `--json-output`, stdout carries exactly one JSON document, UTF-8, on one line, followed by a
line feed. stderr stays empty, except for output before the options are parsed or a crash of the
Python interpreter. The exit code is the same as without the option. `protonotary schema output`
prints the envelope's JSON Schema; the result models are provisional until 0.1.0.

```json
{"v": 1, "command": "build", "exit": 3, "name": "drift",
 "result": {"checked": true, "documents": [{"status": "changed", "path": "arch/decisions/D0001-x.md"}],
            "lock": {"status": "stale", "path": "protonotary.lock"}, "degradations": [],
            "transaction": null},
 "messages": [],
 "state": {"incomplete_transactions": [], "write_lock": null, "pending_proposals": 0},
 "error": {"exit": 3, "name": "drift", "message": "`--check` found drift", "details": {}}}
```

- `v`: the format version, 1.
- `command`: the command run, `version` for `--version`; null when none was named.
- `exit`, `name`: the exit code and its name in lower case (`success`, `config`, `input`, `drift`,
  `degraded`, `lint`, `internal`, `blocked`).
- `result`: the command's result, the same structure an agent tool returns; null when the command
  failed before it had one. `render --lint` that fails linting still carries the document in
  `result.markdown` and the linter's outcome in `result.lint`, and exits 5.
- `messages`: what text mode prints on stderr, in order, each `{level, code, path, text}`: `level`
  is `info`, `warning`, `degradation` or `error`; `code` is one of the codes below; `path` names the
  file a message is about, or is null; `text` is the line text mode prints. Two things text mode
  prints on stderr have fields of their own instead: the error line is `error`, and the linter's
  output is `result.lint.output`.
- `state`: the project's write state after the command: `incomplete_transactions` (each
  `{tx, state, started}`), `write_lock` (`{pid, host, command, tx, started}` of its holder, or null)
  and `pending_proposals` (a count). Null when the project did not load.
- `error`: null with exit 0. Otherwise `{exit, name, message, details}`: for a failure, its message
  (an internal error has the traceback in `details.traceback`); for a finding such as drift or lint
  problems, where `result` is set, the exit code's meaning.

### Message codes

| Code                 | Level   | Meaning                                                       |
| -------------------- | ------- | ------------------------------------------------------------- |
| `untracked`          | warning | `build`: a document-like file that no record produces         |
| `pending_proposals`  | warning | `build`, `apply`: proposals are pending                       |
| `made_stale`         | warning | `build`, `apply`: a proposal made, or to be made, stale       |
| `interrupted_write`  | warning | An interrupted write awaits `recover` (reading commands)      |
| `staged`             | info    | `propose`: the proposal staged                                |
| `nothing_to_propose` | info    | `propose`: nothing would change; no proposal staged           |
| `data_reformatted`   | warning | `propose`, `build`: a data file changes beyond the record(s)  |
| `uuids_filled`       | info    | `propose`, `build`: items given a `uuid` and their data files |
| `settled`            | info    | `recover`: a transaction settled, or to settle                |
| `kept`               | warning | `recover`: a file changed since the transaction, kept         |
| `settle_failed`      | error   | `recover`: a transaction could not be settled                 |
| `stale_lock`         | info    | `recover`: the stale write lock removed, or to remove         |
| `nothing_to_recover` | info    | `recover`: nothing to do                                      |
| `historic_reference` | warning | A reference to an earlier version of the record set           |
| `override`           | info    | A `--set` value applied                                       |
| `log`                | info    | A log line of `--verbose`                                     |
| `stdout`             | info    | Other text that reached stdout, such as `--help`              |
| `stderr`             | info    | Other text that reached stderr, such as a linter's print      |

A `degradation` message has the degradation's own code, such as `editable-install`, as `build` lists
it on stderr.

### Input request

With `--json-input`, the command comes from a JSON request instead of the command line; giving a
command or arguments on the command line as well is a usage error. Global options such as `--data`
may still precede `--json-input`, but `--data` and `options.data` together are a usage error.

```json
{"v": 1, "command": "propose", "args": {"kind": "adr", "record": {"id": "D0054", "title": "..."}},
 "options": {"data": "protonotary.yaml", "set": {"wrap_width": 100}, "verbose": false}}
```

- `command`: a command name as on the command line, or `version`.
- `args`: the command's arguments and options by the names of the agent tools: `kind`, `record` (the
  record inline, instead of an INPUT file), `lint` and `files` for `render` and `lint`; `name` for
  `schema`; `ids` for `hash`; `check`, `strict` and `quiet` for `build`; `delete` for `propose`;
  `show`, `discard` and `check` for `proposals`; `id` and `check` for `apply`; `id` for `explain`;
  `check` and `break_lock` for `recover`. Flags are booleans, `ids` and `files` lists of strings.
- `options`: `data`, `set` (one entry per setting: a dotted key and a plain value) and `verbose`.

An invalid request, an unknown command or argument, or a value of the wrong type exits 1.
`--json-input` says nothing about the output: without `--json-output` the command prints text; with
it, both directions are JSON.

## Exit codes

| Code | Meaning                                                                           |
| ---- | --------------------------------------------------------------------------------- |
| 0    | Success                                                                           |
| 1    | Configuration error, including no linter set under `lint` and command-line misuse |
| 2    | Input invalid: duplicate IDs, dangling references, a record failing its model     |
| 3    | `--check` found drift                                                             |
| 4    | `--strict` found degradations                                                     |
| 5    | The linter reported problems                                                      |
| 6    | Internal error, including an I/O failure while writing                            |
| 7    | Write blocked, nothing written: lock held, write interrupted, or a file changed   |

Exit 2 also covers record identity: an item without `uuid` under `build --check` or
`build --strict`, and a `uuid` changed, removed or shared. Each command's `--help` lists the codes
it can return. `doctor` exits 1 for problems that need action and 2 for problems in the record data.

Faults on the user's side are configuration errors (1), never internal errors (6), and come with a
short message naming the file or template, without a traceback: a data file, `render` or `lint`
INPUT or template that is not UTF-8 text; Python code named by `module:Class` or
`path/to/file.py:Class` that fails while it is imported; a template that fails while rendering (see
{doc}`templates`); linter or formatter arguments its type refuses, checked by every command that
loads the project. A lock that is not UTF-8 is not an error: it is ignored and rewritten, like any
lock that cannot be read. Exit 6 is left for protonotary's own faults and I/O failures while
writing.
