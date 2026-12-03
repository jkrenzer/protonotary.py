"""Command line interface.

Every command returns a code from the exit-code table in `protonotary.errors` (0.1.0:D0010); the
table is printed in the help, and each command's help names the codes it can return.
Command-line misuse is a configuration error (1), so it cannot be mistaken for invalid
input (2).

stdout carries only a command's result, as `docs/user/cli.md` documents it per command, so
scripts can process it; progress, state, warnings and errors go to stderr. With `--json-output`
a command hands its result and messages to the structured run instead, which prints them as one
JSON envelope (0.1.0:S0014); `--json-input` reads the command line as a JSON request.
"""

import importlib.util
import json
import logging
import os
import sys
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

import typer

from . import __version__, ops, structured
from .build import run as run_build
from .config import parse_overrides
from .errors import (
    EXIT_CODE_HELP,
    ConfigError,
    ExitCode,
    ProtonotaryError,
    ResultCode,
    not_utf8,
)
from .ops import SchemaTarget, tools
from .paths import RootOptions
from .project import Project
from .results import BuildReport, ErrorInfo, Message, MessageLevel, Result, VersionInfo
from .yamlio import parse as parse_yaml

EPILOG = "\b\nExit codes:\n" + EXIT_CODE_HELP

app = typer.Typer(
    name="protonotary",
    help=(
        "Generate documents from the project data tree: validate records against their "
        "models, render them with their kind's templates and keep them in step with the "
        "data, incrementally."
    ),
    epilog=EPILOG,
    no_args_is_help=True,
    add_completion=False,
    rich_markup_mode=None,
    pretty_exceptions_enable=False,
)

DataOption = Annotated[
    Path | None,
    typer.Option(
        "--data",
        help="Data file; default: $PROTONOTARY_DATA, else the nearest protonotary.yaml upwards.",
        show_default=False,
    ),
]

RootOption = Annotated[
    Path | None,
    typer.Option(
        "--root",
        help="Project root, named directly; default: $PROTONOTARY_ROOT, else found by "
        "--root-discovery.",
        show_default=False,
    ),
]

RootDiscoveryOption = Annotated[
    str | None,
    typer.Option(
        "--root-discovery",
        metavar="data-file|repository",
        help="How the root is found: the data file's folder, or the nearest folder upwards "
        "with a pyproject.toml or .git; default: $PROTONOTARY_ROOT_DISCOVERY, else "
        "config/protonotary/root_discovery, else data-file.",
        show_default=False,
    ),
]


__all__ = ["SchemaTarget", "app", "main", "run"]


_LOG_CODES = {
    "protonotary.references": "historic_reference",
    "protonotary.overrides": "override",
}
"""Message codes of the loggers shown without `-v`; every other logger's records are `log`."""


def _level(number: int) -> MessageLevel:
    if number >= logging.ERROR:
        return "error"
    return "warning" if number >= logging.WARNING else "info"


class _StderrHandler(logging.StreamHandler):  # type: ignore[type-arg]
    """Writes to whatever `sys.stderr` is when a record is emitted; in the structured mode,
    hands the line to the run as a message instead."""

    def __init__(self) -> None:
        super().__init__()

    @property  # type: ignore[override]
    def stream(self) -> Any:
        return sys.stderr

    @stream.setter
    def stream(self, value: Any) -> None:
        del value

    def emit(self, record: logging.LogRecord) -> None:
        active = structured.collecting()
        if active is None:
            super().emit(record)
            return
        try:
            text = self.format(record)
        except Exception:  # pylint: disable=broad-exception-caught
            self.handleError(record)
            return
        active.messages.append(
            Message(
                level=_level(record.levelno),
                code=_LOG_CODES.get(record.name, "log"),
                text=text,
            )
        )


def _show_on_stderr(name: str, level: int, form: str) -> None:
    """Show a logger's records on stderr from `level` up, also without `-v`."""
    target = logging.getLogger(name)
    if not any(isinstance(h, _StderrHandler) for h in target.handlers):
        handler = _StderrHandler()
        handler.setFormatter(logging.Formatter(form))
        target.addHandler(handler)
        target.propagate = False
    target.setLevel(level)


def _show_version(value: bool) -> None:
    if value:
        active = structured.collecting()
        if active is None:
            typer.echo(__version__)
        else:
            active.command = "version"
            active.result = VersionInfo(version=__version__)
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def main_callback(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    ctx: typer.Context,
    data: DataOption = None,
    root: RootOption = None,
    root_discovery: RootDiscoveryOption = None,
    settings: Annotated[
        list[str] | None,
        typer.Option(
            "--set",
            metavar="KEY=VALUE",
            help=(
                "Override a setting below config/protonotary for this run, e.g. "
                "--set wrap_width=80; repeatable. The value is plain YAML. It enters the "
                "configuration digest, so a later --check without it reports drift."
            ),
        ),
    ] = None,
    verbose: Annotated[
        bool, typer.Option("--verbose", "-v", help="Log the load steps to stderr.")
    ] = False,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_show_version,
            is_eager=True,
            help="Show version and exit.",
        ),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option(
            "--json-output",
            help="Print one JSON document instead of text: the result, the messages, the "
            "project's write state and the error; stderr stays empty. Its JSON Schema: "
            "schema output.",
        ),
    ] = False,
    json_input: Annotated[
        str | None,
        typer.Option(
            "--json-input",
            metavar="[FILE]",
            show_default=False,
            help="Read the command and its arguments as one JSON request from FILE, or from "
            "stdin without FILE or for '-', instead of from the command line.",
        ),
    ] = None,
) -> None:
    """Protonotary: documents from the project data tree."""
    # `main` takes the structured mode's options off the command line; they are declared
    # here for the help only.
    del version, json_output, json_input
    active = structured.current()
    if active is not None and ctx.invoked_subcommand is not None:
        active.command = ctx.invoked_subcommand
    if verbose:
        logging.basicConfig(
            level=logging.DEBUG,
            handlers=[_StderrHandler()],
            format="%(name)s: %(message)s",
        )
    overrides = parse_overrides(settings or [])
    if overrides:
        _show_on_stderr("protonotary.overrides", logging.INFO, "%(name)s: %(message)s")
    _show_on_stderr("protonotary.references", logging.WARNING, "warning: %(message)s")
    ctx.obj = {
        "data": data,
        "overrides": overrides,
        "root": RootOptions(root=root, discovery=root_discovery),
    }


def _data(ctx: typer.Context) -> Path | None:
    return (ctx.obj or {}).get("data")


def _root(ctx: typer.Context) -> RootOptions | None:
    return (ctx.obj or {}).get("root")


def _load(
    ctx: typer.Context, *, require_data: bool = True, reading: bool = True
) -> Project:
    """The project for a command, with the run's `--set` overrides applied. A `reading`
    command warns while an interrupted write awaits `recover` (0.1.0:S0012); writing
    commands refuse instead."""
    project = Project.load(
        _data(ctx),
        require_data=require_data,
        overrides=(ctx.obj or {}).get("overrides"),
        root=_root(ctx),
    )
    _loaded(project)
    if reading:
        for message in ops.interrupted(project):
            _say(message)
    return project


def _loaded(project: Project) -> None:
    """Note the project for the structured mode's state block."""
    active = structured.current()
    if active is not None:
        active.project = project


def _say(message: Message) -> None:
    """Print a message on stderr, or hand it to the structured run."""
    active = structured.collecting()
    if active is None:
        typer.echo(message.text, err=True)
    else:
        active.messages.append(message)


def _finish(result: Result) -> None:
    """Print the result's messages to stderr and end with its exit code."""
    for message in result.messages:
        _say(message)
    if result.exit_code:
        raise ResultCode(result.exit_code)


def _deliver(result: Result, show: Callable[[], None]) -> None:
    """Print a command's result with `show`, then its messages, and end with its exit code;
    in the structured mode, hand all of it to the run instead (0.1.0:S0014)."""
    active = structured.collecting()
    if active is None:
        show()
    else:
        active.result = result
    _finish(result)


def _read_input(source: Path) -> Any:
    active = structured.current()
    if active is not None and active.json_input is not None and str(source) == "-":
        return active.record  # the request carries the record; stdin held the request
    name = "stdin" if str(source) == "-" else str(source)
    try:
        text = sys.stdin.read() if name == "stdin" else source.read_text("utf-8")
    except OSError as exc:
        raise ConfigError(f"{source}: {exc.strerror or exc}") from exc
    except UnicodeDecodeError as exc:
        raise ConfigError(not_utf8(name, exc)) from exc
    return parse_yaml(text, name)


def _record_input(project: Project, kind: str, source: Path) -> Any:
    """The record data for `kind` from `source`; an unknown kind fails before the input is
    read."""
    project.registry.lookup(kind)
    return _read_input(source)


KindArgument = Annotated[
    str,
    typer.Argument(
        help="Kind or alias: decisions (adr), requirements (arr), specifications (asr), "
        "adr-core, arr-core, asr-core, or a provider's kind."
    ),
]
InputArgument = Annotated[
    Path,
    typer.Argument(
        metavar="INPUT", help="YAML mapping with the record; '-' reads stdin."
    ),
]


def _echo_raw(text: str, *, err: bool = False) -> None:
    """Print `text` as it is, ending it with a newline if it lacks one."""
    if text:
        typer.echo(text, nl=not text.endswith("\n"), err=err)


@app.command("render", epilog=EPILOG)
def render_command(
    ctx: typer.Context,
    kind: KindArgument,
    source: InputArgument,
    lint_document: Annotated[
        bool,
        typer.Option(
            "--lint",
            help="Print the document only if the configured linter finds nothing; "
            "otherwise print the findings to stderr and exit 5.",
        ),
    ] = False,
) -> None:
    """Validate one record and print its document to stdout; nothing is written.

    Without a data file the built-in defaults apply. A core document's index is generated
    from the project's records of that kind, if a project is found. With --lint, the
    configured linter checks the document in a hidden temporary file beside the document's
    path, removed afterwards, and stdout carries the document or nothing.

    Exit codes: 0 success, 1 configuration error (including no linter set under --lint),
    2 invalid input, 5 the linter reported problems, 6 internal error.
    """
    project = _load(ctx, require_data=False)
    rendered = ops.render(
        project, kind, _record_input(project, kind, source), lint=lint_document
    )

    def show() -> None:
        if rendered.lint is not None:
            _echo_raw(rendered.lint.output, err=True)
        if not rendered.exit_code:  # the document only if it lints clean (0.1.0:D0048)
            typer.echo(rendered.markdown, nl=False)

    _deliver(rendered, show)


@app.command(epilog=EPILOG)
def lint(
    ctx: typer.Context,
    kind: Annotated[
        str | None,
        typer.Argument(
            metavar="KIND",
            show_default=False,
            help="Kind or alias, as for render; not with --files.",
        ),
    ] = None,
    source: Annotated[
        Path | None,
        typer.Argument(
            metavar="INPUT",
            show_default=False,
            help="YAML mapping with the record; '-' reads stdin; not with --files.",
        ),
    ] = None,
    files: Annotated[
        list[Path] | None,
        typer.Option(
            "--files",
            metavar="PATH",
            show_default=False,
            help="Lint these documents on disk instead; each must be a document of a kind, "
            "by the project's records or its lock. Repeatable; further paths may follow.",
        ),
    ] = None,
    more: Annotated[
        list[Path] | None,
        typer.Argument(metavar="PATH", hidden=True, show_default=False),
    ] = None,
) -> None:
    """Lint one record's document, rendered like render, or documents on disk with --files,
    and print the findings to stdout.

    Without --files, the record is validated and rendered as by render; the configured linter
    (config/protonotary/linter) checks the document in a hidden temporary file beside the
    document's path, removed afterwards; findings name the document. With --files PATH...,
    it checks those files where they are; each must be a document of one of the project's
    kinds, by its records or its lock. No document or lock is written.
    stdout carries the linter's output only when it reports problems; a clean run's output
    goes to stderr.

    Exit codes: 0 no problems, 1 configuration error (including no linter set, --files with
    KIND INPUT, or a path that is no document of a kind), 2 invalid input, 5 the linter
    reported problems, 6 internal error.
    """
    if files:
        project = _load(ctx)
        if kind in project.registry.names():
            raise ConfigError("lint takes KIND INPUT or --files PATH..., not both")
        # Click options take one value each, so further paths arrive as the positionals.
        rest = [Path(a) for a in (kind, source) if a is not None]
        result = ops.lint_files(project, [*files, *rest, *(more or [])])
    else:
        if kind is None or source is None or more:
            raise ConfigError("lint takes KIND INPUT, or --files PATH...")
        project = _load(ctx, require_data=False)
        result = ops.lint_record(project, kind, _record_input(project, kind, source))
    _deliver(
        result, lambda: _echo_raw(result.lint.output, err=not result.lint.problems)
    )


@app.command(epilog=EPILOG)
def schema(
    ctx: typer.Context,
    name: Annotated[
        str,
        typer.Argument(
            help="A kind or alias, or: config (merged configuration), data (the record "
            "sections), provider (a provider manifest), lock (the lock file), output (the "
            "--json-output envelope with every result)."
        ),
    ],
) -> None:
    """Print a JSON Schema, field descriptions included, for the resolved provider set.

    stdout carries the schema, as indented JSON.

    Exit codes: 0 success, 1 configuration error or unknown name, 6 internal error.
    """
    result = ops.schema(_load(ctx, require_data=False), name)
    _deliver(
        result,
        lambda: typer.echo(
            json.dumps(result.json_schema, indent=2, ensure_ascii=False)
        ),
    )


@app.command("hash", epilog=EPILOG)
def hash_command(
    ctx: typer.Context,
    ids: Annotated[
        list[str] | None, typer.Argument(help="Record IDs; default: all.")
    ] = None,
) -> None:
    """Print the data hash of records, as written into their documents.

    stdout carries one line per record, `ID<TAB>hash`.

    Exit codes: 0 success, 1 configuration error or unknown ID, 2 invalid input,
    6 internal error.
    """
    result = ops.hash_records(_load(ctx), ids or ())

    def show() -> None:
        for entry in result.hashes:
            typer.echo(f"{entry.id}\t{entry.data_hash}")

    _deliver(result, show)


@app.command(epilog=EPILOG)
def build(
    ctx: typer.Context,
    check: Annotated[
        bool,
        typer.Option("--check", help="Write nothing; exit 3 if anything would change."),
    ] = False,
    strict: Annotated[
        bool, typer.Option("--strict", help="Exit 4 if the build has degradations.")
    ] = False,
    quiet: Annotated[
        bool, typer.Option("--quiet", "-q", help="List only documents that change.")
    ] = False,
) -> None:
    """Render every document whose inputs changed since the lock, and update the lock.

    Each document is listed as new, changed, modified (edited on disk), unchanged, removed
    (orphan deleted), orphan (kept: edited on disk, or listed only by an unusable lock) or
    untracked (kept: named like a document of its folder, known to no record or lock; a
    warning, not drift).

    Writes go through one journalled transaction; another writer or an interrupted earlier
    write blocks it before a byte is written.

    stdout carries one line per document, `status<TAB>path`, then `updated<TAB>path`
    (`stale<TAB>path` under --check) when the lock changes. Warnings about untracked files
    and degradations go to stderr.

    Items without uuid get one, written into their data files in the same transaction;
    --check and --strict expect complete data and exit 2 instead.

    Exit codes: 0 success, 1 configuration error, 2 invalid input (also an item without
    uuid under --check or --strict, or a uuid the lock knows otherwise), 3 drift found by
    --check, 4 degradations under --strict, 6 internal error or I/O failure while writing,
    7 write blocked (also under --check while an interrupted write awaits `recover`).
    """
    project = _load(ctx, reading=False)
    # `ops.build`, with the run looked up here so a test can replace it
    built = run_build(project, check=check, strict=strict)
    result = ops.build_report(project, built, check=check, strict=strict)
    _deliver(result, lambda: _print_statuses(result, quiet=quiet))


def _print_statuses(result: BuildReport, *, quiet: bool = False) -> None:
    """`status<TAB>path` per document, then the lock's line when it changes (0.1.0:D0049)."""
    for document in result.documents:
        if not (quiet and document.status == "unchanged"):
            typer.echo(f"{document.status}\t{document.path}")
    if result.lock.status != "unchanged":
        typer.echo(f"{result.lock.status}\t{result.lock.path}")


@app.command(epilog=EPILOG)
def propose(
    ctx: typer.Context,
    kind: Annotated[
        str | None,
        typer.Argument(
            metavar="KIND",
            show_default=False,
            help="Kind or alias, as for render; with INPUT, propose that record.",
        ),
    ] = None,
    source: Annotated[
        Path | None,
        typer.Argument(
            metavar="INPUT",
            show_default=False,
            help="YAML mapping with the record; '-' reads stdin.",
        ),
    ] = None,
    delete: Annotated[
        str | None,
        typer.Option(
            "--delete",
            metavar="ID",
            show_default=False,
            help="Propose removing this record, with its documents.",
        ),
    ] = None,
) -> None:
    """Stage a change as a proposal in the state tree, for review with `proposals --show`
    and `apply`; nothing in the project is written.

    Without arguments, it stages exactly what build would write. With KIND INPUT, it
    validates one record, writes it into the data (replacing the record of its ID, or the
    kind's core; a changed record goes back to its file, a new one to the kind's data file,
    else the main data file) and stages the data file with the documents, core index and lock
    it changes. With --delete ID, it stages removing the record from its data file together
    with its documents. Proposals never expire; build warns while they are pending.

    stdout carries the proposal's ID, or nothing when nothing would change.

    Exit codes: 0 success, also with nothing to change, 1 configuration error or unknown ID,
    2 invalid input (a record failing its model, a dangling reference, a record others still
    refer to), 6 internal error or I/O failure while staging, 7 an interrupted write awaits
    `recover`.
    """
    project = _load(ctx, reading=False)
    if delete is not None:
        if kind is not None or source is not None:
            raise ConfigError("propose takes KIND INPUT or --delete ID, not both")
        result = ops.propose_delete(project, delete)
    elif kind is not None:
        if source is None:
            raise ConfigError("propose KIND needs INPUT, the record; '-' reads stdin")
        result = ops.propose_record(project, kind, _record_input(project, kind, source))
    else:
        result = ops.propose_build(project)

    def show() -> None:
        if result.proposal is not None:
            typer.echo(result.proposal.id)

    _deliver(result, show)


@app.command("proposals", epilog=EPILOG)
def proposals_command(
    ctx: typer.Context,
    show: Annotated[
        str | None,
        typer.Option(
            "--show",
            metavar="ID",
            show_default=False,
            help="Print the proposal's change set as a unified diff.",
        ),
    ] = None,
    discard: Annotated[
        str | None,
        typer.Option(
            "--discard",
            metavar="ID",
            show_default=False,
            help="Remove the proposal.",
        ),
    ] = None,
    check: Annotated[
        bool,
        typer.Option(
            "--check", help="With --discard: remove nothing; exit 3 if it would."
        ),
    ] = False,
) -> None:
    """List, show or discard the pending proposals.

    A proposal is ready while every file it changes still has the content it was staged
    against, and stale once one does not; apply refuses a stale proposal.

    stdout carries one line per proposal, `id<TAB>created<TAB>state<TAB>summary`, oldest
    first, where state is ready or stale; with --show, the unified diff of its files, from
    the files now to the staged content; with --discard, `discarded<TAB>id` (also under
    --check).

    Exit codes: 0 success, 1 configuration error, unknown proposal ID or --check without
    --discard, 3 --discard --check found the proposal, 6 internal error or I/O failure.
    """
    if show is not None and discard is not None:
        raise ConfigError("proposals takes --show ID or --discard ID, not both")
    if check and discard is None:
        raise ConfigError("--check goes with --discard ID")
    project = _load(ctx)
    if discard is not None:
        result = ops.discard_proposal(project, discard, check=check)
        _deliver(result, lambda: typer.echo(f"discarded\t{discard}"))
    elif show is not None:
        detail = ops.show_proposal(project, show)

        def show_diffs() -> None:
            for diff in detail.diffs:
                if diff.diff is None:
                    typer.echo(f"Binary files a/{diff.path} and b/{diff.path} differ")
                else:
                    typer.echo(diff.diff, nl=False)

        _deliver(detail, show_diffs)
    else:
        listed = ops.list_proposals(project)

        def show_list() -> None:
            for item in listed.proposals:
                typer.echo(f"{item.id}\t{item.created}\t{item.state}\t{item.summary}")

        _deliver(listed, show_list)


@app.command("apply", epilog=EPILOG)
def apply_command(
    ctx: typer.Context,
    proposal_id: Annotated[
        str | None,
        typer.Argument(
            metavar="ID",
            show_default=False,
            help="The proposal; default: the only pending one.",
        ),
    ] = None,
    check: Annotated[
        bool,
        typer.Option("--check", help="Write nothing; exit 3 if anything would change."),
    ] = False,
) -> None:
    """Apply a proposal while every file it changes still has the content it was staged
    against, as one journalled transaction, and remove it.

    Without ID it applies the only pending proposal. A stale proposal is refused, never
    merged: propose the change again.

    stdout carries one line per file the proposal changes, `status<TAB>path` (new, changed,
    removed), then `updated<TAB>path` (`stale<TAB>path` under --check) for the lock.

    Exit codes: 0 success, 1 configuration error, unknown proposal ID, or no or several
    pending proposals without ID, 3 changes found by --check, 6 internal error or I/O failure
    while writing, 7 write blocked: the proposal is stale, another writer holds the write
    lock, or an interrupted write awaits `recover`.
    """
    result = ops.apply(_load(ctx, reading=False), proposal_id, check=check)
    _deliver(result, lambda: _print_statuses(result))


@app.command(epilog=EPILOG)
def recover(
    ctx: typer.Context,
    check: Annotated[
        bool,
        typer.Option(
            "--check", help="Change nothing; exit 3 if recovery would do anything."
        ),
    ] = False,
    break_lock: Annotated[
        bool,
        typer.Option(
            "--break-lock",
            help="Also remove a write lock that names a running process, or a process on "
            "another host while a journal is open. Only when that process is known to be "
            "gone or to be no protonotary writer.",
        ),
    ] = False,
) -> None:
    """Settle write transactions that an interruption left incomplete, by rolling them back.

    Each file an interrupted transaction changed is put back from its backup, and a file it
    created is removed. A file changed since the transaction wrote it is kept, and its
    earlier content saved beside it as <name>.protonotary-backup (<name>.<transaction
    id>.protonotary-backup when that exists with other content). A journal with damaged lines
    is rolled back as far as its readable lines go; files it cannot account for are kept and
    named, and its journal stays incomplete. A transaction interrupted after its commit only
    has its clean-up finished. A write lock whose process is gone is removed. Nothing is
    rolled forward: run build again afterwards.

    stdout carries one line per file, `restored<TAB>path`, `removed<TAB>path` or
    `kept<TAB>path`, after `unlocked<TAB>path` when the write lock goes; the same lines under
    --check. A line per transaction goes to stderr.

    Exit codes: 0 success, also with nothing to do, 1 configuration error, a file kept or a
    roll-back failed (also under --check, when it would fail), 3 recovery to do under
    --check, 6 internal error or I/O failure, 7 write lock held by a running process, or from
    another host, without --break-lock.
    """
    result = ops.recover(_load(ctx, reading=False), check=check, break_lock=break_lock)

    def show() -> None:
        if result.lock is not None:
            typer.echo(f"unlocked\t{result.lock_path}")
        for settlement in result.transactions:
            for step in settlement.steps:
                typer.echo(f"{step.action}\t{step.path}")

    _deliver(result, show)


@app.command(epilog=EPILOG)
def providers(ctx: typer.Context) -> None:
    """List the loaded providers in load order: name, origin, type, fingerprint, kinds.

    stdout carries one line per provider, `name<TAB>origin<TAB>type<TAB>fingerprint<TAB>kinds`;
    model overrides as `model:<kind>`, the root model as `data_model`.

    Exit codes: 0 success, 1 configuration error, 2 invalid input, 6 internal error.
    """
    result = ops.providers(_load(ctx, require_data=False))

    def show() -> None:
        for p in result.providers:
            kinds = ", ".join(p.kinds) or "-"
            typer.echo(f"{p.name}\t{p.origin}\t{p.type}\t{p.fingerprint}\t{kinds}")
        for o in result.model_overrides:
            typer.echo(
                f"model:{o.kind}\t{', '.join(o.origins)}\tcode\t{o.fingerprint}\t"
                f"{', '.join(o.references)}"
            )
        if result.data_model is not None:
            info = result.data_model
            typer.echo(
                f"data_model\t{info.origin}\tcode\t{info.fingerprint}\t{info.reference}"
            )

    _deliver(result, show)


@app.command(epilog=EPILOG)
def explain(
    ctx: typer.Context,
    record_id: Annotated[str, typer.Argument(metavar="ID", help="Record ID.")],
) -> None:
    """Name the digest parts of a record's documents that moved since the lock.

    Parts: data, refs, files, templates, meta, config, api, providers.

    stdout carries, per document, a line `path (kind, part)` followed by indented lines, one
    per source or moved part.

    Exit codes: 0 success, 1 configuration error or unknown ID, 2 invalid input,
    6 internal error.
    """
    result = ops.explain(_load(ctx), record_id)

    def show() -> None:
        for line in result.lines:
            typer.echo(line)

    _deliver(result, show)


@app.command(epilog=EPILOG)
def doctor(ctx: typer.Context) -> None:
    """Check the project: declared providers, sections, wrap width, outputs, degradations.

    The report goes to stdout: one line per finding, `note: ...` or `problem: ...`.

    Exit codes: 0 no problems (notes may be printed), 1 configuration problems, 2 record data
    problems (such as one-sided links) and no configuration problems, 6 internal error.
    """
    report = ops.doctor(
        _data(ctx),
        overrides=(ctx.obj or {}).get("overrides"),
        root=_root(ctx),
        loaded=_loaded,
    )

    def show() -> None:
        for note in report.notes:
            typer.echo(f"note: {note}")
        for problem in [*report.problems, *report.input_problems]:
            typer.echo(f"problem: {problem}")

    _deliver(report, show)


MCP_EXTRA_HINT = (
    "serve needs the [mcp] extra, which brings fastmcp: pip install 'protonotary[mcp]'"
)


@app.command("serve", epilog=EPILOG)
def serve_command(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    ctx: typer.Context,
    tier: Annotated[
        str | None,
        typer.Option(
            "--tier",
            metavar="read|propose|apply|admin",
            show_default=False,
            help="The authority the agent gets: read only reads; propose also stages "
            "proposals; apply also writes the project; admin also discards proposals. "
            "Default: $PROTONOTARY_SERVE_TIER, else propose.",
        ),
    ] = None,
    allow_exec: Annotated[
        bool,
        typer.Option(
            "--allow-exec",
            help="Let tools run a configured linter that executes a program "
            "(builtin.shell, builtin.python); in every tier, off by default.",
        ),
    ] = False,
    tool_names: Annotated[
        str | None,
        typer.Option(
            "--tools",
            metavar="NAME,...",
            show_default=False,
            help="Offer only these tools, within the tier.",
        ),
    ] = None,
    mode: Annotated[
        str | None,
        typer.Option(
            "--mode",
            metavar="tools|search|code",
            show_default=False,
            help="How tools are disclosed: tools lists them all; search lists search_tools "
            "and call_tool; code (experimental, needs the [mcp-code] extra, not with "
            "--allow-exec) lists search, get_schema and execute, which runs Python in a "
            "sandbox. Default: $PROTONOTARY_SERVE_MODE, else config/protonotary/serve/mode, "
            "else tools.",
        ),
    ] = None,
) -> None:
    """Start the MCP server `protonotary-records` over stdio, with the agent tools of its
    authority tier; it runs until the client closes the connection.

    stdout is the MCP protocol channel; logs and warnings go to stderr. Every tool call loads
    the project again, so changes to the data or configuration apply to the next call.
    config/protonotary/serve/max_tier and serve/allow_exec: false can lower the tier and turn
    --allow-exec off, never raise either. Tiers do not gate project code: loading the project
    imports its local providers, model overrides and loaders in every tier. Needs the [mcp]
    extra.

    Exit codes: 0 the client closed the connection, 1 configuration error: no [mcp] extra,
    an invalid option or environment value, an unknown tool name, --mode code without the
    [mcp-code] extra or with --allow-exec; 6 internal error.
    """
    if importlib.util.find_spec("fastmcp") is None:
        raise ConfigError(MCP_EXTRA_HINT)
    from . import serve  # pylint: disable=import-outside-toplevel

    loading = tools.Loading(
        data=_data(ctx), overrides=(ctx.obj or {}).get("overrides"), root=_root(ctx)
    )
    try:
        project: Project | None = loading.load(require_data=False)
    except ProtonotaryError as exc:
        project = None
        typer.echo(
            f"warning: the project does not load; calls fail until it does, and doctor "
            f"says why: {exc}",
            err=True,
        )
    found = tools.settings(
        tier=tier,
        allow_exec=allow_exec,
        tools=tools.split_names(tool_names) if tool_names is not None else None,
        mode=mode,
        environ=os.environ,
        project=project,
    )
    for note in found.notes:
        typer.echo(f"note: {note}", err=True)
    serve.check_mode(found.mode)
    serve.run(tools.Toolbox(found.grant, loading), found.mode, project)


USAGE_EXIT = 2
"""Exit code the command-line parser uses for misuse; protonotary reports it as 1."""


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return its exit code; misuse maps to 1, surprises to 6.

    Commands raise `ProtonotaryError` for expected failures and `ResultCode` for findings, never
    `SystemExit` with a code, so the parser's `USAGE_EXIT` on misuse is unambiguous.
    `--json-output` and `--json-input` are taken off the command line here (0.1.0:S0014).
    """
    args = list(sys.argv[1:] if argv is None else argv)
    command = typer.main.get_command(app)
    names = set(getattr(command, "commands", {}))
    found = structured.scan(args, names)
    if not found.structured:
        return _execute(command, args)
    job = structured.Run(json_output=found.json_output, json_input=found.json_input)
    with structured.running(job):
        if not job.json_output:
            return _execute(command, found, job=job, names=names)
        with structured.captured(job):
            code = _execute(command, found, job=job, names=names)
        structured.write_envelope(structured.envelope(job, code))
    return code


def _execute(
    command: Any,
    args: list[str] | structured.Scan,
    *,
    job: structured.Run | None = None,
    names: set[str] | None = None,
) -> int:
    """Run the parsed command line, or a structured job's, and map how it ends onto an exit
    code; a structured job with `--json-output` records the error instead of printing it.
    """
    quiet = job is not None and job.json_output
    try:
        if isinstance(args, structured.Scan):
            assert job is not None
            args = structured.prepare(job, args, names or set())
        returned = command.main(
            args=args, prog_name="protonotary", standalone_mode=not quiet
        )
        return returned if quiet and isinstance(returned, int) else 0
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
        return int(ExitCode.CONFIG) if code == USAGE_EXIT else code
    except typer.TyperException as exc:  # only without standalone mode: --json-output
        assert job is not None
        message = getattr(exc, "format_message", lambda: str(exc))()
        job.error = ErrorInfo(exit=int(ExitCode.CONFIG), name="config", message=message)
        return int(ExitCode.CONFIG)
    except typer.Abort:
        assert job is not None
        job.error = ErrorInfo(
            exit=int(ExitCode.CONFIG), name="config", message="aborted"
        )
        return int(ExitCode.CONFIG)
    except ProtonotaryError as exc:
        if quiet and not isinstance(exc, ResultCode):
            assert job is not None
            structured.fail(job, exc)
        elif str(exc) and not quiet:
            typer.echo(f"error: {exc}", err=True)
        return int(exc.code)
    except Exception as exc:  # pylint: disable=broad-exception-caught
        trace = traceback.format_exc()
        if quiet:
            assert job is not None
            job.error = ErrorInfo(
                exit=int(ExitCode.INTERNAL),
                name="internal",
                message=f"internal error: {type(exc).__name__}: {exc}",
                details={"traceback": trace},
            )
        else:
            typer.echo("internal error:\n" + trace, err=True)
        return int(ExitCode.INTERNAL)


def run() -> None:
    """Console-script entry point."""
    sys.exit(main())
